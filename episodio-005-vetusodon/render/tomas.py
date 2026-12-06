#!/usr/bin/env python3
"""Gramática de planos v5: convierte la línea de tiempo (tiempos reales de la voz) en una lista de PLANOS como datos.

Reglas duras (las verifica `validar_reglas.py`):
  · ningún plano dura más de 4,0 s (aquí: 1,6–3,8 s)
  · un evento visible nuevo cada ≤ 2,0 s dentro de cada plano de paisaje (viento, insecto, polvo, bicho, hoja…)
  · ningún animal «solo camina» más de 5 s: la acción cambia de un plano al siguiente (olfatear, comer, cavar, alerta, descansar, beber, bostezar…)
  · un solo color dominante por escena (lo aplica `gradiente.py` con las etiquetas paleta|clima|luz)

Cada plano: dict(esc, k, t0 (absoluto, s), dur, modo, tipo, bioma, accion, evento=[(t_rel, nombre)], texto_clave, gfx)
  modo ∈ paisaje | libreta | info | intro | gag | hotel
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from tiempos_v4 import cargar, FPS  # noqa: E402

MAX_PLANO, MIN_PLANO = 3.8, 1.6

TIPOS = ["gran_angular", "medio", "inserto_insecto", "contrapicado", "primerisimo", "silueta", "picado", "travelling", "grua", "inserto_flora"]

# Acciones del Vetusodon en cámara (no repetir «caminar» en planos consecutivos)
ACCIONES = ["olfatear", "caminar", "comer", "alerta", "descansar", "cavar", "beber", "bostezar", "mirar_camara", "rascarse"]

# Catálogo de eventos por bioma/clima (solo fauna y flora válida para el Pérmico tardío: sin flores, pasto, aves, dinosaurios ni Meganeura)
EVENTOS = {
    "base": ["viento_hojas", "insecto_vuelo", "polvo_aire", "hoja_cae"],
    "ribera": ["libelula", "anfibio_orilla", "insecto_tierra", "cucaracha", "ondas_agua"],
    "pantano": ["libelula", "anfibio_orilla", "burbujas", "cucaracha", "ondas_agua"],
    "bosque": ["insecto_tierra", "cucaracha", "cinodonte_pequeno", "esporas", "hoja_cae"],
    "ladera": ["diictodon_asoma", "insecto_tierra", "manada_lejana", "cucaracha", "polvo_aire"],
    "seco": ["diictodon_asoma", "polvo_aire", "manada_lejana", "insecto_tierra", "remolino"],
    "extincion": ["ceniza", "ramas_quiebran", "rayo_lejano", "humo", "esporas"],
}
CLIMA_EV = {"polen": "esporas", "polvo": "polvo_aire", "ceniza": "ceniza", "lluvia": "lluvia", "nieve": "ceniza", "calor": "espejismo"}

# ------------------------------------------------------------------ escenas (modo, bioma, extras)
# modo 'mixto' alterna planos de paisaje con planos de libreta/infografía según el ritmo de la voz
ESC = {
    "01": dict(modo="intro", bioma="ribera"),
    "02": dict(modo="intro", bioma="ribera"),
    "03": dict(modo="intro", bioma="ribera", color_al_final=True),
    "04": dict(modo="paisaje", bioma="bosque"),
    "04b": dict(modo="info", info="calendario", bioma="bosque"),
    "05": dict(modo="mixto", bioma="seco", libreta="cajon", cientifico="Abdala"),
    "05b": dict(modo="info", info="datacion", bioma="seco"),
    "05c": dict(modo="libreta", libreta="boceto", cientifico="Abdala", bioma="seco"),
    "06": dict(modo="mixto", bioma="bosque", info="escala"),
    "06b": dict(modo="mixto", bioma="bosque", libreta="analogia", accion_fija="girar"),
    "07": dict(modo="mixto", bioma="ladera", libreta="dientes", owen=True),
    "08": dict(modo="paisaje", bioma="ribera"),
    "08b": dict(modo="libreta", libreta="sinapsido", bioma="ladera"),
    "09": dict(modo="mixto", bioma="seco", libreta="pelaje"),
    "09b": dict(modo="mixto", bioma="seco", libreta="coprolito", accion_fija="amasar"),
    "10": dict(modo="mixto", bioma="bosque", libreta="paladar"),
    "10b": dict(modo="paisaje", bioma="bosque", accion_fija="rastrear"),
    "11": dict(modo="paisaje", bioma="bosque", accion_fija="comer"),
    "11b": dict(modo="paisaje", bioma="ribera", manada=True),
    "12": dict(modo="paisaje", bioma="ladera", madriguera=True),
    "12b": dict(modo="paisaje", bioma="seco", accion_fija="cavar_echarse"),
    "13": dict(modo="paisaje", bioma="ladera", pelea=True, mascota=True),
    "13b": dict(modo="paisaje", bioma="ribera", accion_fija="jugar"),
    "14": dict(modo="paisaje", bioma="seco", timelapse=True),
    "14b": dict(modo="info", info="pangea", bioma="ribera"),
    "15": dict(modo="paisaje", bioma="extincion", predador=True),
    "16": dict(modo="paisaje", bioma="ladera", persecucion=True),
    "17": dict(modo="libreta", libreta="mandibula", cientifico="Gaetano", bioma="ladera"),
    "19": dict(modo="libreta", libreta="owen", owen=True, bioma="seco"),
    "20": dict(modo="libreta", libreta="owen_huxley", owen=True, bioma="ladera"),
    "20b": dict(modo="paisaje", bioma="ribera", cocina=True, mascota=True),
    "21": dict(modo="libreta", libreta="boca", bioma="bosque"),
    "24": dict(modo="gag", bioma="pantano"),
    "25": dict(modo="paisaje", bioma="bosque", siluetas=True),
    "25b": dict(modo="paisaje", bioma="bosque", cinodontes=True),
    "26": dict(modo="paisaje", bioma="seco", sequia=True),
    "27": dict(modo="paisaje", bioma="seco", lystro=True),
    "28": dict(modo="paisaje", bioma="seco", corte_paralelo=True),
    "28b": dict(modo="info", info="barras", bioma="extincion"),
    "29": dict(modo="info", info="argentina_lava", bioma="extincion"),
    "29b": dict(modo="paisaje", bioma="extincion", hongos=True),
    "30": dict(modo="paisaje", bioma="extincion", ceniza=True),
    "30b": dict(modo="info", info="trilobite", bioma="extincion"),
    "31": dict(modo="paisaje", bioma="extincion", cavando_ceniza=True),
    "31b": dict(modo="paisaje", bioma="seco", lystro=True, brotes=True),
    "32": dict(modo="paisaje", bioma="seco", lystro=True, thrinaxodon=True),
    "33": dict(modo="info", info="arbol", bioma="bosque"),
    "33b": dict(modo="info", info="hueso_oido", bioma="bosque"),
    "34a": dict(modo="info", info="mandibula_oido", bioma="bosque", climax=True),
    "34": dict(modo="info", info="mosaico", bioma="bosque", climax=True),
    "35": dict(modo="paisaje", bioma="bosque", atardecer=True),
    "36": dict(modo="hotel", bioma="ribera"),
}


def _rng(*clave):
    h = hashlib.sha256("|".join(map(str, clave)).encode()).digest()
    return np.random.default_rng(int.from_bytes(h[:8], "little"))


def _cortes(esc, lineas, dur, rng):
    """Instantes de corte dentro de la escena (relativos): ajustados a inicios/fines de línea cuando caen cerca; cada tramo en [MIN, MAX]."""
    puntos = sorted({0.0, *(round(l["t"], 2) for l in lineas), *(round(l["t"] + l["dur"], 2) for l in lineas)})
    cortes, t = [0.0], 0.0
    while dur - t > MAX_PLANO:
        objetivo = t + rng.uniform(2.0, 3.4)
        cerca = [p for p in puntos if t + MIN_PLANO <= p <= t + MAX_PLANO and abs(p - objetivo) < 0.7]
        t = float(min(cerca, key=lambda p: abs(p - objetivo))) if cerca else float(objetivo)
        cortes.append(t)
    resto = dur - cortes[-1]
    if resto < MIN_PLANO and len(cortes) > 1:                                  # no dejar un plano final muy corto: se reparte
        cortes[-1] = max(cortes[-2] + MIN_PLANO, dur - MIN_PLANO * 1.2)
    return cortes + [dur]


def _eventos(rng, dur, pool, clima):
    """Un evento nuevo cada 1,0–1,9 s, el primero antes de 1,2 s: los vacíos nunca superan 2 s."""
    ev, t = [], rng.uniform(0.15, 0.9)
    pool = list(pool)
    clima_ev = CLIMA_EV.get(clima)
    ultimo = None
    while t < dur - 0.2:
        opciones = [e for e in pool if e != ultimo]
        n = clima_ev if (clima_ev and rng.random() < 0.25) else str(rng.choice(opciones))
        ev.append((round(float(t), 2), n))
        ultimo = n
        t += rng.uniform(1.0, 1.7)
    while ev and dur - ev[-1][0] > 1.8:                                         # el hueco final tampoco pasa de 2 s
        ev.append((round(ev[-1][0] + 1.2, 2), str(rng.choice([e for e in pool if e != ev[-1][1]]))))
    return ev


INSECTOS = ("insecto_tierra", "cucaracha", "insecto_vuelo", "libelula")
FLORA_VIVA = ("viento_hojas", "hoja_cae", "esporas")


def _forzar_insertos(planos):
    """El «inserto_insecto» existe para mostrar bichos del suelo y el «inserto_flora» para mostrar plantas que se mueven. El sorteo de eventos (`_eventos`) no mira el tipo
    de plano y dejaba 30 de 41 insertos de insecto sin ningún bicho y 25 de 30 de flora sin viento (≈ 140 s de plano vacío). Aquí se sustituyen, sin tocar los instantes:
    el primer evento (≤ 1,2 s) pasa a ser un bicho que sale del suelo y, de los siguientes, uno de cada dos."""
    for p in planos:
        ev = p.get("evento")
        if not ev:
            continue
        rng = _rng("insertos", p["esc"], p["k"])
        if p["tipo"] == "inserto_insecto" and not any(n in INSECTOS for _, n in ev):
            suelo = ["insecto_tierra", "cucaracha"]
            aire = ["libelula"] if p["bioma"] in ("ribera", "pantano") else ["insecto_vuelo"]
            for j in range(0, len(ev), 2):
                ev[j] = (ev[j][0], str(rng.choice(suelo if j == 0 else suelo + aire)))
        elif p["tipo"] == "inserto_flora" and not any(n in FLORA_VIVA for _, n in ev):
            ev[0] = (ev[0][0], "viento_hojas")
            if len(ev) > 2:
                ev[2] = (ev[2][0], str(rng.choice(["hoja_cae", "esporas"])))
    return planos


# Escenas donde la página de la libreta/infografía es protagonista: ahí 1 de cada 3 planos es la página completa (≤ 12 % del metraje en total);
# en todas las demás escenas «libreta/info/mixto» el contenido va en una TARJETA flotante sobre el paisaje vivo (modo paisaje + campo `tarjeta`).
PAGINAS = {"04b", "14b", "28b", "33b", "34a", "34", "05b", "30b", "29", "33", "17", "21"}


def _modo_plano(cfg, k, esc):
    m = cfg["modo"]
    if m in ("mixto", "libreta", "info"):
        if esc in PAGINAS and k % 3 == 1:
            return "libreta" if (cfg.get("libreta") and m != "info") else "info"
        return "paisaje"
    return m


def planificar():
    escenas = cargar()
    planos, prev_acc = [], None
    for e in escenas:
        cfg = ESC.get(e["esc"], dict(modo="paisaje", bioma="ribera"))
        rng = _rng("tomas", e["esc"])
        cortes = [0.0, e["dur"]] if cfg["modo"] == "intro" else _cortes(e["esc"], e["lineas"], e["dur"], rng)   # la intro es UN plano con sus propios cortes
        bioma = cfg.get("bioma", "ribera")
        pool = EVENTOS["base"] + EVENTOS.get(bioma, [])
        tipo_prev, k = None, 0
        for a, b in zip(cortes[:-1], cortes[1:]):
            modo = _modo_plano(cfg, k, e["esc"])
            libre = [t for t in TIPOS if t != tipo_prev]
            tipo = str(rng.choice(libre))
            acc = cfg.get("accion_fija") or str(rng.choice([x for x in ACCIONES if x != prev_acc and not (x == "caminar" and prev_acc == "caminar")]))
            sh = dict(esc=e["esc"], k=k, t0=round(e["t0"] + a, 3), t_rel=round(a, 3), dur=round(b - a, 3), modo=modo, tipo=tipo, bioma=bioma,
                      accion=acc, clima=e["clima"], paleta=e["paleta"], luz=e["luz"])
            if modo in ("paisaje", "gag", "intro", "hotel"):
                sh["evento"] = _eventos(rng, b - a, pool, e["clima"])
            if modo == "paisaje" and cfg["modo"] in ("mixto", "libreta", "info"):
                sh["tarjeta"] = cfg.get("libreta") or cfg.get("info")
            if modo == "libreta":
                sh["libreta"] = cfg.get("libreta")
            if modo == "info":
                sh["info"] = cfg.get("info")
            planos.append(sh)
            tipo_prev, prev_acc, k = tipo, acc, k + 1
    return _forzar_insertos(planos)


if __name__ == "__main__":
    P = planificar()
    (AQUI / "planos.json").write_text(json.dumps(P, ensure_ascii=False, indent=1))
    d = np.array([p["dur"] for p in P])
    print(f"{len(P)} planos · duración media {d.mean():.2f} s · máx {d.max():.2f} s · mín {d.min():.2f} s")
    modos = {}
    for p in P:
        modos[p["modo"]] = modos.get(p["modo"], 0) + 1
    print("por modo:", modos)
