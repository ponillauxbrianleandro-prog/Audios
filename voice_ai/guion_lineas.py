#!/usr/bin/env python3
"""Lector único del guion (guion_v6.md; variable GUION_MD para otro) para toda la cadena de voz, subtítulos y tiempos.

Cada línea `V:` devuelve un dict:
  id          "<escena>_<n>"   (p. ej. "34a_3")
  esc, n      escena y número de línea dentro de la escena
  marcas      lista de marcas de actuación: pausa, pausa_larga, lento, rapido, grave, aparte, suspiro, energia, ironia, ternura
  enfasis     palabras marcadas con *asteriscos* (en minúsculas, sin acentos de más)
  pantalla    texto limpio (subtítulos): sin marcas ni asteriscos, grafía original
  tts         texto para el sintetizador: igual que pantalla pero con la respelling de pronunciacion.json
"""
import json
import re
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
import os
GUION = Path(os.environ["GUION_MD"]) if os.environ.get("GUION_MD") else AQUI / "guion_muestra.md"
PRON = json.loads((AQUI / "pronunciacion.json").read_text(encoding="utf-8"))
PRON = {k: v for k, v in PRON.items() if not k.startswith("_")}
MARCAS = {"pausa": "pausa", "pausa larga": "pausa_larga", "lento": "lento", "rápido": "rapido", "rapido": "rapido",
          "grave": "grave", "aparte": "aparte", "suspiro": "suspiro",
          "energía": "energia", "energia": "energia", "ironía": "ironia", "ironia": "ironia", "ternura": "ternura"}


def respelling(texto):
    for k in sorted(PRON, key=len, reverse=True):
        texto = re.sub(rf"(?<!\w){re.escape(k)}(?!\w)", PRON[k], texto)
    return texto


def lineas(ruta=GUION):
    out, esc, n = [], None, 0
    for l in Path(ruta).read_text(encoding="utf-8").splitlines():
        m = re.match(r"## (\d+[a-z]?)\s*·", l)
        if m:
            esc, n = m.group(1), 0
            continue
        m = re.match(r"V: (.+)", l)
        if not m or esc is None:
            continue
        txt = m.group(1).strip()
        marcas = []
        while True:
            mm = re.match(r"\[([^\]]+)\]\s*", txt)
            if not mm:
                break
            for p in mm.group(1).split(","):
                p = p.strip().lower()
                if p not in MARCAS:
                    raise ValueError(f"marca desconocida [{p}] en escena {esc}")
                marcas.append(MARCAS[p])
            txt = txt[mm.end():]
        # marcas en medio de la línea (p. ej. «... [aparte] En paleontología...») se tratan como «aparte» de la línea entera
        for mm in re.finditer(r"\[([^\]]+)\]\s*", txt):
            for p in mm.group(1).split(","):
                p = p.strip().lower()
                if p not in MARCAS:
                    raise ValueError(f"marca desconocida [{p}] en escena {esc}")
                marcas.append(MARCAS[p])
        txt = re.sub(r"\s*\[[^\]]+\]\s*", " ", txt).strip()
        enf = [w.lower() for w in re.findall(r"\*([^*]+)\*", txt)]
        pantalla = txt.replace("*", "")
        out.append(dict(id=f"{esc}_{n}", esc=esc, n=n, marcas=list(dict.fromkeys(marcas)), enfasis=enf,
                        pantalla=pantalla, tts=respelling(pantalla)))
        n += 1
    return out


if __name__ == "__main__":
    L = lineas()
    pal = sum(len(x["pantalla"].split()) for x in L)
    print(f"{len(L)} líneas · {len({x['esc'] for x in L})} escenas · {pal} palabras", file=sys.stderr)
    if len(sys.argv) > 1 and sys.argv[1] == "--json":
        print(json.dumps(L, ensure_ascii=False, indent=1))
