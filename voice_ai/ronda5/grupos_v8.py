"""Agrupa las líneas del guion en bloques de 28–58 palabras de una misma escena (ronda 5).

Por qué: en el bake-off, Qwen3-TTS da entonación más viva con textos de 15–20 s que con líneas sueltas de 4–6 s (índice de vitalidad 83–89 contra 60–75; el del autor, 85).
Un bloque se genera de una vez y después se corta en líneas (`cortar_y_elegir.py`), que es el formato que lee el resto de la cadena (un .wav por línea + durs).
"""
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
import guion_lineas as GL  # noqa: E402

MIN_PAL, MAX_PAL = 28, 58
SEPARAN = {"pausa_larga", "aparte"}          # una línea con estas marcas no se une con otras (cambian el nivel o la respiración)

# tomas: referencia, temperatura de muestreo y semilla; varias referencias dan variedad real al elegir la mejor
TOMAS = {
    1: dict(ref="c3", temp=0.90, semilla=11),     # en el experimento de ritmo, 0,95 dio la mejor vitalidad (83,7) y parecido (0,795); 0,60–0,75 salían más planas
    2: dict(ref="c4", temp=0.85, semilla=22),
    3: dict(ref="c1", temp=0.95, semilla=33),
    4: dict(ref="c3", temp=0.95, semilla=44),    # tomas extra: solo para bloques que no pasaron los filtros con las tres primeras
    5: dict(ref="c4", temp=0.95, semilla=55),
    6: dict(ref="c1", temp=0.85, semilla=66),
}


def grupos(lineas=None):
    L = lineas or GL.lineas()
    out, cur = [], None
    for l in L:
        nw = len(l["tts"].split())
        solo = bool(SEPARAN & set(l["marcas"]))
        if cur and not solo and not cur["solo"] and cur["esc"] == l["esc"] and cur["pal"] < MIN_PAL and cur["pal"] + nw <= MAX_PAL:
            cur["ids"].append(l["id"])
            cur["texto"] += " " + l["tts"]
            cur["pal"] += nw
            continue
        cur = dict(esc=l["esc"], ids=[l["id"]], texto=l["tts"], pal=nw, solo=solo)
        out.append(cur)
    for g in out:
        g["id"] = "g_" + g["ids"][0]
    return out


if __name__ == "__main__":
    G = grupos()
    pal = [g["pal"] for g in G]
    print(len(G), "bloques;", "palabras por bloque: min", min(pal), "mediana", sorted(pal)[len(pal) // 2], "max", max(pal), "| total", sum(pal))
    for g in G[:8]:
        print(g["id"], g["ids"], g["pal"])
