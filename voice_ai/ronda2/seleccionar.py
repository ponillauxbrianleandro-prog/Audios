#!/usr/bin/env python3
"""Elige la MEJOR toma de cada línea (de las candidatas de gen_cb.py) con los «oídos» y arma la muestra continua con la voz del autor.

  voice_ai/.venv_eval/bin/python voice_ai/ronda2/seleccionar.py --cands voice_ai/ronda2/cands --lineas 01_0,01_1,... --salida voice_ai/ronda2/muestra_nueva_1min

Puntaje de cada toma (0 = mala … ≈ 4,3 = excelente):
  parecido con la voz del autor (ECAPA)      1,2 · clip((sim − 0,70) / 0,15)
  vida emocional (arousal wav2vec2)          1,0 · clip(arousal / 0,70)            (referencia del autor: 0,70–0,72)
  rango melódico F0 p5–p95                   0,6 · clip(rango / 16 st)             (referencia: 17 st)
  variedad melódica dentro de la frase       0,6 · clip(desvío por frase / 4,5 st) (referencia: 5,1 st)
  ritmo (pal/min de articulación)            0,8 si 175–215; baja linealmente fuera (referencia: 211)
  menos: 3 · error de palabras (WER contra el texto con pronunciación), 0,5 · max(0, 3,2 − DNSMOS)
Un mínimo de parecido (≥ 0,74) es obligatorio: si ninguna toma lo cumple se usa la de mayor parecido y se avisa.
Armado: pausas entre líneas irregulares (0,18–0,46 s, más largas tras «?» y «:»), ritmo con `atempo` (≤ 1,12) si la toma queda por debajo de 200 pal/min de articulación,
pasa-altos 40 Hz, −16 LUFS y limitador de pico real ≤ −1,5 dBTP (voice_ai/dsp_pro.py). Sin saturación, sin ecualización creativa, sin sala (lección de la ronda 1).
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
import guion_lineas as GL  # noqa: E402
import dsp_pro as D  # noqa: E402
from ojos_voz import OjosVoz  # noqa: E402

SIM_MIN = 0.74


def clip(v, a=0.0, b=1.0):
    return float(min(b, max(a, v)))


def puntaje(r):
    art = r.get("sil_s_articulacion") or 0
    ritmo = 1.0 if 6.4 <= art <= 7.4 else (clip(1 - (6.4 - art) / 1.2) if art < 6.4 else clip(1 - (art - 7.4) / 1.2))      # síl/s: referencia del autor 6,83
    p = (1.2 * clip((r["similitud_hablante"] - 0.70) / 0.15) + 1.0 * clip(r.get("arousal", 0) / 0.70) + 0.6 * clip(r["f0_rango_p5_p95_st"] / 16.0)
         + 0.6 * clip((r.get("f0_desvio_por_frase_st") or 0) / 4.5) + 0.8 * ritmo - 3.0 * r.get("wer", 0) - 0.5 * max(0.0, 3.2 - r["dnsmos_ovrl"]))
    return round(p, 3)


PAUSA_MU, PAUSA_SIGMA, PAUSA_TOPE = -1.55, 0.85, 1.0      # lognormal: media ≈ 0,30 s y CV ≈ 1 entre líneas (referencia del autor: media 0,32 s, CV 0,77, con pausas de más de 1 s); sale irregular, no «regular»


def pausa_entre_lineas(rng, fin, marcas):
    return float(np.clip(rng.lognormal(PAUSA_MU, PAUSA_SIGMA), 0.08, PAUSA_TOPE)) + (0.08 if fin in "?:" else 0.0) + (0.10 if "pausa" in marcas else 0.0)


def cargar_cache(cands):
    f = Path(cands) / "_medidas.json"
    return dict(json.loads(f.read_text())) if f.exists() else {}


def medir_cache(o, w, texto, cache):
    """Mide una toma una sola vez (clave: nombre + tamaño + mtime + texto) para poder iterar el armado sin repetir 79 mediciones."""
    import hashlib
    st = Path(w).stat()
    clave = "%s|%d|%d|%s" % (Path(w).name, st.st_size, int(st.st_mtime), hashlib.md5(texto.encode()).hexdigest()[:8])
    if clave not in cache:
        cache[clave] = o.medir(w, texto=texto)
        (Path(w).parent / "_medidas.json").write_text(json.dumps(cache, ensure_ascii=False, default=float))
    return dict(cache[clave])


def compactar(x, sr, borde=0.03, desde=0.20, resto=0.5):
    """Acorta SOLO el silencio (no el habla): bordes a 30 ms y pausas internas > 0,20 s → 0,20 + 0,5·(largo − 0,20). Conserva el orden y la irregularidad de las pausas."""
    h = int(0.01 * sr)
    n = len(x) // h
    db = 20 * np.log10(np.sqrt((x[: n * h].reshape(n, h) ** 2).mean(axis=1)) + 1e-9)
    sil = db < (np.percentile(db, 95) - 38.0)
    trozos, i, k = [], 0, 0
    while i < n:
        j = i
        while j < n and sil[j] == sil[i]:
            j += 1
        a, b = i * h, j * h
        if sil[i]:
            largo = (b - a) / sr
            if i == 0:
                a = max(a, b - int(borde * sr))
            elif j >= n:
                b = min(b, a + int(borde * sr))
            elif largo > desde:
                nuevo = int(sr * (desde + resto * (largo - desde)))
                m = nuevo // 2
                trozos += [x[a: a + m], x[b - (nuevo - m): b]]
                i = j
                continue
        trozos.append(x[a:b])
        i = j
    trozos.append(x[n * h:])
    return np.concatenate(trozos).astype(np.float32)


def estirar(x, sr, factor):
    if factor <= 1.001:
        return x
    tmp = AQUI / "_tmp_estirar"
    tmp.mkdir(exist_ok=True)
    a, b = tmp / "a.wav", tmp / "b.wav"
    sf.write(a, x, sr)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(a), "-filter:a", "atempo=%.4f" % factor, str(b)], check=True)
    y, _ = sf.read(b, dtype="float32")
    return y


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cands", required=True)
    ap.add_argument("--lineas", required=True)
    ap.add_argument("--salida", required=True)
    ap.add_argument("--lufs", type=float, default=-16.0)
    ap.add_argument("--semilla-pausas", type=int, default=5, help="semilla del sorteo de pausas entre líneas (el montaje, no la elección de tomas)")
    ap.add_argument("--reusar-finales", action="store_true", help="no vuelve a elegir tomas: usa las ya guardadas en <cands>/_finales y solo rearma el montaje")
    a = ap.parse_args()
    cands = Path(a.cands)
    L = {l["id"]: l for l in GL.lineas()}
    o = OjosVoz()
    cache = cargar_cache(cands)
    rng = np.random.RandomState(a.semilla_pausas)
    fin_dir = cands / "_finales"
    fin_dir.mkdir(exist_ok=True)
    elegidas, partes, informe = [], [], {}
    for lid in a.lineas.split(","):
        if a.reusar_finales and (fin_dir / (lid + ".wav")).exists():
            x, sr = sf.read(fin_dir / (lid + ".wav"), dtype="float32")
            informe[lid] = json.loads((fin_dir / (lid + ".json")).read_text())
            partes.append(x)
            fin = L[lid]["pantalla"].rstrip()[-1:]
            pausa = pausa_entre_lineas(rng, fin, L[lid]["marcas"])
            partes.append(np.zeros(int(sr * pausa), np.float32))
            continue
        filas = []
        for w in sorted(cands.glob("%s__ref*.wav" % lid)):
            r = medir_cache(o, w, L[lid]["tts"], cache)
            r["puntaje"] = puntaje(r)
            filas.append((w, r))
        ok = [f for f in filas if f[1]["similitud_hablante"] >= SIM_MIN]
        aviso = None
        if ok:
            orden = sorted(ok, key=lambda f: -f[1]["puntaje"])[:3]
        else:
            orden = sorted(filas, key=lambda f: -f[1]["similitud_hablante"])[:3]
            aviso = "ninguna toma llegó a similitud %.2f; se usaron las de mayor parecido" % SIM_MIN
        # Se decide con la toma TAL COMO queda en la muestra: las 3 mejores se estiran y se compactan, se miden de nuevo y gana la de mejor puntaje final
        # (estirar daña la similitud y el WER de forma distinta según la toma; elegir antes de estirar dejaba líneas a 0,76 de similitud).
        mejor = None
        for w, r in orden:
            x, sr = sf.read(w, dtype="float32")
            sil = r.get("sil_s_articulacion") or 0
            factor = min(1.14, 6.9 / sil) if 0 < sil < 6.9 else 1.0          # meta: articulación de la referencia del autor (6,8 síl/s); tope ×1,14 (a ×1,20 la similitud cae de 0,81 a 0,78)
            if factor > 1.01:
                x = estirar(x, sr, factor)
            else:
                factor = 1.0
            largo0 = len(x) / sr
            x = compactar(x, sr)
            sf.write(AQUI / "_tmp_estirar" / "final.wav", x, sr)
            rf = o.medir(AQUI / "_tmp_estirar" / "final.wav", texto=L[lid]["tts"])
            rf["puntaje"] = puntaje(rf)
            if mejor is None or rf["puntaje"] > mejor[3]["puntaje"]:
                mejor = (w, r, x, rf, factor, largo0)
        w, r, x, rf, factor, largo0 = mejor
        final = dict(wer=rf.get("wer"), similitud=rf["similitud_hablante"], arousal=rf.get("arousal"), puntaje=rf["puntaje"], palabras=len(L[lid]["tts"].split()))
        informe[lid] = dict(final=final, compactado_s=round(largo0 - len(x) / sr, 2), elegida=w.stem, puntaje_crudo=r["puntaje"], similitud_cruda=r["similitud_hablante"], estirado=round(factor, 3), aviso=aviso,
                            tomas=[dict(t=f[0].stem, puntaje=f[1]["puntaje"], sim=f[1]["similitud_hablante"], wer=f[1].get("wer")) for f in filas])
        sf.write(fin_dir / (lid + ".wav"), x, sr)
        (fin_dir / (lid + ".json")).write_text(json.dumps(informe[lid], ensure_ascii=False, default=float))
        print(lid, w.stem, "FINAL puntaje", rf["puntaje"], "sim", round(rf["similitud_hablante"], 3), "arousal", rf.get("arousal"), "wer", rf.get("wer"), "estirado ×%.2f" % factor, "| " + (aviso or ""), flush=True)
        partes.append(x)
        fin = L[lid]["pantalla"].rstrip()[-1:]
        # pausas entre líneas lognormales con la media (0,32 s) y el CV (0,77) de la referencia del autor: irregulares, no «regulares»
        pausa = pausa_entre_lineas(rng, fin, L[lid]["marcas"])
        partes.append(np.zeros(int(sr * pausa), np.float32))
    y = np.concatenate(partes[:-1]).astype(np.float64)
    # posproceso mínimo: HPF 40 Hz (a 24 kHz), nivel, limitador de pico real
    from scipy import signal
    sos = signal.butter(2, 40 / (sr / 2), "highpass", output="sos")
    y = signal.sosfilt(sos, y)
    y *= 10 ** ((a.lufs - D.lufs(y, sr)) / 20)
    y, red = D.limitador(y, sr, techo_db=-1.5)
    out = Path(a.salida)
    out.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out) + ".wav", y.astype(np.float32), sr)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(out) + ".wav", "-codec:a", "libmp3lame", "-b:a", "192k", str(out) + ".mp3"], check=True)
    texto = " ".join(L[l]["tts"] for l in a.lineas.split(","))
    total = o.medir(str(out) + ".wav", texto=texto)
    # WER sin la línea con palabras que Whisper no puede transcribir (griego/zulú/neologismo: «elikúlu», «odontos»): dato aparte, el WER total sigue siendo el de la meta
    ajenas = {"04_0"}
    pw = [(v["final"]["wer"] or 0.0, v["final"]["palabras"]) for k, v in informe.items() if k not in ajenas]
    total["wer_sin_palabras_ajenas"] = round(sum(a * b for a, b in pw) / sum(b for _, b in pw), 3)
    total["lufs"] = round(D.lufs(y, sr), 2)
    total["pico_real_dbtp"] = round(D.pico_real_db(y, sr), 2)
    total["reduccion_limitador_db"] = round(float(red), 2)
    total["recorte_pct"] = round(float((np.abs(y) >= 0.999).mean() * 100), 4)
    ref = json.loads((AQUI / "ref_ritmo.json").read_text()) if (AQUI / "ref_ritmo.json").exists() else {}
    (Path(str(out) + "_informe.json")).write_text(json.dumps(dict(por_linea=informe, total=total, referencia_autor=ref), indent=1, ensure_ascii=False, default=float))
    print({k: (v["final"]["wer"], round(v["final"]["similitud"], 3)) for k, v in informe.items()})
    print(json.dumps({k: total[k] for k in ("dur_s", "similitud_hablante", "wer", "wer_sin_palabras_ajenas", "dnsmos_ovrl", "pal_min_totales", "pal_min_articulacion", "pausa_media_s", "pausa_cv", "f0_rango_p5_p95_st",
                                           "f0_desvio_por_frase_st", "energia_desvio_db", "vitalidad_0_100", "arousal", "lufs", "pico_real_dbtp", "recorte_pct") if k in total}, ensure_ascii=False))


if __name__ == "__main__":
    main()
