#!/usr/bin/env python3
"""Ubica dónde termina cada palabra en la voz YA convertida, con alineación forzada (CTC).

Por qué: los tiempos de palabra de Whisper salen de la atención del modelo y en habla corrida,
sin pausas, se corren hasta 0,3 s. Eso puede poner la pausa en medio de una palabra ("pa|ranormal").
Acá se alinea el texto conocido contra el audio de cada frase convertida con un modelo CTC
español (wav2vec2 XLSR-53 ajustado a español, Apache-2.0), cuya resolución es de 20 ms, y se
guarda el instante entre cada par de palabras. ensamblar.py busca el valle de energía alrededor
de ese instante.

Uso: python3 alinear.py plan.json palabras.json carpeta_convertida salida.json [--modelo ruta]
Salida: salida.json con, por frase, el tiempo (en segundos desde el inicio del wav convertido) de la
frontera después de cada palabra de interés, y los límites de cada palabra.
"""
import argparse
import json
import os
import sys
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf

TRABAJO = Path(os.environ.get("VOZ_TRABAJO", "./trabajo")).resolve()
PASO = 0.02  # s por cuadro de wav2vec2


def normalizar(palabra, vocab):
    return "".join(c for c in palabra.lower() if c in vocab and c not in "|<>'-")


def viterbi_ctc(logp, ids, blanco=0):
    """Alineación forzada. Devuelve, por cada id, (primer_cuadro, último_cuadro)."""
    T, L = logp.shape[0], len(ids)
    ext = [blanco]
    for i in ids:
        ext += [i, blanco]
    S = len(ext)
    ext = np.array(ext)
    NEG = -1e30
    dp = np.full((T, S), NEG)
    bp = np.zeros((T, S), dtype=np.int8)
    dp[0, 0] = logp[0, blanco]
    dp[0, 1] = logp[0, ext[1]]
    salto = np.zeros(S, dtype=bool)  # se puede venir de s-2 si no es blanco y difiere de ext[s-2]
    for s in range(2, S):
        salto[s] = ext[s] != blanco and ext[s] != ext[s - 2]
    for t in range(1, T):
        a = dp[t - 1]
        b = np.concatenate([[NEG], a[:-1]])
        c = np.concatenate([[NEG, NEG], a[:-2]])
        c = np.where(salto, c, NEG)
        opciones = np.stack([a, b, c])
        k = opciones.argmax(axis=0)
        dp[t] = opciones[k, np.arange(S)] + logp[t, ext]
        bp[t] = k
    s = S - 1 if dp[-1, S - 1] >= dp[-1, S - 2] else S - 2
    camino = np.zeros(T, dtype=int)
    for t in range(T - 1, -1, -1):
        camino[t] = s
        s -= bp[t, s]
    spans = []
    for j in range(L):
        cuadros = np.where(camino == 2 * j + 1)[0]
        spans.append((int(cuadros[0]), int(cuadros[-1])))
    return spans


class Alineador:
    def __init__(self, ruta_modelo):
        import torch
        from transformers import Wav2Vec2ForCTC, Wav2Vec2FeatureExtractor
        self.torch = torch
        self.fe = Wav2Vec2FeatureExtractor.from_pretrained(ruta_modelo)
        self.modelo = Wav2Vec2ForCTC.from_pretrained(ruta_modelo).eval()
        self.vocab = json.loads(Path(ruta_modelo, "vocab.json").read_text(encoding="utf-8"))

    def palabras(self, x, sr, textos):
        """Tiempos (inicio, fin) de cada palabra de `textos` en el audio x."""
        torch = self.torch
        x16 = librosa.resample(x.astype("float32"), orig_sr=sr, target_sr=16000)
        ent = self.fe(x16, sampling_rate=16000, return_tensors="pt")
        with torch.inference_mode():
            logp = torch.log_softmax(self.modelo(ent.input_values).logits[0], dim=-1).numpy()
        ids, dueño = [], []
        for w, t in enumerate(textos):
            chars = normalizar(t, self.vocab)
            if w > 0:
                ids.append(self.vocab["|"])
                dueño.append(-1)
            for c in chars:
                ids.append(self.vocab[c])
                dueño.append(w)
        spans = viterbi_ctc(logp, ids)
        res = [[None, None] for _ in textos]
        for (a, b), w in zip(spans, dueño):
            if w < 0:
                continue
            ini, fin = a * PASO, (b + 1) * PASO
            res[w][0] = ini if res[w][0] is None else min(res[w][0], ini)
            res[w][1] = fin if res[w][1] is None else max(res[w][1], fin)
        return res


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("plan")
    ap.add_argument("palabras")
    ap.add_argument("convertidas")
    ap.add_argument("salida")
    ap.add_argument("--modelo", default=str(TRABAJO / "modelos" / "wav2vec2-es"))
    a = ap.parse_args()
    plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    W = [p for s in json.loads(Path(a.palabras).read_text(encoding="utf-8"))["segmentos"] for p in s["palabras"]]
    al = Alineador(a.modelo)
    out = []
    for f in plan["frases"]:
        i0 = f["sitio_inicio"]["idx"] + 1 if f["sitio_inicio"] else 0
        i1 = f["sitio_fin"]["idx"] if f["sitio_fin"] else len(W) - 1
        x, sr = sf.read(str(Path(a.convertidas) / f["archivo"]), dtype="float32")
        tiempos = al.palabras(x, sr, [W[i]["palabra"] for i in range(i0, i1 + 1)])
        tw = {i0 + k: t for k, t in enumerate(tiempos)}
        sitios = [s["idx"] for s in f["internos"]]
        if f["sitio_inicio"]:
            sitios.append(f["sitio_inicio"]["idx"])
        if f["sitio_fin"]:
            sitios.append(f["sitio_fin"]["idx"])
        fronteras = {}
        for idx in sitios:
            previa = tw.get(idx)  # palabra antes de la pausa (puede estar en la frase anterior)
            siguiente = tw.get(idx + 1)
            if previa and siguiente:
                fronteras[str(idx)] = {"t": round((previa[1] + siguiente[0]) / 2, 3),
                                       "fin_previa": round(previa[1], 3), "inicio_siguiente": round(siguiente[0], 3)}
            elif previa:  # borde final de la frase
                fronteras[str(idx)] = {"t": round(previa[1], 3), "fin_previa": round(previa[1], 3),
                                       "inicio_siguiente": None}
            elif siguiente:  # borde inicial de la frase
                fronteras[str(idx)] = {"t": round(siguiente[0], 3), "fin_previa": None,
                                       "inicio_siguiente": round(siguiente[0], 3)}
        palabras = [{"idx": i, "palabra": W[i]["palabra"], "inicio": round(t[0], 3), "fin": round(t[1], 3)}
                    for i, t in tw.items() if t[0] is not None]
        out.append({"archivo": f["archivo"], "duracion_s": round(len(x) / sr, 3), "fronteras": fronteras,
                    "palabras": palabras})
        print(f"{f['archivo']}: palabras {i0}-{i1}, {len(fronteras)} fronteras", flush=True)
    Path(a.salida).write_text(json.dumps({"frases": out}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
