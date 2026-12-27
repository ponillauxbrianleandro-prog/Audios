#!/usr/bin/env python3
"""Edita el cuerpo del PR por BLOQUES, sin reescribirlo a mano cada vez (solo `gh api` REST: `gh pr` está bloqueado en estas sesiones).

  python traspaso/herramientas/pr_cuerpo.py --pr 5 --leer SALIDA.md                       # baja el cuerpo vivo a un archivo
  python traspaso/herramientas/pr_cuerpo.py --pr 5 --marcar ci --inicio "- **CI del commit" --fin "- Las cifras de cada puerta"
                                                                                           # una vez: encierra ese tramo entre <!-- bloque:ci --> y <!-- /bloque:ci -->
  python traspaso/herramientas/pr_cuerpo.py --pr 5 --bloque ci --desde NUEVO.md            # reemplaza lo de adentro del bloque (muestra el diff, NO escribe)
  python traspaso/herramientas/pr_cuerpo.py --pr 5 --bloque ci --desde NUEVO.md --aplicar  # lo escribe en GitHub (PATCH)

Lo de afuera del bloque (incluido el pie con el enlace de la sesión) no se toca ni un byte. Cada empuje cambia el commit final: el bloque «ci» es lo que hay que renovar
(enlaces de las corridas, cantidad de pruebas, APK). El cuerpo termina con `🤖 Generated with [Claude Code](https://claude.com/claude-code)` y el enlace de la sesión; la
pasarela de GitHub lo reescribe al pie estándar: no hace falta repetirlo."""
from __future__ import annotations

import argparse
import difflib
import json
import subprocess
import sys
from pathlib import Path

REPO = "ponillauxbrianleandro-prog/Audios"


def marcas(nombre: str) -> tuple[str, str]:
    return f"<!-- bloque:{nombre} -->", f"<!-- /bloque:{nombre} -->"


def reemplazar_bloque(texto: str, nombre: str, nuevo: str) -> str:
    ini, fin = marcas(nombre)
    if texto.count(ini) != 1 or texto.count(fin) != 1:
        raise ValueError(f"el cuerpo tiene {texto.count(ini)} marcas de inicio y {texto.count(fin)} de fin del bloque «{nombre}» (tiene que haber exactamente una de cada una; usá --marcar)")
    a, b = texto.index(ini), texto.index(fin)
    if b < a:
        raise ValueError(f"la marca de fin del bloque «{nombre}» está antes que la de inicio")
    return texto[:a + len(ini)] + "\n" + nuevo.strip("\n") + "\n" + texto[b:]


def marcar_bloque(texto: str, nombre: str, inicio: str, fin: str) -> str:
    """Encierra entre marcas el tramo que va desde `inicio` (incluido) hasta `fin` (excluido); ambos tienen que aparecer exactamente una vez."""
    ini_m, fin_m = marcas(nombre)
    if ini_m in texto or fin_m in texto:
        raise ValueError(f"el bloque «{nombre}» ya está marcado")
    for etiqueta, ancla in (("inicio", inicio), ("fin", fin)):
        if texto.count(ancla) != 1:
            raise ValueError(f"el ancla de {etiqueta} {ancla!r} aparece {texto.count(ancla)} veces (tiene que ser 1)")
    a, b = texto.index(inicio), texto.index(fin)
    if b <= a:
        raise ValueError("el ancla de fin está antes que la de inicio")
    return texto[:a] + ini_m + "\n" + texto[a:b].rstrip("\n") + "\n" + fin_m + "\n" + texto[b:]


def gh(*args: str) -> str:
    r = subprocess.run(["gh", "api", *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"gh api falló: {r.stderr.strip()[:300]}")
    return r.stdout


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pr", type=int, required=True)
    ap.add_argument("--repo", default=REPO)
    ap.add_argument("--leer", type=Path, help="guarda el cuerpo vivo en este archivo y termina")
    ap.add_argument("--marcar", metavar="NOMBRE", help="encierra entre marcas el tramo --inicio … --fin (se hace una sola vez)")
    ap.add_argument("--inicio"); ap.add_argument("--fin")
    ap.add_argument("--bloque", metavar="NOMBRE", help="bloque a reemplazar con el contenido de --desde")
    ap.add_argument("--desde", type=Path)
    ap.add_argument("--aplicar", action="store_true", help="escribe en GitHub (sin esto solo se muestra el diff)")
    a = ap.parse_args(argv)
    ruta = f"repos/{a.repo}/pulls/{a.pr}"
    vivo = json.loads(gh(ruta))["body"] or ""
    if a.leer:
        a.leer.write_text(vivo, encoding="utf-8"); print(f"cuerpo vivo ({len(vivo.encode())} B) → {a.leer}"); return 0
    try:
        if a.marcar:
            if not (a.inicio and a.fin):
                ap.error("--marcar necesita --inicio y --fin")
            nuevo = marcar_bloque(vivo, a.marcar, a.inicio, a.fin)
        elif a.bloque:
            if not a.desde:
                ap.error("--bloque necesita --desde ARCHIVO")
            nuevo = reemplazar_bloque(vivo, a.bloque, a.desde.read_text(encoding="utf-8"))
        else:
            ap.error("falta --leer, --marcar o --bloque")
    except ValueError as e:
        print(f"MAL {e}", file=sys.stderr); return 1
    dif = list(difflib.unified_diff(vivo.splitlines(), nuevo.splitlines(), "vivo", "nuevo", lineterm="", n=0))
    print("\n".join(l[:200] for l in dif[:60]) + (f"\n… ({len(dif) - 60} líneas más)" if len(dif) > 60 else ""))
    if not a.aplicar:
        print(f"(sin --aplicar: no se escribió nada; {len(dif)} líneas de diff)"); return 0
    tmp = Path(sys.argv[0]).resolve().parent / ".cuerpo_nuevo.tmp"
    try:
        tmp.write_text(nuevo, encoding="utf-8")
        gh("-X", "PATCH", ruta, "-F", f"body=@{tmp}")
    finally:
        tmp.unlink(missing_ok=True)
    print(f"escrito en GitHub ({len(nuevo.encode())} B)"); return 0


if __name__ == "__main__":
    raise SystemExit(main())
