#!/usr/bin/env python3
"""Mutantes de las herramientas de `traspaso/herramientas/`: rompe cada herramienta a propósito (UN cambio de texto por vez) y comprueba que
`test_herramientas.py` FALLA. Un mutante que sobrevive es una prueba que no prueba: ahí falta una prueba (o sobra código).

    python traspaso/herramientas/mutantes.py                      # todos (≈ 1 min); sale con 0 solo si todos mueren
    python traspaso/herramientas/mutantes.py --solo indice_docs   # solo los de una herramienta (subcadena del nombre)
    python traspaso/herramientas/mutantes.py --listar             # muestra la lista sin correr nada

Cómo funciona: arma en un directorio temporal una copia de la raíz del repo (enlaces a `kernel/`, `engine/`, `CLAUDE.md` y a `traspaso/*` menos
`herramientas/`, que se COPIA para poder romperla), aplica el cambio de texto —que tiene que aparecer exactamente una vez— y corre pytest ahí. Antes
corre la copia SIN romper (control: tiene que pasar entera; si no, nada de lo que siga vale). No modifica nada del repo. Solo biblioteca estándar + pytest.

Cada entrada de MUTANTES es (herramienta, qué se rompe, texto exacto que existe una vez, texto de reemplazo). Si cambiás una herramienta y el texto
ya no aparece, el corredor lo avisa («no aparece» / «aparece N veces») en vez de dar por muerto un mutante que nunca se aplicó."""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]

MUTANTES: list[tuple[str, str, str, str]] = [
    # ---- verificar_rama.sh
    ("verificar_rama.sh", "HEAD suelto se compara con HEAD (el fallo del 27/12: comparaba con main)", '[ "$rama" = HEAD ] && contra=$RAMA_TRABAJO', ':'),
    ("verificar_rama.sh", "el fetch usa el nombre local y no `compara`", 'git fetch origin "$contra"', 'git fetch origin "$rama"'),
    ("verificar_rama.sh", "se ignora --rama", '--rama) contra=$2; shift;;', '--rama) shift;;'),
    ("verificar_rama.sh", "la rama de trabajo por defecto es main", 'RAMA_TRABAJO=${RAMA_TRABAJO:-claude/sweet-knuth-32qz5u}', 'RAMA_TRABAJO=${RAMA_TRABAJO:-main}'),
    ("verificar_rama.sh", "«no sé» (origin sin la rama) se da por bueno", '{ [ "$adelante" = 0 ] && [ "$atras" = 0 ]; } || ok=1', '{ [ "$adelante" = 0 ] && [ "$atras" = 0 ]; } || ok=${ok}'),
    ("verificar_rama.sh", "se ignora --esperado (no marca coincide=NO)", '*) linea="$linea coincide=NO"; ok=1;;', '*) linea="$linea coincide=NO";;'),
    ("verificar_rama.sh", "siempre dice limpio=SI", '[ "$sucios" -gt 0 ] && limpio=NO', ':'),
    ("verificar_rama.sh", "adelante y atrás invertidos", 'HEAD...FETCH_HEAD', 'FETCH_HEAD...HEAD'),
    ("verificar_rama.sh", "la salida no depende de que esté limpio", 'ok=0; [ "$limpio" = SI ] || ok=1', 'ok=0'),
    ("verificar_rama.sh", "no cuenta los archivos nuevos sin seguimiento", 'git status --porcelain | wc -l', 'git status --porcelain -uno | wc -l'),
    # ---- higiene.sh
    ("higiene.sh", "el límite de tamaño sube a 2 GB", '20971520', '2147483648'),
    ("higiene.sh", "no mira nombres con «:»", "grep ':' | head", "grep 'NUNCA_ESTO' | head"),
    ("higiene.sh", "no mira .ps1 con caracteres no ASCII", r"grep -nP '[^\x00-\x7F]'", "grep -nP 'NUNCA_ESTO'"),
    ("higiene.sh", "ya no reconoce las claves de AWS (AKIA…)", "AKIA[0-9A-Z]{16}|", ""),
    ("higiene.sh", "un archivo grande no marca problema", '[ -s "$T/grandes" ] && mal=1', ':'),
    ("higiene.sh", "unas claves encontradas no marcan problema", '[ -s "$T/claves" ] && mal=1', ':'),
    ("higiene.sh", "el resultado siempre es 0", 'exit $mal', 'exit 0'),
    # ---- indice_docs.py
    ("indice_docs.py", "indexa documentos de cualquier tamaño", 'MIN_BYTES = 12000', 'MIN_BYTES = 0'),
    ("indice_docs.py", "toma los `#` de los bloques de código como encabezados", 'if cerca or not ln.startswith("#"):', 'if not ln.startswith("#"):'),
    ("indice_docs.py", "el tramo de una sección termina en el próximo encabezado de cualquier nivel", 'if nj <= nivel:', 'if True:'),
    ("indice_docs.py", "tokens con otra razón de bytes por token", 'BYTES_POR_TOKEN = 2.15', 'BYTES_POR_TOKEN = 3.6'),
    ("indice_docs.py", "--check siempre da OK", 'if viejo == nuevo:', 'if True:'),
    ("indice_docs.py", "solo los encabezados de nivel 1", 'NIVEL_MAX = 4', 'NIVEL_MAX = 1'),
    ("indice_docs.py", "el índice se indexa a sí mismo", 'EXCLUIDOS = {"traspaso/ENTRADA.md", "traspaso/INDICE_DOCS.md"}', 'EXCLUIDOS = {"traspaso/ENTRADA.md"}'),
    ("indice_docs.py", "el tamaño de cada sección se calcula mal (siempre 0 bytes)", 'n = len("\\n".join(bl[ini - 1:fin]).encode("utf-8")) + 1', 'n = 0'),
    # ---- pr_cuerpo.py
    ("pr_cuerpo.py", "reemplazar_bloque acepta marcas duplicadas", 'if texto.count(ini) != 1 or texto.count(fin) != 1:', 'if texto.count(ini) < 1 or texto.count(fin) < 1:'),
    ("pr_cuerpo.py", "reemplazar_bloque acepta la marca de fin antes que la de inicio", 'if b < a:', 'if b < -1:'),
    ("pr_cuerpo.py", "reemplazar_bloque se come la marca de fin", 'nuevo.strip("\\n") + "\\n" + texto[b:]', 'nuevo.strip("\\n") + "\\n" + texto[b + len(fin):]'),
    ("pr_cuerpo.py", "marcar_bloque acepta un bloque ya marcado", 'if ini_m in texto or fin_m in texto:', 'if False:'),
    ("pr_cuerpo.py", "marcar_bloque acepta un ancla repetida", 'if texto.count(ancla) != 1:', 'if texto.count(ancla) < 1:'),
    ("pr_cuerpo.py", "marcar_bloque acepta el fin antes que el inicio", 'if b <= a:', 'if b < -1:'),
]


def armar(destino: Path) -> Path:
    """Copia de la raíz del repo donde `traspaso/herramientas/` se puede romper sin tocar el original; devuelve esa carpeta."""
    (destino / "traspaso").mkdir(parents=True)
    for nombre in ("kernel", "engine", "CLAUDE.md"):
        if (RAIZ / nombre).exists():
            os.symlink(RAIZ / nombre, destino / nombre)
    for nombre in os.listdir(RAIZ / "traspaso"):
        if nombre != "herramientas":
            os.symlink(RAIZ / "traspaso" / nombre, destino / "traspaso" / nombre)
    herr = destino / "traspaso" / "herramientas"
    shutil.copytree(AQUI, herr, ignore=shutil.ignore_patterns("__pycache__", "auditorias", ".pytest_cache", ".cuerpo_nuevo.tmp"))
    return herr


def pytest_en(herr: Path, parar_al_primero: bool) -> tuple[int, str]:
    cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-rf", "test_herramientas.py"] + (["-x"] if parar_al_primero else [])
    try:
        cp = subprocess.run(cmd, cwd=herr, capture_output=True, text=True, timeout=600, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "LC_ALL": "C.UTF-8"})
    except subprocess.TimeoutExpired:
        return 124, "tiempo agotado"
    return cp.returncode, cp.stdout + cp.stderr


def probar(i: int, m: tuple[str, str, str, str]) -> tuple[int, str, str]:
    """(índice, veredicto, detalle) de un mutante; el veredicto es MUERTO, SOBREVIVE o NO-APLICA."""
    herramienta, que, viejo, nuevo = m
    with tempfile.TemporaryDirectory(prefix="mutante-") as t:
        herr = armar(Path(t) / "r")
        f = herr / herramienta
        texto = f.read_text(encoding="utf-8")
        n = texto.count(viejo)
        if n != 1:
            return i, "NO-APLICA", f"el texto {'no aparece' if n == 0 else f'aparece {n} veces'} en {herramienta}"
        f.write_text(texto.replace(viejo, nuevo), encoding="utf-8", newline="\n")
        rc, salida = pytest_en(herr, parar_al_primero=True)
        if rc == 0:
            return i, "SOBREVIVE", "ninguna prueba falló"
        primera = re.search(r"^FAILED (\S+)", salida, re.M)
        return i, "MUERTO", primera.group(1).split("::")[-1] if primera else ("tiempo agotado" if rc == 124 else f"código {rc}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--solo", help="solo las herramientas cuyo nombre contenga este texto")
    ap.add_argument("--listar", action="store_true")
    ap.add_argument("--trabajos", type=int, default=min(4, os.cpu_count() or 1))
    a = ap.parse_args(argv)
    elegidos = [(i, m) for i, m in enumerate(MUTANTES) if not a.solo or a.solo in m[0]]
    if a.listar:
        for i, (h, que, _v, _n) in elegidos:
            print(f"{i + 1:2d}  {h:18s} {que}")
        return 0
    with tempfile.TemporaryDirectory(prefix="mutante-control-") as t:
        herr = armar(Path(t) / "r")
        rc, salida = pytest_en(herr, parar_al_primero=False)
    ultima = [l for l in salida.strip().splitlines() if l.strip()][-1:] or ["(sin salida)"]
    print(f"control (copia SIN romper): {'pasa' if rc == 0 else 'FALLA'}  — {ultima[0]}")
    if rc != 0:
        print(salida[-1500:])
        return 2
    with ThreadPoolExecutor(max_workers=max(1, a.trabajos)) as ex:
        res = sorted(ex.map(lambda im: probar(*im), elegidos))
    mal = 0
    for i, veredicto, detalle in res:
        h, que, _v, _n = MUTANTES[i]
        mal += veredicto != "MUERTO"
        print(f"{veredicto:9s} {h:18s} {que}  → {detalle}")
    muertos = sum(1 for _i, v, _d in res if v == "MUERTO")
    print(f"== {muertos} de {len(res)} mutantes muertos" + ("" if not mal else f"; {mal} sin matar: falta una prueba (o sobra código)"))
    return 1 if mal else 0


if __name__ == "__main__":
    raise SystemExit(main())
