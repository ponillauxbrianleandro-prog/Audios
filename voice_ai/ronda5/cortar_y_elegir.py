#!/usr/bin/env python3
"""Mide las tomas de cada bloque, corta la mejor en líneas y arma `narracion_v8/` (un .wav por línea + durs + métricas) y, si se pide, una muestra continua.

  voice_ai/.venv_eval/bin/python voice_ai/ronda5/cortar_y_elegir.py --cands voice_ai/ronda5/cands_muestra --salida voice_ai/ronda5/muestra [--lineas 01_0,...] [--muestra voice_ai/ronda5/muestra_v8]

Pasos por bloque: (1) mide cada toma con los mismos «oídos» (parecido al hablante nuevo, WER, DNSMOS, estabilidad, ritmo) y guarda las palabras de Whisper;
(2) filtros duros (parecido, WER, caída final, cortes, ritmo, silencios largos, cobertura del texto) y puntaje de naturalidad; (3) la mejor toma se corta en líneas por la
alineación texto↔palabras reconocidas (se parte en el hueco entre palabras, en su punto de menor energía); (4) cada línea se recorta, se acerca al nivel común y se guarda.
Reanudable: las medidas se guardan en `<cands>/_medidas.json`.
"""
import argparse
import difflib
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(AQUI.parent))
sys.path.insert(0, str(AQUI.parent / "ronda4"))
import grupos_v8 as GR  # noqa: E402
import guion_lineas as GL  # noqa: E402
import ritmo_voz as RV  # noqa: E402
import medir_estabilidad as ME  # noqa: E402
import voz_fx as FX  # noqa: E402
import dsp_pro as D  # noqa: E402
from ojos_voz import OjosVoz, _norm  # noqa: E402
import seleccionar_v2 as S  # noqa: E402

REFS = sorted((AQUI / "ref").glob("c[1-5].wav"))
# umbrales de la ronda 5 (el techo de parecido de su propio audio es 0,835, no 0,90 como en la ronda 4)
SIM_MIN, WER_MAX, CAIDA_MIN, CORTES_MAX = 0.68, 0.25, -2.5, 55.0
SPS_RANGO = (5.4, 8.6)
SILENCIO_MAX_S = 1.0
COBERTURA = (0.80, 1.25)
NIVEL_MARCA_DB = {"aparte": -3.0, "ternura": -2.0}
S.SIM_MIN, S.WER_MAX, S.CAIDA_MIN, S.CORTES_MAX, S.SPS_RANGO = SIM_MIN, WER_MAX, CAIDA_MIN, CORTES_MAX, SPS_RANGO


def _cargar(w):
    x, sr = sf.read(w, dtype="float32")
    return (x.mean(1) if x.ndim > 1 else x), sr


def silencios(x, sr, db=-45.0, min_s=0.06):
    """Huecos de silencio (i0, i1) en muestras, con umbral relativo al percentil 98 del RMS de 10 ms."""
    h = int(0.01 * sr)
    n = len(x) // h
    rms = np.sqrt((x[:n * h].reshape(n, h) ** 2).mean(1) + 1e-12)
    ref = np.percentile(rms, 98)
    bajo = 20 * np.log10(rms / (ref + 1e-12)) < db
    out, i = [], 0
    while i < n:
        if bajo[i]:
            j = i
            while j < n and bajo[j]:
                j += 1
            if (j - i) * 0.01 >= min_s:
                out.append((i * h, j * h))
            i = j
        else:
            i += 1
    return out


def _pal_norm(p):
    return _norm(p).strip()


def limites_lineas(textos, palabras, x, sr):
    """Posiciones (en muestras) de los cortes entre líneas consecutivas del bloque.
    textos: texto de cada línea; palabras: [{w,t0,t1}] de Whisper sobre el bloque. Devuelve (cortes, calidad) con calidad = proporción del texto alineado."""
    esperado = [_norm(t) for t in textos]
    E = " ".join(esperado)
    cortes_E, pos = [], 0
    for t in esperado[:-1]:
        pos += len(t)
        cortes_E.append(pos)          # el espacio entre líneas
        pos += 1
    R, tiempo = "", []                # reconocido: cadena normalizada y tiempo de cada carácter
    for p in palabras:
        n = _pal_norm(p["w"])
        if not n:
            continue
        if R:
            R += " "
            tiempo.append(p["t0"])
        for k, ch in enumerate(n):
            R += ch
            tiempo.append(p["t0"] + (p["t1"] - p["t0"]) * (k + 0.5) / len(n))
    sm = difflib.SequenceMatcher(None, E, R, autojunk=False)
    bloques = [b for b in sm.get_matching_blocks() if b.size > 0]
    calidad = sum(b.size for b in bloques) / max(1, len(E))
    cortes = []
    gaps = silencios(x, sr, db=-42.0, min_s=0.05)
    for ce in cortes_E:
        # índice reconocido equivalente: bloque que contiene ce o interpolación entre bloques vecinos
        r = None
        for b in bloques:
            if b.a <= ce < b.a + b.size:
                r = b.b + (ce - b.a)
                break
        if r is None:
            ant = [b for b in bloques if b.a + b.size <= ce]
            sig = [b for b in bloques if b.a > ce]
            if ant and sig:
                a_, s_ = ant[-1], sig[0]
                r = a_.b + a_.size + (ce - (a_.a + a_.size)) * ((s_.b - (a_.b + a_.size)) / max(1, s_.a - (a_.a + a_.size)))
                r = int(r)
            elif ant:
                r = ant[-1].b + ant[-1].size
            else:
                r = 0
        r = int(min(max(r, 0), len(tiempo) - 1))
        t = tiempo[r]
        # el hueco de silencio más cercano a t (±0,45 s) o, si no hay, el mínimo de energía en esa ventana
        cand = [(abs((g0 + g1) / 2 / sr - t), g0, g1) for g0, g1 in gaps if abs((g0 + g1) / 2 / sr - t) < 0.45]
        if cand:
            _, g0, g1 = min(cand)
            cortes.append(int((g0 + g1) / 2))
        else:
            a, b = int(max(0, (t - 0.25) * sr)), int(min(len(x), (t + 0.25) * sr))
            h = int(0.01 * sr)
            seg = x[a:b]
            m = len(seg) // h
            e = np.sqrt((seg[:m * h].reshape(m, h) ** 2).mean(1))
            cortes.append(int(a + (int(np.argmin(e)) + 0.5) * h))
    for k in range(1, len(cortes)):
        cortes[k] = max(cortes[k], cortes[k - 1] + int(0.3 * sr))     # orden estricto
    return cortes, calidad


def recortar(x, sr, db=-42.0, margen=0.03):
    h = max(1, int(0.01 * sr))
    n = len(x) // h
    if n < 3:
        return x
    rms = np.sqrt((x[:n * h].reshape(n, h) ** 2).mean(1) + 1e-12)
    ref = np.percentile(rms, 98)
    act = np.where(20 * np.log10(rms / (ref + 1e-12)) > db)[0]
    if not len(act):
        return x
    return x[max(0, int(act[0] * h - margen * sr)): min(len(x), int((act[-1] + 1) * h + margen * sr))]


def medir_toma(o, w, texto, cache, cache_f):
    st = Path(w).stat()
    clave = "%s|%d|%s" % (Path(w).name, st.st_size, hashlib.md5(texto.encode()).hexdigest()[:8])
    if clave not in cache:
        x16 = RV.cargar16(w)
        pal = RV.palabras_whisper(x16)
        r = o.medir(w, texto=texto)
        e = ME.estabilidad(x16, pal)
        cache[clave] = dict(r=r, e=e, palabras=pal)
        cache_f.write_text(json.dumps(cache, ensure_ascii=False, default=float))
    c = cache[clave]
    return c["r"], c["e"], c["palabras"]


def fallas_extra(w, texto, palabras):
    x, sr = _cargar(w)
    f = []
    sil = silencios(x, sr, db=-42.0, min_s=SILENCIO_MAX_S)
    # silencio largo en el interior (no en los extremos)
    for g0, g1 in sil:
        if g0 > 0.3 * sr and g1 < len(x) - 0.3 * sr:
            f.append("silencio interno de %.1f s" % ((g1 - g0) / sr))
            break
    E = _norm(texto)
    R = " ".join(_pal_norm(p["w"]) for p in palabras)
    cob = len(R) / max(1, len(E))
    if not (COBERTURA[0] <= cob <= COBERTURA[1]):
        f.append("cobertura del texto %.2f" % cob)
    return f


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cands", required=True)
    ap.add_argument("--salida", required=True)
    ap.add_argument("--lineas", default="")
    ap.add_argument("--muestra", default="", help="prefijo de salida de una muestra continua (wav+mp3+informe) con la cadena final")
    ap.add_argument("--semilla-pausas", type=int, default=5)
    a = ap.parse_args()
    cands, out = Path(a.cands), Path(a.salida)
    (out / "linea").mkdir(parents=True, exist_ok=True)
    L = {l["id"]: l for l in GL.lineas()}
    G = GR.grupos()
    if a.lineas:
        want = set(a.lineas.split(","))
        G = [g for g in G if want & set(g["ids"])]
    o = OjosVoz(refs=REFS, con_arousal=True)
    cache_f = cands / "_medidas.json"
    cache = json.loads(cache_f.read_text()) if cache_f.exists() else {}
    elegidas, informe = {}, {}
    for g in G:
        tomas = sorted(cands.glob(g["id"] + "__*.wav"))
        if not tomas:
            continue
        filas = []
        for w in tomas:
            r, e, pal = medir_toma(o, w, g["texto"], cache, cache_f)
            f = S.filtros(r, e) + fallas_extra(w, g["texto"], pal)
            filas.append(dict(w=w, r=r, e=e, pal=pal, p=S.puntaje(r, e), f=f))
        ok = [t for t in filas if not t["f"]]
        aviso = None
        if ok:
            mejor = max(ok, key=lambda t: t["p"])
        else:
            mejor = max(filas, key=lambda t: t["p"] - 0.5 * len(t["f"]))
            aviso = "ninguna toma cumple los filtros: " + "; ".join(mejor["f"])
        x, sr = _cargar(mejor["w"])
        textos = [L[i]["tts"] for i in g["ids"]]
        cortes, cal = limites_lineas(textos, mejor["pal"], x, sr) if len(g["ids"]) > 1 else ([], 1.0)
        bordes = [0] + cortes + [len(x)]
        for k, lid in enumerate(g["ids"]):
            elegidas[lid] = dict(x=recortar(x[bordes[k]:bordes[k + 1]], sr), sr=sr)
        informe[g["id"]] = dict(elegida=mejor["w"].stem, puntaje=mejor["p"], similitud=mejor["r"]["similitud_hablante"], wer=mejor["r"].get("wer"), arousal=mejor["r"].get("arousal"),
                                dnsmos=mejor["r"]["dnsmos_ovrl"], vitalidad=mejor["r"].get("vitalidad_0_100"), sps=mejor["r"].get("sil_s_articulacion"), wpm=mejor["r"].get("pal_min_articulacion"),
                                caida_final_st=S._cai(mejor["e"]), cortes_min=mejor["e"]["cortes_sonoros_min"], saltos_min=mejor["e"]["saltos_f0_intra_min"], lineas=g["ids"],
                                calidad_alineacion=round(cal, 3), aviso=aviso,
                                tomas=[dict(t=t["w"].stem, p=t["p"], sim=t["r"]["similitud_hablante"], wer=t["r"].get("wer"), fallas=t["f"]) for t in filas])
        print(g["id"], mejor["w"].stem, "p=%.2f sim=%.3f wer=%s vit=%s wpm=%s alin=%.2f" % (mejor["p"], mejor["r"]["similitud_hablante"], mejor["r"].get("wer"),
              mejor["r"].get("vitalidad_0_100"), mejor["r"].get("pal_min_articulacion"), cal), "|", aviso or "ok", flush=True)
    ids = [i for i in L if i in elegidas]
    niv = {i: FX.nivel_habla_db(elegidas[i]["x"], elegidas[i]["sr"]) for i in ids}
    desv = {i: sum(NIVEL_MARCA_DB.get(m, 0.0) for m in L[i]["marcas"]) for i in ids}
    T = float(np.median([niv[i] - desv[i] for i in ids]))
    durs, finales = {}, {}
    for i in ids:
        g_ = float(np.clip(T + desv[i] - niv[i], -4.0, 4.0))
        y, _ = D.limitador(elegidas[i]["x"] * 10 ** (g_ / 20), elegidas[i]["sr"], techo_db=-1.5)
        y = y.astype(np.float32)
        sf.write(out / "linea" / (i + ".wav"), y, elegidas[i]["sr"])
        durs[i] = round(len(y) / elegidas[i]["sr"], 3)
        finales[i] = y
    (out / "durs_v8.json").write_text(json.dumps(durs, indent=0, ensure_ascii=False))
    (out / "informe.json").write_text(json.dumps(informe, indent=1, ensure_ascii=False, default=float))
    print("líneas escritas:", len(ids), "| duración total %.1f s" % sum(durs.values()), flush=True)
    if a.muestra and ids:
        from cadena_v8 import voz_final
        rng = np.random.RandomState(a.semilla_pausas)
        sr = elegidas[ids[0]]["sr"]
        partes = []
        for i in ids:
            partes.append(finales[i])
            fin = L[i]["pantalla"].rstrip()[-1:]
            partes.append(np.zeros(int(sr * (float(np.clip(rng.lognormal(-1.55, 0.85), 0.08, 1.0)) + (0.08 if fin in "?:" else 0.0) + (0.10 if "pausa" in L[i]["marcas"] else 0.0))), np.float32))
        y = voz_final(np.concatenate(partes[:-1]), sr, lufs=-15.0)
        pref = Path(a.muestra)
        sf.write(str(pref) + ".wav", y, sr)
        import subprocess
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(pref) + ".wav", "-codec:a", "libmp3lame", "-b:a", "192k", str(pref) + ".mp3"], check=True)
        texto = " ".join(L[i]["tts"] for i in ids)
        total = o.medir(str(pref) + ".wav", texto=texto)
        x16 = RV.cargar16(str(pref) + ".wav")
        est = ME.estabilidad(x16, RV.palabras_whisper(x16))
        total.update({"est_" + k: v for k, v in est.items() if k != "duracion_s"})
        total["lufs"] = round(D.lufs(y.astype(np.float64), sr), 2)
        total["pico_real_dbtp"] = round(D.pico_real_db(y.astype(np.float64), sr), 2)
        Path(str(pref) + "_informe.json").write_text(json.dumps(dict(por_bloque=informe, total=total), indent=1, ensure_ascii=False, default=float))
        print(json.dumps({k: total[k] for k in total if k in ("dur_s", "similitud_hablante", "wer", "dnsmos_ovrl", "pal_min_articulacion", "pausa_media_s", "f0_rango_p5_p95_st", "vitalidad_0_100",
                                                              "arousal", "lufs", "pico_real_dbtp") or k.startswith("est_")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
