#!/usr/bin/env python3
"""MATRIZ de cumplimiento: CADA punto de los documentos 00–14 → módulo → estado → prueba.

Los puntos se sacan solos del texto (cada línea con contenido; las líneas largas, por oración), así no se puede perder ni resumir ninguno. El estado lo ponen las
reglas de `docs/matriz_estado.json` por documento, rango de líneas y, si hace falta, un texto que el punto contiene; lo que ninguna regla cubre queda «pendiente». «hecho» exige una prueba que exista.

    python tools/matriz.py            # reescribe docs/MATRIZ.md
    python tools/matriz.py --check    # falla si MATRIZ.md no está al día o una regla miente"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
ESPEC = RAIZ / "docs" / "especificaciones"
REGLAS = RAIZ / "docs" / "matriz_estado.json"
SALIDA = RAIZ / "docs" / "MATRIZ.md"
ESTADOS = ("pendiente", "en curso", "hecho sin verificar", "hecho", "bloqueado", "descartado por decisión del usuario", "título o contexto")
LARGA = 400


def puntos(texto: str):
    """-> (línea, sección, texto). La sección es el último encabezado: «# …», o la línea entre dos separadores «====»."""
    lineas = texto.split("\n")
    seccion = ""
    for n, cruda in enumerate(lineas, 1):
        s = cruda.strip()
        if not s or re.fullmatch(r"[=\-_*~`|:]{3,}", s):
            continue
        entre = 1 < n < len(lineas) and lineas[n - 2].strip().startswith("===") and lineas[n].strip().startswith("===")
        if s.startswith("#") or entre:
            seccion = s.lstrip("# ")
        partes = re.split(r"(?<=[.?!])\s+(?=[A-ZÁÉÍÓÚÑ¿¡])", s) if len(s) > LARGA else [s]
        for p in partes:
            yield n, seccion, p


def reglas() -> list[dict]:
    return json.loads(REGLAS.read_text(encoding="utf-8")) if REGLAS.is_file() else []


def revisar_reglas(rs: list[dict]) -> list[str]:
    malo = []
    for i, r in enumerate(rs):
        if r.get("estado") not in ESTADOS:
            malo.append(f"regla {i}: estado desconocido {r.get('estado')!r}")
        if not (ESPEC / r.get("doc", "")).is_file():
            malo.append(f"regla {i}: no existe el documento {r.get('doc')!r}")
        if r.get("estado") == "hecho":
            archivo, _, nombre = (r.get("prueba") or "").partition("::")
            f = RAIZ / archivo
            if not archivo or not f.is_file() or not nombre or f"def {nombre}(" not in f.read_text(encoding="utf-8"):
                malo.append(f"regla {i}: «hecho» sin una prueba que exista ({r.get('prueba')!r})")
    return malo


def generar(rs: list[dict]) -> str:
    filas, total = [], {e: 0 for e in ESTADOS}
    for doc in sorted(ESPEC.glob("[01]*.md")):
        filas += [f"\n## {doc.name}\n", "| ID | Punto | Módulo | Estado | Prueba |", "|---|---|---|---|---|"]
        for k, (n, seccion, p) in enumerate(puntos(doc.read_text(encoding="utf-8")), 1):
            modulo, estado, prueba = "", "pendiente", ""
            for r in rs:                                             # la última regla que alcanza la línea manda
                if r["doc"] == doc.name and r.get("desde", 1) <= n <= r.get("hasta", 10**9) and r.get("contiene", "") in p:
                    modulo, estado, prueba = r.get("modulo", ""), r["estado"], r.get("prueba", "")
            total[estado] += 1
            celda = p.replace("|", "\\|")
            filas.append(f"| {doc.name[:2]}-{k:04d} (l. {n}) | {celda} | {modulo} | {estado} | {prueba} |")
    cabeza = ["# MATRIZ de cumplimiento (00–14)", "",
              "La genera `tools/matriz.py` a partir del texto de cada documento y de `matriz_estado.json`. No se edita a mano.", "",
              "| Estado | Puntos |", "|---|---|", *[f"| {e} | {n} |" for e, n in total.items()], f"| **total** | **{sum(total.values())}** |"]
    return "\n".join(cabeza + filas) + "\n"


def main(argv: list[str]) -> int:
    rs = reglas()
    malo = revisar_reglas(rs)
    if malo:
        print("\n".join(malo))
        return 1
    nuevo = generar(rs)
    if "--check" in argv:
        al_dia = SALIDA.is_file() and SALIDA.read_text(encoding="utf-8") == nuevo
        print("MATRIZ.md al día" if al_dia else "MATRIZ.md desactualizada: correr python tools/matriz.py")
        return 0 if al_dia else 1
    SALIDA.write_text(nuevo, encoding="utf-8")
    print(nuevo.split("\n## ")[0])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
