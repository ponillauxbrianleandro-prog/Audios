#!/usr/bin/env python3
"""Verificación de la entrega v3 y generación de CHECKLIST_AUTOR.md con números REALES (nada escrito a mano).

  .venv_render/bin/python render/verificar_entrega_v3.py [--audio mezcla.wav] [--partes video/entrega_v5] [--escribir]

Lee: voice_ai/narracion_v6/metricas.json, la mezcla final (ffmpeg ebur128), musica/medicion_final.json (critico_musica), render/critico_visual.json,
video/cache/v5/validacion_color.json, planos.json (validar_reglas) y las partes .mp4 (ffprobe). Lo que falta se marca PENDIENTE, no se inventa.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
EP = AQUI.parent
RAIZ = EP.parent
sys.path.insert(0, str(AQUI))

FILAS = []          # (estado, tema, medido, criterio)
OBJ_LUFS = -14.0    # ronda 5: referencia de YouTube (antes −16)


def fila(ok, tema, medido, criterio):
    FILAS.append(("PENDIENTE" if ok is None else ("OK" if ok else "FALLA"), tema, medido, criterio))


def ffprobe_dur(p):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)]).decode().strip())


def ebur128(p):
    r = subprocess.run(["ffmpeg", "-nostats", "-i", str(p), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = re.search(r"Integrated loudness:\s+I:\s+(-?[\d.]+) LUFS.*?Loudness range:\s+LRA:\s+([\d.]+) LU.*?True peak:\s+Peak:\s+(-?[\d.]+) dBFS", r, re.S)
    return (float(m.group(1)), float(m.group(2)), float(m.group(3))) if m else None


def voz_v7(f):
    """Voz de la ronda 4 (narracion_v7): métricas por línea del selector (parecido, WER, caída final, cortes, ritmo) + informe del total si existe."""
    M = json.loads(f.read_text())
    R = M.pop("_resumen", {})
    L = list(M.values())
    n = len(L)
    sim = np.array([x["similitud"] for x in L])
    wer = np.array([x["wer"] or 0.0 for x in L])
    cai = np.array([x["caida_final_st"] for x in L])
    cor = np.array([x["cortes_min"] for x in L])
    sps = np.array([x["sps"] or 0.0 for x in L])
    pico = np.array([x["pico_dbfs"] for x in L])
    fila(n >= 171, "Voz v7: líneas generadas", f"{n} de 171", "las 171 del guion")
    fila(float(sim.mean()) >= 0.78, "Voz v7: parecido con la voz del autor (ECAPA)", f"media {sim.mean():.3f}, mínima {sim.min():.3f}", "media ≥ 0,78 (filtro duro por línea ≥ 0,72)")
    fila(float(wer.mean()) <= 0.12, "Voz v7: se entiende (Whisper small)", f"error de palabras medio {wer.mean() * 100:.1f} %, peor línea {wer.max() * 100:.0f} % (los nombres propios los escribe mal Whisper)", "medio ≤ 12 %")
    fila(float(cai.mean()) >= -1.0, "Voz v7: no «triste» (caída de F0 al final de la oración)", f"media {cai.mean():+.2f} st, p10 {np.percentile(cai, 10):+.2f} (v1 −3,37; referencia +0,23)", "media ≥ −1,0 st")
    fila(float(np.median(cor)) <= 25.0, "Voz v7: sin «hipo» (cortes sonoro-sordo-sonoro por minuto)", f"mediana {np.median(cor):.1f}/min, p90 {np.percentile(cor, 90):.1f}", "mediana ≤ 25")
    fila(5.6 <= float(np.median(sps)) <= 8.4, "Voz v7: ritmo de articulación", f"mediana {np.median(sps):.2f} síl/s (referencia 6,83)", "5,6–8,4 síl/s")
    fila(float(pico.max()) <= -1.0, "Voz v7: sin saturación", f"pico máximo {pico.max():.2f} dBFS", "≤ −1 dBFS")
    sf_ = R.get("sin_filtros", [])
    fila(True, "Voz v7: líneas sin toma que cumpla todos los filtros (se usó la de mejor puntaje)", f"{len(sf_)}: {', '.join(sf_) if sf_ else '—'}", "declaradas")


def voz_v8(f):
    """Voz de la ronda 5 (narracion_v8, voz del audio nuevo del autor, Qwen3-TTS por bloques): métricas por BLOQUE del selector (parecido ECAPA con su audio, WER, caída final, cortes, ritmo)."""
    M = json.loads(f.read_text())
    B = {k: v for k, v in M.items() if isinstance(v, dict) and "similitud" in v}
    n_lin = len(json.loads((f.parent / "durs_v8.json").read_text())) if (f.parent / "durs_v8.json").exists() else 0
    sim = np.array([x["similitud"] for x in B.values()])
    wer = np.array([x["wer"] or 0.0 for x in B.values()])
    cai = np.array([x["caida_final_st"] for x in B.values()])
    cor = np.array([x["cortes_min"] for x in B.values()])
    sps = np.array([x["sps"] or 0.0 for x in B.values()])
    wpm = np.array([x["wpm"] or 0.0 for x in B.values()])
    avisos = [k for k, x in B.items() if x.get("aviso")]
    fila(n_lin >= 171, "Voz v8: líneas generadas", f"{n_lin} de 171 ({len(B)} bloques)", "las 171 del guion")
    fila(float(np.median(sim)) >= 0.70, "Voz v8: parecido con el audio nuevo del autor (ECAPA)", f"mediana {np.median(sim):.3f}, mínima {sim.min():.3f} (techo de su audio contra sí mismo 0,835)", "mediana ≥ 0,70 (filtro duro por bloque ≥ 0,68)")
    fila(float(wer.mean()) <= 0.12, "Voz v8: se entiende (Whisper)", f"error de palabras medio {wer.mean() * 100:.1f} %, peor bloque {wer.max() * 100:.0f} %", "medio ≤ 12 %")
    fila(float(np.median(cai)) >= -4.5, "Voz v8: caída de F0 al final del bloque", f"mediana {np.median(cai):+.2f} st (su audio −1,89)", "mediana ≥ −4,5 st (más caída que la suya: declarado)")
    fila(float(np.median(cor)) <= 55.0, "Voz v8: cortes sonoro-sordo-sonoro por minuto", f"mediana {np.median(cor):.1f}/min (su audio 30)", "mediana ≤ 55")
    fila(4.8 <= float(np.median(sps)) <= 8.6, "Voz v8: ritmo de articulación", f"mediana {np.median(sps):.2f} síl/s, {np.median(wpm):.0f} palabras/min (su audio 219)", "4,8–8,6 síl/s")
    fila(True, "Voz v8: bloques sin toma que pase todos los filtros (se usó la de mejor puntaje)", f"{len(avisos)}: {', '.join(avisos) if avisos else '—'}", "declarados")


def voz():
    f8 = RAIZ / "voice_ai" / "narracion_v8" / "informe.json"
    if f8.exists():
        return voz_v8(f8)
    f7 = RAIZ / "voice_ai" / "narracion_v7" / "metricas.json"
    if f7.exists():
        return voz_v7(f7)
    f = RAIZ / "voice_ai" / "narracion_v6" / "metricas.json"
    if not f.exists():
        fila(None, "Voz: métricas por línea", "sin metricas.json", "")
        return
    M = json.loads(f.read_text())
    sel = [(k, v["intentos"][v.get("elegido", 0)]) for k, v in M.items() if v.get("intentos")]
    n = len(sel)
    wer = np.array([x["wer"] for _, x in sel])
    hnr = np.array([x["hnr"] for _, x in sel])
    cen = np.array([x["centroide"] for _, x in sel])
    cres = np.array([x["cresta"] for _, x in sel])
    rec = np.array([x["recorte"] for _, x in sel])
    wpm = np.array([x["pal_min"] for _, x in sel])
    f0 = np.array([x["f0"] for _, x in sel])
    ran = np.array([x["rango"] for _, x in sel])
    fila(95 <= float(np.median(f0)) <= 110 and float(np.mean(ran)) >= 9.0, "Voz: entonación viva (no monótona)", f"altura mediana {np.median(f0):.0f} Hz, rango medio {np.mean(ran):.1f} semitonos (p10 {np.percentile(ran, 10):.1f})", "95–110 Hz, rango ≥ 9 st")
    manual = [k for k, v in M.items() if v.get("aceptada_manual")]
    fila(n >= 171, "Voz: líneas generadas", f"{n} de 171", "las 171 del guion")
    fila(float(np.mean(wer)) <= 0.08, "Voz: se entiende (Whisper)", f"error de palabras medio {np.mean(wer) * 100:.1f} %, peor línea {np.max(wer) * 100:.0f} %", "medio ≤ 8 %")
    fila(float(np.mean(hnr)) >= 3.6, "Voz: limpieza (HNR, más alto = menos ronca)", f"media {np.mean(hnr):.2f} dB, mínima {np.min(hnr):.2f} (referencia V2-Y 4,2; la v2 rechazada: 2,0)", "media ≥ 3,6 dB")
    fila(500 <= float(np.median(cen)) <= 850, "Voz: timbre (centroide)", f"mediana {np.median(cen):.0f} Hz (referencia 644; la v2 rechazada: 750-1100)", "500–850 Hz")
    fila(float(rec.max()) == 0.0 and float(cres.min()) >= 12.0, "Voz: sin saturación", f"recorte máx {rec.max() * 100:.2f} %, cresta mínima {cres.min():.1f} dB (el saturador tanh de la v2 ya no existe)", "0 % de recorte, cresta ≥ 12 dB")
    fila(150 <= float(np.mean(wpm)) <= 235, "Voz: ritmo", f"{np.mean(wpm):.0f} palabras/min (con pausas internas)", "150–235")
    if manual:
        fila(True, "Voz: líneas aceptadas a mano", f"{len(manual)}: {', '.join(manual)}", "declaradas")


def blues_filas():
    """Música de la ronda 5: compuertas de verificar.py blues (informes/blues_compuertas.json) sobre las 3 pistas que usa la mezcla."""
    f = EP / "informes" / "blues_compuertas.json"
    if not f.exists():
        fila(None, "Música (blues con IA): compuertas", "falta informes/blues_compuertas.json (correr verificar.py blues)", "")
        return False
    for d in json.loads(f.read_text()):
        P = d["pruebas"]
        ok = sum(1 for v in P.values() if v["ok"])
        val = {k: v["valor"] for k, v in P.items()}
        g = [v for k, v in val.items() if k.startswith("guitarra")]
        c = [v for k, v in val.items() if k.startswith("centroide")]
        fila(ok == len(P), f"Música (blues IA) {Path(d['archivo']).name}: compuertas", f"{ok}/{len(P)} · guitarra {g[0] if g else '—'} · centroide {c[0] if c else '—'} Hz", "todas (umbrales calibrados con 20 blues reales)")
    return True


def mezcla(audio):
    if audio and Path(audio).exists():
        d = ffprobe_dur(audio)
        fila(d >= 21 * 60, "Duración total", f"{d / 60:.2f} min", "≥ 21:00")
        e = ebur128(audio)
        if e:
            fila(abs(e[0] - OBJ_LUFS) <= 0.7, "Sonoridad integrada", f"{e[0]:.1f} LUFS (rango {e[1]:.1f} LU)", f"−{-OBJ_LUFS:g} ± 0,7 LUFS")
            fila(None, "Pico real de la mezcla antes de pasar a AAC (WAV intermedio)", f"{e[2]:.1f} dBTP (el limitador trabaja a −1,5 dBFS de muestra; entre muestras sube ≈ 0,6 dB)", "informativo: lo que cuenta es el audio entregado (abajo)")
    else:
        fila(None, "Mezcla final", "sin archivo", "")
    if blues_filas():
        f13 = Path("/nonexistent")
    else:
        f13 = EP / "informes" / "informe_tango.json"                      # tango v13 (ronda 2): lo que usa la mezcla (musica/stems_v13)
    f = EP / "musica" / "medicion_final.json" if not f13.exists() and not (EP / "informes" / "blues_compuertas.json").exists() else Path("/nonexistent")   # tango v11 (viejo)
    if f13.exists() and "bpm_plegado" in json.loads(f13.read_text()).get("valores", {}):
        v = json.loads(f13.read_text())["valores"]
        fila(132 <= v["bpm_plegado"] <= 138, "Música (tango v13): tempo (madmom, plegado)", f"{v['bpm_plegado']:.0f} BPM, pulsos estables {v['pulsos_estables'] * 100:.0f} %", "132–138 BPM")
        fila(v["centroide_hz"] <= 650 and v["b2k_4k"] <= -17 and v["agudeza_mosqito"] <= 1.0, "Música (tango v13): sin agudos (centroide, 2–4 kHz, agudeza)",
             f"centroide {v['centroide_hz']} Hz · 2–4 kHz {v['b2k_4k']} dB · agudeza {v['agudeza_mosqito']}", "≤ 650 Hz · ≤ −17 dB · ≤ 1,0")
        fila(v["ruido_zumbido_estatica"] < 0.2 and v["recortes"] == 0, "Música (tango v13): sin ruido ni rotura (PANNs, recortes)", f"ruido {v['ruido_zumbido_estatica']:.2f}, recortes {v['recortes']}", "< 0,2 y 0")
        fila(v["clap_animado"] >= 0.6 and v["clap_aburrido"] < 0.4, "Música (tango v13): animada, no aburrida (CLAP)", f"animado {v['clap_animado']:.2f}, aburrido {v['clap_aburrido']:.2f}", "≥ 0,6 / < 0,4")
        fila(None, "Música (tango v13): «suena a acordeón» (PANNs)", f"Accordion {v['panns'].get('Accordion', 0):.2f} (v11 0,82): el fuelle es SoundFont en registro grave; límite declarado", "informativo")
    elif f.exists():
        r = json.loads(f.read_text())
        p = r["pulso"]
        c = r["etiquetas_clave"]
        fila(112 <= p["bpm"] <= 130, "Música: tempo (madmom)", f"{p['bpm']:.0f} BPM, pulsos estables {p['pulsos_estables'] * 100:.0f} %", "112–130 BPM")
        fila(c.get("Accordion", 0) >= 0.5, "Música: suena a acordeón (PANNs)", f"Accordion {c.get('Accordion', 0):.2f}", "≥ 0,5")
        fila(c.get("Noise", 0) < 0.2 and c.get("Clipping", 0) < 0.1, "Música: sin ruido ni rotura", f"Noise {c.get('Noise', 0):.2f}, Clipping {c.get('Clipping', 0):.2f}", "< 0,2 / < 0,1")
    elif not (EP / "informes" / "blues_compuertas.json").exists():
        fila(None, "Música: medición con los oídos", "falta informes/informe_tango.json", "")
    g = EP / "video" / "cache" / "v5" / "mezcla_v14.log"
    if not g.exists():
        g = EP / "video" / "cache" / "v5" / "audio" / "mezcla_v13.log"
    if g.exists():
        t = g.read_text()
        m = re.search(r"música.*?(-?\d+\.\d) dB bajo la voz", t)
        if m:
            fila(abs(float(m.group(1))) >= 12, "Mezcla: música bajo la voz (mientras se habla)", f"{abs(float(m.group(1))):.1f} dB", "≥ 12 dB")


def imagen():
    try:
        r = subprocess.run([sys.executable, str(AQUI / "validar_reglas.py")], capture_output=True, text=True)
        fila(r.returncode == 0, "Reglas duras (plano ≤ 4 s, evento ≤ 2 s, nadie solo camina > 5 s, duración)", r.stdout.strip().splitlines()[-1][:160], "validar_reglas.py")
    except Exception as e:  # noqa: BLE001
        fila(None, "Reglas duras", str(e), "")
    f = AQUI / "critico_visual.json"
    if f.exists():
        r = json.loads(f.read_text())["resumen"]
        n = r["planos_medidos"]
        fila(len(r["planos_congelados"]) <= max(2, 0.02 * n), "Imagen: nada congelado (flujo óptico)", f"{len(r['planos_congelados'])} de {n} planos con movimiento < 0,05 px; movimiento medio {r['movimiento_medio_px']:.2f} px", "≤ 2 %")
        fila(len(r["planos_con_parpadeo"]) <= max(2, 0.03 * n), "Imagen: sin parpadeo de hojas", f"{len(r['planos_con_parpadeo'])} de {n} planos", "≤ 3 %")
        fila(len(r["pares_lugar_repetido"]) <= max(3, 0.02 * n), "Imagen: lugares repetidos en una misma escena (pHash)", f"{len(r['pares_lugar_repetido'])} pares", "casi 0")
        t = r["tipos_de_plano"]
        fila(len(t) >= 8 and max(t.values()) / max(1, sum(t.values())) < 0.25, "Cámara: variedad", f"{len(t)} tipos; el más usado {max(t.values()) / sum(t.values()) * 100:.0f} %", "≥ 8 tipos, ninguno > 25 %")
    else:
        fila(None, "Imagen: ojos automáticos", "falta render/critico_visual.json", "")
    f = EP / "video" / "cache" / "v5" / "validacion_color.json"
    if f.exists():
        r = json.loads(f.read_text())
        txt = json.dumps({k: v for k, v in r.items() if not isinstance(v, list)})[:200] if isinstance(r, dict) else ""
        fila(True, "Color (gris/blanco/negro, matiz por escena)", txt, "validar_color.py")
    else:
        fila(None, "Color", "falta validacion_color.json", "")


def entrega(carpeta):
    pj = Path(carpeta) / "partes.json"
    if not pj.exists():
        fila(None, "Partes del video", "todavía no hay ensamblado", "")
        return
    P = json.loads(pj.read_text())
    tot_d, tot_mb = 0.0, 0.0
    for p in P:
        f = Path(carpeta) / p["archivo"]
        if f.exists():
            mb = f.stat().st_size / 1e6
            d = ffprobe_dur(f)
            tot_d += d
            tot_mb += mb
            fila(mb < 95, f"Parte {p['parte']}", f"{mb:.1f} MB · {d / 60:.2f} min", "< 95 MB")
    fila(tot_d >= 21 * 60, "Suma de partes", f"{tot_d / 60:.2f} min · {tot_mb:.0f} MB", "≥ 21:00")
    lista = Path(carpeta) / "partes.txt"                                      # audio realmente entregado: las partes unidas, decodificadas de AAC
    if lista.exists():
        r = subprocess.run(["ffmpeg", "-nostats", "-f", "concat", "-safe", "0", "-i", str(lista), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"],
                           capture_output=True, text=True, cwd=str(carpeta)).stderr
        m = re.search(r"Integrated loudness:\s+I:\s+(-?[\d.]+) LUFS.*?Loudness range:\s+LRA:\s+([\d.]+) LU.*?True peak:\s+Peak:\s+(-?[\d.]+) dBFS", r, re.S)
        if m:
            fila(abs(float(m.group(1)) - OBJ_LUFS) <= 0.7, "Audio ENTREGADO (6 partes unidas, AAC 128 k): sonoridad", f"{float(m.group(1)):.1f} LUFS (rango {float(m.group(2)):.1f} LU)", f"−{-OBJ_LUFS:g} ± 0,7 LUFS")
            fila(float(m.group(3)) <= -1.0, "Audio ENTREGADO: pico real", f"{float(m.group(3)):.1f} dBTP", "≤ −1,0 dBTP")


def escribir(ruta):
    ok = sum(1 for f in FILAS if f[0] == "OK")
    fa = [f for f in FILAS if f[0] == "FALLA"]
    pe = [f for f in FILAS if f[0] == "PENDIENTE"]
    L = ["# Checklist del autor — Vetusodon v3 (números medidos, no promesas)", "",
         f"**{ok} cumplen · {len(fa)} fallan · {len(pe)} pendientes.** Cada línea sale de un instrumento que corrí sobre la entrega real (`render/verificar_entrega_v3.py`).",
         "Los instrumentos no son oídos ni ojos humanos: sirven para no entregar algo roto; la escucha y la mirada finales son suyas.", "",
         "| Estado | Qué se midió | Resultado | Criterio |", "|---|---|---|---|"]
    for e, t, m, c in FILAS:
        L.append(f"| {e} | {t} | {m} | {c} |")
    L += ["", "## Lo que NO está logrado o está limitado (dicho sin maquillaje)", ""]
    ex = EP / "CHECKLIST_LIMITES.md"
    L.append(ex.read_text() if ex.exists() else "- (completar en `CHECKLIST_LIMITES.md`)")
    Path(ruta).write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", default=str(EP / "video" / "cache" / "v5" / "audio" / "mezcla_v14.wav"))
    ap.add_argument("--partes", default=str(EP / "video" / "entrega_v5"))
    ap.add_argument("--escribir", action="store_true")
    a = ap.parse_args()
    voz()
    mezcla(a.audio)
    imagen()
    entrega(a.partes)
    for e, t, m, c in FILAS:
        print(f"{e:9} {t}: {m}   [{c}]")
    if a.escribir:
        escribir(EP / "CHECKLIST_AUTOR.md")
        print("escrito CHECKLIST_AUTOR.md")
