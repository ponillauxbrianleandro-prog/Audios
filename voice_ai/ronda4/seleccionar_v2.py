#!/usr/bin/env python3
"""Elige la mejor toma MONTADA de cada línea con los «oídos» de ronda 2 + los de estabilidad de ronda 4, y arma la muestra v2 (continua).

  voice_ai/.venv_eval/bin/python voice_ai/ronda4/seleccionar_v2.py --mont voice_ai/ronda4/mont --lineas 01_0,... --salida voice_ai/ronda4/muestra_v2

Filtros DUROS (una toma que no los cumple solo se usa si ninguna los cumple, y se avisa):
  parecido con la voz del autor (ECAPA) ≥ 0,72 · error de palabras ≤ 0,25 · caída final de F0 ≥ −2,0 st (la voz «triste») · cortes sonoro-sordo («hipo») ≤ 45/min
  · ritmo de articulación entre 5,6 y 8,4 síl/s (si el montaje tuvo que estirar más de ×1,16 queda fuera de rango)
Puntaje (mayor = mejor):
  1,2·parecido + 1,0·vida (arousal) + 0,6·rango F0 + 0,6·variedad por frase + 0,8·ritmo + 0,8·grupos de aliento (palabras por grupo / 9)
  − 3·WER − 0,5·máx(0, 3,2 − DNSMOS) − 0,5·cortes − 0,5·ráfagas agudas − 0,4·saltos de F0 − 0,8·(caída final < −1,5 st) − 0,5·(caída bajo −0,3 st, continuo)
"""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
sys.path.insert(0, str(AQUI.parent / "ronda2"))
import guion_lineas as GL  # noqa: E402
import dsp_pro as D  # noqa: E402
import ritmo_voz as RV  # noqa: E402
import medir_estabilidad as ME  # noqa: E402
from ojos_voz import OjosVoz  # noqa: E402

SIM_MIN, WER_MAX, CAIDA_MIN, CORTES_MAX = 0.72, 0.25, -2.0, 45.0
SPS_RANGO = (5.6, 8.4)
_PAL = {}
_orig_pw = RV.palabras_whisper


def _pw_cache(x, modelo="small"):
    k = hashlib.md5(x[:4000].tobytes() + str(len(x)).encode()).hexdigest()
    if k not in _PAL:
        _PAL[k] = _orig_pw(x, modelo)
    return _PAL[k]


RV.palabras_whisper = _pw_cache


def _cai(e):
    """Caída final de F0 de la toma (st); una línea muy corta (24_3) no tiene oración medible: cuenta como 0 (neutra)."""
    v = e.get("caida_final_frase_st")
    return 0.0 if v is None else float(v)


def clip(v, a=0.0, b=1.0):
    return float(min(b, max(a, v)))


def puntaje(r, e):
    art = r.get("sil_s_articulacion") or 0
    ritmo = 1.0 if 6.4 <= art <= 7.6 else (clip(1 - (6.4 - art) / 1.2) if art < 6.4 else clip(1 - (art - 7.6) / 1.2))
    p = (1.2 * clip((r["similitud_hablante"] - 0.70) / 0.15) + 1.0 * clip(r.get("arousal", 0) / 0.70) + 0.6 * clip(r["f0_rango_p5_p95_st"] / 16.0)
         + 0.6 * clip((r.get("f0_desvio_por_frase_st") or 0) / 4.5) + 0.8 * ritmo + 0.8 * clip((e.get("palabras_por_grupo_mediana") or 0) / 9.0)
         - 3.0 * r.get("wer", 0) - 0.5 * max(0.0, 3.2 - r["dnsmos_ovrl"]) - 0.5 * clip(e["cortes_sonoros_min"] / 60.0) - 0.5 * clip(e["rafagas_agudas_min"] / 80.0)
         - 0.4 * clip(e["saltos_f0_intra_min"] / 100.0) - (0.8 if _cai(e) < -1.5 else 0.0)
         - 0.5 * clip((-0.3 - _cai(e)) / 1.5))             # además, castigo continuo: la referencia termina a +0,2 st (la caída es lo «triste»)
    return round(p, 3)


def filtros(r, e):
    f = []
    if r["similitud_hablante"] < SIM_MIN:
        f.append("parecido %.2f < %.2f" % (r["similitud_hablante"], SIM_MIN))
    if r.get("wer", 0) > WER_MAX:
        f.append("WER %.2f > %.2f" % (r.get("wer", 0), WER_MAX))
    if _cai(e) < CAIDA_MIN:
        f.append("caída final %.1f st" % _cai(e))
    if e["cortes_sonoros_min"] > CORTES_MAX:
        f.append("cortes %.0f/min" % e["cortes_sonoros_min"])
    art = r.get("sil_s_articulacion") or 0
    if not (SPS_RANGO[0] <= art <= SPS_RANGO[1]):
        f.append("ritmo %.1f síl/s" % art)
    return f


def medir_toma(o, w, texto, cache, cache_f):
    st = Path(w).stat()
    clave = "%s|%d|%d|%s" % (Path(w).name, st.st_size, int(st.st_mtime), hashlib.md5(texto.encode()).hexdigest()[:8])
    if clave not in cache:
        r = o.medir(w, texto=texto)
        x = RV.cargar16(w)
        e = ME.estabilidad(x, RV.palabras_whisper(x))
        cache[clave] = dict(r=r, e=e)
        cache_f.write_text(json.dumps(cache, ensure_ascii=False, default=float))
    return cache[clave]["r"], cache[clave]["e"]


PAUSA_MU, PAUSA_SIGMA, PAUSA_TOPE = -1.55, 0.85, 1.0


def pausa_entre_lineas(rng, fin, marcas):
    return float(np.clip(rng.lognormal(PAUSA_MU, PAUSA_SIGMA), 0.08, PAUSA_TOPE)) + (0.08 if fin in "?:" else 0.0) + (0.10 if "pausa" in marcas else 0.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mont", required=True)
    ap.add_argument("--lineas", required=True)
    ap.add_argument("--salida", required=True)
    ap.add_argument("--lufs", type=float, default=-16.0)
    ap.add_argument("--semilla-pausas", type=int, default=5)
    a = ap.parse_args()
    mont = Path(a.mont)
    L = {l["id"]: l for l in GL.lineas()}
    o = OjosVoz()
    cache_f = mont / "_medidas.json"
    cache = json.loads(cache_f.read_text()) if cache_f.exists() else {}
    rng = np.random.RandomState(a.semilla_pausas)
    partes, informe = [], {}
    sr = 24000
    for lid in a.lineas.split(","):
        filas = []
        for w in sorted(mont.glob("%s__ref*.wav" % lid)):
            r, e = medir_toma(o, w, L[lid]["tts"], cache, cache_f)
            filas.append(dict(w=w, r=r, e=e, p=puntaje(r, e), f=filtros(r, e)))
        if not filas:
            print(lid, "SIN TOMAS", flush=True)
            continue
        ok = [f for f in filas if not f["f"]]
        aviso = None
        if ok:
            mejor = max(ok, key=lambda f: f["p"])
        else:
            mejor = max(filas, key=lambda f: f["p"] - 0.5 * len(f["f"]))
            aviso = "ninguna toma cumple los filtros; se usó la de mejor puntaje (falla: %s)" % "; ".join(mejor["f"])
        x, sr = sf.read(mejor["w"], dtype="float32")
        partes.append(x)
        fin = L[lid]["pantalla"].rstrip()[-1:]
        partes.append(np.zeros(int(sr * pausa_entre_lineas(rng, fin, L[lid]["marcas"])), np.float32))
        informe[lid] = dict(elegida=mejor["w"].stem, puntaje=mejor["p"], similitud=mejor["r"]["similitud_hablante"], wer=mejor["r"].get("wer"), arousal=mejor["r"].get("arousal"),
                            articulacion_sil_s=mejor["r"].get("sil_s_articulacion"), caida_final_st=_cai(mejor["e"]), cortes_min=mejor["e"]["cortes_sonoros_min"],
                            palabras=len(L[lid]["tts"].split()), aviso=aviso,
                            tomas=[dict(t=f["w"].stem, p=f["p"], sim=f["r"]["similitud_hablante"], wer=f["r"].get("wer"), fallas=f["f"]) for f in filas])
        print(lid, mejor["w"].stem, "p=%.2f sim=%.3f wer=%s arousal=%s sps=%s caída=%.1f" % (mejor["p"], mejor["r"]["similitud_hablante"], mejor["r"].get("wer"), mejor["r"].get("arousal"),
              mejor["r"].get("sil_s_articulacion"), _cai(mejor["e"])), "|", aviso or "ok", flush=True)
    y = np.concatenate(partes[:-1]).astype(np.float64)
    from scipy import signal
    y = signal.sosfilt(signal.butter(2, 40 / (sr / 2), "highpass", output="sos"), y)
    y *= 10 ** ((a.lufs - D.lufs(y, sr)) / 20)
    y, red = D.limitador(y, sr, techo_db=-1.5)
    out = Path(a.salida)
    out.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out) + ".wav", y.astype(np.float32), sr)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(out) + ".wav", "-codec:a", "libmp3lame", "-b:a", "192k", str(out) + ".mp3"], check=True)
    texto = " ".join(L[l]["tts"] for l in a.lineas.split(",") if l in informe)
    total = o.medir(str(out) + ".wav", texto=texto)
    x16 = RV.cargar16(str(out) + ".wav")
    est = ME.estabilidad(x16, RV.palabras_whisper(x16))
    total.update({"est_" + k: v for k, v in est.items() if k != "duracion_s"})
    total["lufs"] = round(D.lufs(y, sr), 2)
    total["pico_real_dbtp"] = round(D.pico_real_db(y, sr), 2)
    total["recorte_pct"] = round(float((np.abs(y) >= 0.999).mean() * 100), 4)
    (Path(str(out) + "_informe.json")).write_text(json.dumps(dict(por_linea=informe, total=total), indent=1, ensure_ascii=False, default=float))
    print(json.dumps({k: total[k] for k in total if k.startswith("est_") or k in ("dur_s", "similitud_hablante", "wer", "dnsmos_ovrl", "pal_min_articulacion", "pausa_media_s", "f0_rango_p5_p95_st",
                                                                                  "vitalidad_0_100", "arousal", "lufs", "pico_real_dbtp", "recorte_pct")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
