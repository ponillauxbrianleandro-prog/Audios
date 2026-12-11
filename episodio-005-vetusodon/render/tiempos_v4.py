#!/usr/bin/env python3
"""Línea de tiempo del documental v4: escenas del guion con tiempos REALES de la voz.

  python3 tiempos_v4.py            resumen (duración total, por escena) y escribe render/linea_tiempo.json
  from tiempos_v4 import cargar    -> lista de escenas: dict(esc, titulo, paleta, clima, luz, t0, dur, lineas=[dict(id,t,dur,texto,marcas)], notas=[...], globos=[...])

Duración de cada línea: narracion/durs_v4.json (voz final) → narracion/durs_pre.json (voz humanizada antes de la conversión; la
conversión conserva el largo) → estimación por palabras. Entre líneas hay un silencio corto (la humanización ya agrega pausas internas).
"""
import json
import re
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
sys.path.insert(0, str(RAIZ / "voice_ai"))
import guion_lineas  # noqa: E402

GUION = AQUI.parent / "guion_v6.md"
NAR6 = RAIZ / "voice_ai" / "narracion_v6"
NAR7 = RAIZ / "voice_ai" / "narracion_v7"            # ronda 4: voz más gruesa, sin saltos (se usa SOLO si está completa: 171 líneas)
NAR8 = RAIZ / "voice_ai" / "narracion_v8"            # ronda 5: voz del audio nuevo del autor (Qwen3-TTS por bloques); se usa SOLO si está completa


def _v7_completa():
    f = NAR7 / "durs_v7.json"
    try:
        return f.exists() and len(json.loads(f.read_text())) >= 171
    except Exception:  # noqa: BLE001
        return False


def _v8_completa():
    f = NAR8 / "durs_v8.json"
    try:
        return f.exists() and len(json.loads(f.read_text())) >= 171
    except Exception:  # noqa: BLE001
        return False


NAR = NAR8 if _v8_completa() else (NAR7 if _v7_completa() else NAR6)
DURS_NOMBRE = "durs_v8.json" if NAR is NAR8 else ("durs_v7.json" if NAR is NAR7 else "durs_v6.json")
GAP_LINEA = 0.30            # silencio entre líneas de una escena
LEAD_ESC = 0.50             # arranque de escena (coincide con la transición de papel rasgado)
COLA_ESC = 0.45
GAG_ESCENA, GAG_ANTES_DE, GAG_DUR = "24", "24_3", 19.0     # el gag de suscripción se inserta antes de «Seguimos»
FPS = 24


def _durs():
    """durs_pre.json (exacta, antes de la conversión) completada con durs_v4.json (voz final) donde ya exista."""
    d, fuente = {}, "estimación"
    # La línea de tiempo se FIJA con durs_pre.json (exacta antes de la conversión; la conversión cambia ≤ 12 ms por línea). Así el video ya
    # renderizado y la mezcla comparten siempre los mismos tiempos aunque la narración final se siga generando.
    for nombre in (DURS_NOMBRE,):
        f = NAR / nombre
        if f.exists():
            d.update(json.loads(f.read_text()))
            fuente = nombre if fuente == "estimación" else f"{fuente}+{nombre}"
    return d, fuente


def escenas_texto():
    """Escenas con sus metadatos y las líneas `~`, GLOBO/DATO/CITA tal como están en el guion."""
    out, cur = [], None
    for l in GUION.read_text(encoding="utf-8").splitlines():
        m = re.match(r"## (\d+[a-z]?)\s*·\s*(.+?)\s*\|\s*paleta:\s*([^|]+?)\s*\|\s*clima:\s*([^|]+?)\s*\|\s*luz:\s*(.+?)\s*$", l)
        if m:
            cur = dict(esc=m.group(1), titulo=m.group(2), paleta=m.group(3).strip().lower(), clima=m.group(4).strip().lower(),
                       luz=m.group(5).strip().lower(), notas=[], globos=[])
            out.append(cur)
            continue
        if cur is None:
            continue
        if l.startswith("~"):
            cur["notas"].append(l[1:].strip())
        m = re.match(r"(GLOBO|DATO|CITA)\[([^\]]+)\]:\s*(.+)", l)
        if m:
            cur["globos"].append(dict(tipo=m.group(1), quien=m.group(2), texto=m.group(3).strip()))
    return out


def cargar(pre=False):
    d, fuente = _durs()
    L = guion_lineas.lineas()
    por_esc = {}
    for x in L:
        por_esc.setdefault(x["esc"], []).append(x)
    escs, t = [], 0.0
    for e in escenas_texto():
        ls, tl = [], LEAD_ESC
        for x in por_esc.get(e["esc"], []):
            dd = d.get(x["id"]) or max(1.2, len(x["pantalla"].split()) * 0.40 + 0.3)
            if e["esc"] == GAG_ESCENA and x["id"] == GAG_ANTES_DE:
                tl += GAG_DUR
            ls.append(dict(id=x["id"], t=round(tl, 3), dur=round(dd, 3), texto=x["pantalla"], marcas=x["marcas"], enfasis=x["enfasis"]))
            tl += dd + GAP_LINEA
        dur = round(tl - GAP_LINEA + COLA_ESC, 3)
        e = dict(e, t0=round(t, 3), dur=dur, lineas=ls, fuente_durs=fuente)
        escs.append(e)
        t += dur
    return escs


if __name__ == "__main__":
    E = cargar()
    tot = E[-1]["t0"] + E[-1]["dur"]
    (AQUI / "linea_tiempo.json").write_text(json.dumps(E, ensure_ascii=False, indent=1))
    print(f"fuente de duraciones: {E[0]['fuente_durs']} · {len(E)} escenas · {sum(len(e['lineas']) for e in E)} líneas · total {tot/60:.2f} min ({tot*FPS:.0f} cuadros)")
    for e in E:
        print(f"  {e['esc']:>4} {e['t0']/60:6.2f} min  {e['dur']:6.1f}s  {len(e['lineas']):2d} líneas  {e['paleta']}/{e['luz']}  {e['titulo']}")
