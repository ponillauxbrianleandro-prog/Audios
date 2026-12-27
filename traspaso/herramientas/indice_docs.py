#!/usr/bin/env python3
"""Índice de los documentos largos del repo: cada sección con su rango de líneas y sus tokens estimados, para leerlos POR TRAMOS
(`Read` con `offset` = primera línea y `limit` = cantidad de líneas) en vez de enteros. Un chat nuevo ya arranca con ≈ 80 mil tokens; los diarios de
`kernel/docs/` suman ≈ 92 mil: por eso no se leen enteros.

    python traspaso/herramientas/indice_docs.py            # reescribe traspaso/INDICE_DOCS.md
    python traspaso/herramientas/indice_docs.py --check    # no escribe nada; sale con 1 si el índice quedó viejo (hay que correrlo tras tocar un documento)
    python traspaso/herramientas/indice_docs.py --raiz DIR # para probarlo sobre una copia (la usa test_indice_docs.py)

Solo biblioteca estándar. Es determinista: sin fechas ni rutas absolutas, para que `--check` compare texto contra texto."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

BYTES_POR_TOKEN = 2.15       # MEDIDO el 27/12 con un chat de prueba (ver traspaso/PROCEDIMIENTOS.md §6): 2,13–2,17 bytes de archivo por token al leer con `Read` (español con cifras y símbolos, tablas y código)
MIN_BYTES = 12000            # abajo de esto un documento se lee entero sin problema (≈ 5,6 mil tokens)
NIVEL_MAX = 4                # encabezados `#` … `####`

# Documentos que se indexan (patrones relativos a la raíz del repo) y los que NO (ENTRADA.md se lee entera a propósito; el índice no se indexa a sí mismo).
PATRONES = ["CLAUDE.md", "kernel/CLAUDE_DEV.md", "kernel/docs/*.md", "kernel/android/README.md", "kernel/packaging/README.md",
            "engine/docs/*.md", "traspaso/*.md", "traspaso/hijo/*.md", "traspaso/historial/*.md"]
EXCLUIDOS = {"traspaso/ENTRADA.md", "traspaso/INDICE_DOCS.md"}

# Qué es cada diario y para qué tarea conviene abrirlo (si falta, el índice lo dice: agregá una línea acá).
DESCRIPCION = {
    "kernel/docs/ESTADO_0.4.md": "Diario del EJECUTOR («Kernel 0.4 Réplica»): tabla de puertas G0–G7 (sección «Puertas») y, por auditoría, las cifras de cada vuelta. Cronológico: lo último vale más que lo primero; el «Informe parcial 0.4, ronda 1» resume la ronda 1.",
    "kernel/docs/RONDA2_PADRE.md": "Diario del PADRE (ronda 2): §1 qué se pidió, §2 módulos nuevos, §3.a–§3.k una sección por paquete de trabajo (con cifras buenas y malas), §4–§7 cierre.",
    "kernel/docs/PLAN_0.4_REPLICA.md": "Plan aprobado por el usuario el 26/12/2026: propósito, procedimiento, puertas. Se lee por sección solo si hay que decidir algo de alcance.",
    "kernel/docs/TRASPASO_PADRE.md": "Traspaso del padre: reglas del usuario, CI y empujes, pendientes con su porqué (§3), lo medido del sello en Android (§3.1).",
    "kernel/docs/MUTATIONS.md": "Mutantes de las pruebas: qué se rompió a propósito y qué prueba lo mató. Solo para agregar pruebas.",
    "kernel/docs/AUDITORIA_0.3.md": "Auditoría de la versión 0.3 (antecedente).",
    "kernel/docs/B0_REPORT.md": "Benchmark B0 (10 comprobaciones del núcleo de pintura).",
    "kernel/CLAUDE_DEV.md": "Guía de desarrollo de Kernel: datos del usuario y migraciones (§1), cómo empezar (§2), mapa del código (§3), servidor, MCP, pruebas.",
    "kernel/android/README.md": "El APK: Gradle + Chaquopy, firma, emulador de CI, qué trae y qué no.",
    "kernel/packaging/README.md": "Ejecutables (PyInstaller), rueda, Termux, humo por API, qué se arma en cada sistema.",
    "engine/docs/KNOWN_ISSUES.md": "Problemas conocidos del motor (Godot, Blender, audio) y próximas mejoras.",
    "engine/docs/INSTALL_LOG.md": "Bitácora de instalación del motor (versiones, SHA-256, tiempos).",
    "engine/docs/QA_REPORT.md": "Informe de `engine verify` (lo regenera el comando).",
    "engine/docs/SYSTEM_ARCHITECTURE.md": "Arquitectura del motor y persistencia entre chats.",
    "CLAUDE.md": "Reglas del proyecto (se carga solo en cada chat).",
}


def tokens(n_bytes: int) -> str:
    t = n_bytes / BYTES_POR_TOKEN
    if t >= 1000:
        return f"≈{t / 1000:.1f}k".replace(".", ",")
    return f"≈{int(round(t, -1))}"


def secciones(texto: str) -> list[tuple[int, int, str, int]]:
    """[(línea_inicial, nivel, título, línea_final)]; el tramo de una sección llega hasta el próximo encabezado del MISMO nivel o de uno más alto
    (incluye sus subsecciones: es lo que se lee con `offset`/`limit`). Ignora los `#` dentro de bloques de código."""
    lineas = texto.split("\n")
    heads: list[tuple[int, int, str]] = []
    cerca = False
    for i, ln in enumerate(lineas, 1):
        if ln.lstrip().startswith("```"):
            cerca = not cerca
            continue
        if cerca or not ln.startswith("#"):
            continue
        nivel = len(ln) - len(ln.lstrip("#"))
        if 1 <= nivel <= NIVEL_MAX and ln[nivel:nivel + 1] == " ":
            heads.append((i, nivel, ln[nivel + 1:].strip()))
    total = len(lineas) - (1 if lineas and lineas[-1] == "" else 0)
    out = []
    for k, (i, nivel, titulo) in enumerate(heads):
        fin = total
        for (j, nj, _t) in heads[k + 1:]:
            if nj <= nivel:
                fin = j - 1
                break
        out.append((i, nivel, titulo, fin))
    return out


def construir(raiz: Path, min_bytes: int) -> str:
    docs: list[Path] = []
    for pat in PATRONES:
        docs += [p for p in sorted(raiz.glob(pat)) if p.is_file()]
    vistos, lista = set(), []
    for p in docs:
        rel = p.relative_to(raiz).as_posix()
        if rel in EXCLUIDOS or rel in vistos or p.stat().st_size < min_bytes:
            continue
        vistos.add(rel)
        lista.append((rel, p))
    lista.sort(key=lambda x: -x[1].stat().st_size)
    o = ["<!-- generado por traspaso/herramientas/indice_docs.py: no se edita a mano (se regenera; `--check` falla si quedó viejo) -->",
         "# Índice de documentos largos",
         "",
         f"Un chat nuevo ya arranca con ≈ 80 mil tokens. **No leas estos documentos enteros**: abrí solo el tramo que necesitás con `Read` (`offset` = primera línea, `limit` = cantidad de líneas; se muestran abajo). "
         f"Tokens estimados a {BYTES_POR_TOKEN} bytes por token. Solo se listan los documentos de {min_bytes // 1000} KB o más; los demás se leen enteros. "
         "Para ir directo a uno: `grep -n '^## ' traspaso/INDICE_DOCS.md` da la línea de cada documento dentro de este índice.",
         ""]
    for rel, p in lista:
        texto = p.read_text(encoding="utf-8")
        nb = len(texto.encode("utf-8"))
        nl = texto.count("\n") + (0 if texto.endswith("\n") or not texto else 1)
        o.append(f"## `{rel}` — {nb:,} B, {nl} líneas, {tokens(nb)} tokens".replace(",", " ", 1) if nb >= 1000 else f"## `{rel}`")
        o.append("")
        o.append(DESCRIPCION.get(rel, "(sin descripción: agregala en `DESCRIPCION` de indice_docs.py)"))
        o.append("")
        o.append("| Líneas | Tokens | Sección |")
        o.append("|---|---|---|")
        bl = texto.split("\n")
        for (ini, nivel, titulo, fin) in secciones(texto):
            n = len("\n".join(bl[ini - 1:fin]).encode("utf-8")) + 1
            if nivel == 1 and ini == 1:
                continue                     # el título del documento abarca todo: ya está en la línea de arriba
            sangria = "↳" * (nivel - 2) + (" " if nivel > 2 else "")
            tit = titulo if len(titulo) <= 96 else titulo[:93] + "…"
            o.append(f"| {ini}–{fin} | {tokens(n)} | {sangria}{tit.replace('|', '¦')} |")
        o.append("")
    return "\n".join(o).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="no escribe: falla (código 1) si INDICE_DOCS.md no coincide con lo que se generaría hoy")
    ap.add_argument("--raiz", type=Path, default=Path(__file__).resolve().parents[2], help="raíz del repo (por defecto, la de este archivo)")
    ap.add_argument("--min-bytes", type=int, default=MIN_BYTES)
    a = ap.parse_args(argv)
    destino = a.raiz / "traspaso" / "INDICE_DOCS.md"
    nuevo = construir(a.raiz, a.min_bytes)
    if a.check:
        viejo = destino.read_text(encoding="utf-8") if destino.exists() else ""
        if viejo == nuevo:
            print(f"OK  {destino.relative_to(a.raiz).as_posix()} está al día ({nuevo.count(chr(10))} líneas)")
            return 0
        print(f"MAL {destino.relative_to(a.raiz).as_posix()} está viejo o falta: corré `python traspaso/herramientas/indice_docs.py` y volvé a subirlo", file=sys.stderr)
        return 1
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(nuevo, encoding="utf-8")
    print(f"escrito {destino.relative_to(a.raiz).as_posix()}: {len(nuevo.encode('utf-8'))} B ({nuevo.count(chr(10))} líneas)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
