#!/usr/bin/env python3
"""Arma un clip de referencia por hablante (hasta ~13 s, 22,05 kHz) con sus mejores grabaciones.

Toma los clips medidos por preparar_referencias.py, descarta los de silencio digital (audio con
compuerta de ruido), recorta los silencios de los extremos, iguala el nivel y los une con
0,2 s de aire. Después compara las huellas de voz (ECAPA) para ver qué tan distintos son.

Uso: python3 armar_referencias.py hablante1 google:2484 ...
     (prefijos de client_id de Common Voice, o google:<speaker_id> para voces de estudio)
Salida: $VOZ_TRABAJO/ref/clips/<hablante>.wav (google:2484 queda como g2484.wav) y la matriz
        de parecido entre hablantes.
"""
import sys
from pathlib import Path

import librosa
import numpy as np
import pandas as pd
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from voz_comun import TRABAJO, coseno, huella  # noqa: E402

SR = 22050
MAXIMO = 13.5  # segundos de referencia
AIRE = 0.2
RMS_OBJETIVO = 0.07


def armar(hablante, tabla):
    c = tabla[(tabla.hablante.str.startswith(hablante)) & (tabla.piso_db > 0) & (tabla.voz_ruido_db < 120)
              & (tabla.pico_dbfs <= -0.5) & (tabla.dur_s >= 3.0)].sort_values("voz_ruido_db", ascending=False)
    trozos, total, usados = [], 0.0, []
    for _, f in c.iterrows():
        x, sr = sf.read(str(TRABAJO / "ref" / "cv-clips" / f"{f.id}.wav"), dtype="float32")
        x = librosa.resample(x, orig_sr=sr, target_sr=SR)
        x, _ = librosa.effects.trim(x, top_db=35)
        x = np.pad(x, int(0.08 * SR))
        x = x * (RMS_OBJETIVO / (np.sqrt(np.mean(x ** 2)) + 1e-9))
        if total + len(x) / SR > MAXIMO and trozos:
            continue
        trozos += [x, np.zeros(int(AIRE * SR), dtype="float32")]
        total += len(x) / SR + AIRE
        usados.append(f.id)
    ref = np.concatenate(trozos[:-1]).astype("float32")
    ref = np.clip(ref, -0.99, 0.99)
    sf.write(str(TRABAJO / "ref" / "clips" / f"{hablante}.wav"), ref, SR)
    return ref, usados


def armar_google(spk):
    """Referencia de un hablante de ylacombe/google-argentinian-spanish (voces de estudio)."""
    import glob
    import io

    import pyarrow.parquet as pq
    g = pd.read_csv(TRABAJO / "perfil" / "google_filas.csv")
    g = g[g.clave.str.startswith(f"g{spk}_") & (g.duracion_s >= 3.5) & (g.pico_dbfs <= -2)]
    elegidas = g.sort_values(["voz_ruido_db", "hnr_db"], ascending=False).clave.tolist()[:12]
    audio = {}
    for f in sorted(glob.glob(str(TRABAJO / "ref/google-ar/male/*.parquet"))):
        for i, fila in enumerate(pq.read_table(f).to_pylist()):
            k = f"g{fila['speaker_id']}_{Path(f).stem[6:11]}_{i:04d}"
            if k in elegidas:
                audio[k] = fila["audio"]["bytes"]
    trozos, total = [], 0.0
    for k in elegidas:
        x, sr = sf.read(io.BytesIO(audio[k]), dtype="float32", always_2d=True)
        x = librosa.resample(x.mean(axis=1), orig_sr=sr, target_sr=SR)
        x, _ = librosa.effects.trim(x, top_db=35)
        x = np.pad(x, int(0.08 * SR))
        x = x * (RMS_OBJETIVO / (np.sqrt(np.mean(x ** 2)) + 1e-9))
        if total + len(x) / SR > MAXIMO and trozos:
            continue
        trozos += [x, np.zeros(int(AIRE * SR), dtype="float32")]
        total += len(x) / SR + AIRE
    ref = np.clip(np.concatenate(trozos[:-1]), -0.99, 0.99).astype("float32")
    sf.write(str(TRABAJO / "ref" / "clips" / f"g{spk}.wav"), ref, SR)
    return ref, elegidas[:len(trozos) // 2]


def main():
    tabla = pd.read_csv(TRABAJO / "perfil" / "cv_candidatos.csv")
    (TRABAJO / "ref" / "clips").mkdir(parents=True, exist_ok=True)
    huellas = {}
    for h in sys.argv[1:]:
        ref, usados = armar_google(h[len("google:"):]) if h.startswith("google:") else armar(h, tabla)
        h = h.replace("google:", "g")
        huellas[h] = huella(ref, SR)
        print(f"{h}: {len(ref) / SR:.1f} s con {len(usados)} clips")
    nombres = list(huellas)
    m = pd.DataFrame([[coseno(huellas[a], huellas[b]) for b in nombres] for a in nombres],
                     index=nombres, columns=nombres).round(2)
    print("\nParecido ECAPA entre hablantes (más bajo = más distintos):")
    print(m.to_string())


if __name__ == "__main__":
    main()
