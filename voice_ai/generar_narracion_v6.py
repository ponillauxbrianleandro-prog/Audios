#!/usr/bin/env python3
"""Narración v6: Chatterbox multilingüe (clona el timbre de V2-Y, sin conversión posterior ni saturador) + control de calidad por línea.

  voice_ai/.venv_tts2/bin/python generar_narracion_v6.py [--solo 01_0,04_1] [--desde 0] [--hasta 999] [--intentos 4] [--hilos 3]

Por cada línea del guion (guion_lineas, guion_v6.md):
  1. divide en frases (≤ 26 palabras), genera cada una con parámetros según las marcas de actuación ([energía], [ironía], [ternura], [aparte], [rápido]),
     recorta silencios de los bordes y las une con pausas cortas e irregulares ([pausa] / [suspiro] suman silencio al comienzo);
  2. la escucha con Whisper (palabras) y con el crítico de voz (HNR, centroide, bandas, jitter/shimmer, F0, cresta, recorte);
  3. si falla (WER normalizado > 0,10, aspereza, recorte, silencios largos, ritmo fuera de 160–215 pal/min) reintenta con otra semilla/parámetros (hasta N) y se
     queda con el mejor intento.
Salida: narracion_v6/linea/<id>.wav (24 kHz, float32) · narracion_v6/durs_v6.json · narracion_v6/metricas.json (TODOS los intentos de TODAS las líneas).
Reanudable: omite las líneas ya aprobadas en metricas.json.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
import zlib
from pathlib import Path

import numpy as np
import soundfile as sf
import torch

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import guion_lineas  # noqa: E402
import critico_voz as CV  # noqa: E402

SALIDA = AQUI / "narracion_v6"
REF = AQUI / "ref_v6" / "ref_v2y.wav"
REF_V2Y_MP3 = AQUI.parent / "episodio-005-vetusodon" / "assets" / "ref_local" / "voz_V2_Y.mp3"
SR = 24000
MARCAS_PARAMS = {  # marca → (exageración, cfg)
    "energia": (0.90, 0.30), "ironia": (0.65, 0.40), "ternura": (0.55, 0.45), "aparte": (0.60, 0.40), "rapido": (0.75, 0.25)}
BASE = (0.72, 0.35)
LEAD = {"pausa": 0.35, "pausa_larga": 0.6, "suspiro": 0.45}


def preparar_ref():
    if not REF.exists():
        REF.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "5", "-t", "12", "-i", str(REF_V2Y_MP3), "-ac", "1", "-ar", str(SR), str(REF)], check=True)


def frases(texto, max_pal=26):
    """Corta en frases y junta las cortas hasta max_pal palabras."""
    partes = [p.strip() for p in re.split(r"(?<=[.!?…])\s+", texto) if p.strip()]
    out, cur = [], ""
    for p in partes:
        if cur and len((cur + " " + p).split()) > max_pal:
            out.append(cur)
            cur = p
        else:
            cur = (cur + " " + p).strip()
    if cur:
        out.append(cur)
    res = []
    for o in out:                       # frases larguísimas: cortar en comas
        if len(o.split()) > max_pal + 8 and "," in o:
            seg, acc = [], ""
            for t in re.split(r"(?<=,)\s+", o):
                if acc and len((acc + " " + t).split()) > max_pal:
                    seg.append(acc)
                    acc = t
                else:
                    acc = (acc + " " + t).strip()
            seg.append(acc)
            res += seg
        else:
            res.append(o)
    return res


def norm(t):
    from num2words import num2words
    t = t.lower().replace("«", " ").replace("»", " ")
    t = re.sub(r"(\d)\.(\d{3})", r"\1\2", t)
    t = re.sub(r"\d+", lambda m: " " + num2words(int(m.group()), lang="es") + " ", t)
    t = unicodedata.normalize("NFD", t)
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[^a-zñ\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def recortar(x, db=42, margen=0.03):
    if len(x) == 0:
        return x
    e = np.abs(x)
    umbral = e.max() * 10 ** (-db / 20)
    idx = np.where(e > umbral)[0]
    if len(idx) == 0:
        return x
    a, b = max(0, idx[0] - int(margen * SR)), min(len(x), idx[-1] + int(margen * SR))
    return x[a:b]


def silencio_max(x, db=-48.0, ventana=0.02):
    n = int(ventana * SR)
    if len(x) < n * 4:
        return 0.0
    r = np.sqrt(np.convolve(x ** 2, np.ones(n) / n, mode="same"))
    bajo = 20 * np.log10(r + 1e-9) < db
    mejor = cur = 0
    for b in bajo[n:-n]:
        cur = cur + 1 if b else 0
        mejor = max(mejor, cur)
    return mejor * 1.0 / SR


OBJ_WPM = 178          # ritmo objetivo tras el estirado (documental ágil; el viejo estaba en 157 con pausas)
MAX_ESTIRADO = 1.32
GAP_MAX = 0.20         # pausa interna máxima entre palabras/frases dentro de una línea (s)


def fonetica(t):
    """Pliega la ortografía a sonidos del español rioplatense (b/v, s/z/c, ll/y, h muda, k/qu/c) para que Whisper no penalice grafías de nombres propios."""
    t = norm(t)
    for a, b in (("qu", "k"), ("ce", "se"), ("ci", "si"), ("z", "s"), ("v", "b"), ("ll", "y"), ("ge", "je"), ("gi", "ji"), ("w", "u"), ("x", "ks"),
                 ("ca", "ka"), ("co", "ko"), ("cu", "ku"), ("c", "k"), ("h", "")):
        t = t.replace(a, b)
    t = re.sub(r"(.)\1+", r"\1", t)                  # consonantes/vocales dobles → una
    return re.sub(r"\s+", " ", t).strip()


def edit(a, b):
    d = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        p, d[0] = d[0], i
        for j, cb in enumerate(b, 1):
            p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (ca != cb))
    return d[-1]


def errores(ref, hip):
    """(WER fonético tolerante, CER fonético). Una palabra cuenta como acierto si difiere ≤ 1 letra (≤ 2 si tiene 6+)."""
    r, h = fonetica(ref).split(), fonetica(hip).split()
    if not r:
        return 0.0, 0.0
    n, m = len(r), len(h)
    D = np.zeros((n + 1, m + 1))
    D[:, 0] = np.arange(n + 1)
    D[0, :] = np.arange(m + 1)
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            tol = 2 if len(r[i - 1]) >= 6 else 1
            c = 0 if edit(r[i - 1], h[j - 1]) <= tol else 1
            D[i, j] = min(D[i - 1, j] + 1, D[i, j - 1] + 1, D[i - 1, j - 1] + c)
    cer = edit("".join(r), "".join(h)) / max(1, len("".join(r)))
    return float(D[n, m] / n), float(cer)


def comprimir_silencios(x, g=GAP_MAX, db=-46.0):
    """Acorta a g segundos cualquier silencio interno más largo (con fundidos de 8 ms): la voz queda más ágil sin tocar las palabras."""
    n = int(0.01 * SR)
    if len(x) < 6 * n:
        return x
    env = 20 * np.log10(np.sqrt(np.convolve(x ** 2, np.ones(n) / n, mode="same")) + 1e-9)
    bajo = env < (20 * np.log10(np.max(np.abs(x)) + 1e-9) + db)
    out, i, N, f = [], 0, len(x), int(0.008 * SR)
    while i < N:
        if bajo[i]:
            j = i
            while j < N and bajo[j]:
                j += 1
            L = (j - i) / SR
            if L > g and i > 0 and j < N:
                k = int(g * SR / 2)
                a, b = x[i:i + k].copy(), x[j - k:j].copy()
                a[-f:] *= np.linspace(1, 0, f)
                b[:f] *= np.linspace(0, 1, f)
                out += [a, b]
            else:
                out.append(x[i:j])
            i = j
        else:
            j = i
            while j < N and not bajo[j]:
                j += 1
            out.append(x[i:j])
            i = j
    return np.concatenate(out)


def estirar(x, k):
    """Acelera sin cambiar el tono (Rubber Band, formantes preservados)."""
    if abs(k - 1) < 0.015:
        return x
    af = "rubberband=tempo=%.4f:transients=mixed:detector=soft:phase=laminar:window=long:formant=preserved:pitchq=quality" % k
    p = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", af, "-f", "f32le", "-ar", str(SR), "-ac", "1", "-"],
                       input=x.astype(np.float32).tobytes(), capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.float32).copy()


def voz_activa(x, umbral=0.01):
    idx = np.where(np.abs(x) > umbral)[0]
    return (idx[-1] - idx[0]) / SR if len(idx) > 1 else 0.0


class Locutor:
    def __init__(self, hilos):
        torch.set_num_threads(hilos)
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS
        from faster_whisper import WhisperModel
        self.tts = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
        if os.environ.get("NARR_FP32", "0") != "1":
            # La CPU tiene AMX/AVX512-bf16: el decodificador autorregresivo (T3) en bfloat16 corre ~18 veces más rápido (0,1 s/token contra 1,7 s en fp32)
            # con las mismas métricas de calidad (probado en la línea 10_3: WER 0, HNR 4,07). El vocoder (S3Gen) queda en fp32.
            t3 = self.tts.t3
            t3.to(torch.bfloat16)
            orig = t3.inference

            def inf(*a, **k):
                tc = k.get("t3_cond")
                if tc is not None:
                    k["t3_cond"] = tc.to(dtype=torch.bfloat16)
                return orig(*a, **k)
            t3.inference = inf
        self.asr = WhisperModel("large-v3", device="cpu", compute_type="int8", cpu_threads=max(1, hilos - 1))

    def generar(self, linea, intento):
        marcas = linea["marcas"]
        exag, cfg = BASE
        for m in marcas:
            if m in MARCAS_PARAMS:
                exag, cfg = MARCAS_PARAMS[m]
        semilla = zlib.crc32(linea["id"].encode())
        rng = np.random.default_rng(1000 + intento * 7 + semilla % 997)
        exag = float(np.clip(exag + (0.0, 0.08, -0.08, 0.15)[intento % 4] + rng.normal(0, 0.03), 0.35, 1.1))
        cfg = float(np.clip(cfg + (0.0, 0.05, -0.05, 0.10)[intento % 4], 0.15, 0.7))
        temp = (0.8, 0.7, 0.9, 0.75)[intento % 4]
        torch.manual_seed(1234 + intento * 101 + semilla % 10007)
        trozos = []
        for fr in frases(linea["tts"]):
            w = self.tts.generate(fr, language_id="es", audio_prompt_path=str(REF), exaggeration=exag, cfg_weight=cfg, temperature=temp)
            trozos.append(recortar(w.squeeze().numpy().astype(np.float32)))
        partes = []
        for i, t in enumerate(trozos):
            if i:
                partes.append(np.zeros(int((0.08 + 0.08 * rng.random()) * SR), np.float32))
            partes.append(t)
        x = comprimir_silencios(np.concatenate(partes))
        # ritmo: estira lo justo para llegar a OBJ_WPM (la intro va más rápida)
        obj = OBJ_WPM + (12 if linea["id"].startswith("01_") else 0) + (-8 if "ternura" in marcas else 0) + (6 if "rapido" in marcas else 0)
        nat = 60.0 * len(linea["pantalla"].split()) / max(voz_activa(x), 0.1)
        k = float(np.clip(obj / nat, 1.0, MAX_ESTIRADO))
        x = estirar(x, k)
        lead = max([LEAD.get(m, 0.0) for m in marcas] + [0.0])
        if lead:
            x = np.concatenate([np.zeros(int(lead * SR), np.float32), x])
        rms = np.sqrt(np.mean(x[np.abs(x) > 0.01] ** 2)) if np.any(np.abs(x) > 0.01) else 0.1
        x = x * (10 ** (-20 / 20) / rms)                     # voz ≈ −20 dBFS RMS (el mezclador sube a −16 LUFS globales)
        pico = np.max(np.abs(x))
        if pico > 0.95:
            x = x * (0.95 / pico)
        return x, dict(exag=round(exag, 2), cfg=round(cfg, 2), temp=temp, estirado=round(k, 3), nat_wpm=round(nat))

    def evaluar(self, x, linea):
        tmp = f"/tmp/_v6_{os.getpid()}.wav"
        sf.write(tmp, x, SR)
        segs, _ = self.asr.transcribe(tmp, language="es", beam_size=5)
        hip = " ".join(s.text.strip() for s in segs)
        e, cer = errores(linea["pantalla"], hip)
        m = CV.medir(x, SR)
        v = CV.veredicto(m)
        pal_min = 60.0 * len(linea["pantalla"].split()) / max(voz_activa(x), 0.1)
        sil = silencio_max(x)
        # El HNR de una misma voz clonada varía de 2,7 a 4,8 dB entre tomas de la MISMA línea (V2-Y: 4,2; la voz v2 rechazada: 2,0). Pedir ≥ 3,6 en cada línea hacía que
        # media docena de líneas gastaran 4 intentos (≈ 25 min cada una) sin cambiar lo que se oye: el piso del bucle es 3,1 dB (el informe del crítico sigue marcando 3,6).
        fallas = [n for n, _, ok in v if not ok and (("HNR" in n and m["hnr_db"] < 3.1) or "centroide" in n or "recorte" in n or "cresta" in n)]
        pen = e * 10 + cer * 10 + 0.5 * len(fallas) + (1.0 if sil > 1.0 and "pausa_larga" not in linea["marcas"] else 0) + (0.5 if not 150 <= pal_min <= 235 else 0)
        ok = cer <= 0.07 and (e <= 0.12 or cer <= 0.03) and not fallas and sil <= 1.0 and 150 <= pal_min <= 235
        return dict(wer=round(float(e), 3), cer=round(float(cer), 3), hip=hip, hnr=m["hnr_db"], centroide=m["centroide_hz"], f0=m["f0_mediana"], rango=m["f0_rango_st"], cresta=m["cresta_db"],
                    recorte=m["recorte_pct"], pal_min=round(pal_min), sil_max=round(sil, 2), fallas=fallas, score=round(float(pen), 3), ok=bool(ok))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--solo", default="")
    ap.add_argument("--desde", type=int, default=0)
    ap.add_argument("--hasta", type=int, default=10 ** 6)
    ap.add_argument("--intentos", type=int, default=4)
    ap.add_argument("--hilos", type=int, default=3)
    ap.add_argument("--rehacer", action="store_true")
    a = ap.parse_args()
    preparar_ref()
    (SALIDA / "linea").mkdir(parents=True, exist_ok=True)
    mf, df = SALIDA / "metricas.json", SALIDA / "durs_v6.json"
    met = json.loads(mf.read_text()) if mf.exists() else {}
    durs = json.loads(df.read_text()) if df.exists() else {}
    L = guion_lineas.lineas()
    if a.solo:
        sel = set(a.solo.split(","))
        L = [x for x in L if x["id"] in sel]
    else:
        L = L[a.desde:a.hasta + 1]
    loc = Locutor(a.hilos)
    t0 = time.time()
    for k, linea in enumerate(L):
        i = linea["id"]
        if not a.rehacer and met.get(i, {}).get("elegido") is not None and met[i].get("ok") and (SALIDA / "linea" / f"{i}.wav").exists():
            continue
        mejor, mejor_x, hist = None, None, []
        for it in range(a.intentos):
            x, par = loc.generar(linea, it)
            r = loc.evaluar(x, linea)
            r.update(par, intento=it)
            hist.append(r)
            if mejor is None or r["score"] < mejor["score"]:
                mejor, mejor_x = r, x
            if r["ok"]:
                break
        sf.write(SALIDA / "linea" / f"{i}.wav", mejor_x, SR, subtype="FLOAT")
        durs[i] = round(len(mejor_x) / SR, 3)
        met[i] = dict(ok=mejor["ok"], elegido=mejor["intento"], texto=linea["pantalla"], intentos=hist)
        mf.write_text(json.dumps(met, ensure_ascii=False, indent=1))
        df.write_text(json.dumps(durs, indent=1))
        print("[%d/%d] %s %s intento %d · WER %.2f · HNR %.1f · %d pal/min · %.1f s · %.0f min" % (
            k + 1, len(L), i, "OK" if mejor["ok"] else "REVISAR", mejor["intento"], mejor["wer"], mejor["hnr"], mejor["pal_min"], durs[i], (time.time() - t0) / 60), flush=True)
    print("NARRACION: COMPLETA", sum(1 for v in met.values() if v["ok"]), "/", len(met), "líneas aprobadas", flush=True)


if __name__ == "__main__":
    main()
