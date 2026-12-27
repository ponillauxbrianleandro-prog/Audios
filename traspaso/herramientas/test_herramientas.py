"""Pruebas de las herramientas de `traspaso/herramientas/`, cada una con su control negativo (una comprobación que no puede fallar no prueba nada).

    /opt/kernel-engine/venv/bin/python -m pytest -q -p no:cacheprovider traspaso/herramientas

Usan repositorios de git temporales (con un «origin» local), sin red. No están en `kernel/`: el CI no las corre; se corren a mano al tocar una herramienta."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

AQUI = Path(__file__).resolve().parent
INDICE = AQUI / "indice_docs.py"
RAMA = AQUI / "verificar_rama.sh"
HIGIENE = AQUI / "higiene.sh"
NOMBRE_RAMA = "claude/prueba"


def git(cwd: Path, *a: str) -> str:
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def correr(cmd: list[str], cwd: Path, **env: str) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env={**os.environ, "LC_ALL": "C.UTF-8", **env})


@pytest.fixture
def repos(tmp_path):
    """origin.git (desnudo) + copia `a` con `main` y la rama de trabajo ya empujadas."""
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    a = tmp_path / "a"
    git(tmp_path, "clone", "-q", str(origin), str(a))
    git(a, "checkout", "-q", "-b", "main")
    (a / "LEEME.md").write_text("base\n")
    git(a, "add", "."); git(a, "commit", "-q", "-m", "base"); git(a, "push", "-q", "origin", "main")
    git(a, "checkout", "-q", "-b", NOMBRE_RAMA)
    (a / "uno.txt").write_text("uno\n")
    git(a, "add", "."); git(a, "commit", "-q", "-m", "uno"); git(a, "push", "-q", "origin", NOMBRE_RAMA)
    return tmp_path, origin, a


def linea(cp: subprocess.CompletedProcess) -> dict[str, str]:
    assert cp.stdout.startswith("RAMA "), cp.stdout + cp.stderr
    return dict(kv.split("=", 1) for kv in cp.stdout.split()[1:])


# ---------- verificar_rama.sh ----------
def test_rama_igual_a_origin_y_limpia_da_ok(repos):
    _, _, a = repos
    cp = correr(["bash", str(RAMA)], a)
    v = linea(cp)
    assert cp.returncode == 0 and v["limpio"] == "SI" and v["adelante"] == "0" and v["atras"] == "0"
    assert v["sha"] == git(a, "rev-parse", "HEAD") and v["tree"] == git(a, "rev-parse", "HEAD^{tree}") and v["remoto"] == v["sha"]


def test_control_negativo_un_archivo_sin_commitear_se_ve(repos):
    _, _, a = repos
    (a / "suelto.txt").write_text("x")
    cp = correr(["bash", str(RAMA)], a)
    assert cp.returncode == 1 and linea(cp)["limpio"] == "NO" and linea(cp)["sucios"] == "1"


def test_control_negativo_una_copia_un_commit_atras_se_ve(repos):
    tmp, origin, a = repos
    b = tmp / "b"
    git(tmp, "clone", "-q", "-b", NOMBRE_RAMA, str(origin), str(b))
    (a / "dos.txt").write_text("dos\n"); git(a, "add", "."); git(a, "commit", "-q", "-m", "dos"); git(a, "push", "-q", "origin", NOMBRE_RAMA)
    cp = correr(["bash", str(RAMA)], b)
    v = linea(cp)
    assert cp.returncode == 1 and v["atras"] == "1" and v["adelante"] == "0" and v["sha"] != v["remoto"]


def test_control_negativo_un_commit_sin_empujar_se_ve(repos):
    _, _, a = repos
    (a / "dos.txt").write_text("dos\n"); git(a, "add", "."); git(a, "commit", "-q", "-m", "dos")
    cp = correr(["bash", str(RAMA)], a)
    assert cp.returncode == 1 and linea(cp)["adelante"] == "1"


def test_esperado_coincide_o_no(repos):
    _, _, a = repos
    sha = git(a, "rev-parse", "HEAD")
    assert correr(["bash", str(RAMA), "--esperado", sha[:7]], a).returncode == 0
    cp = correr(["bash", str(RAMA), "--esperado", "0000000"], a)
    assert cp.returncode == 1 and linea(cp)["coincide"] == "NO"


def _suelto(tmp: Path, origin: Path, nombre: str) -> Path:
    """Copia nueva en HEAD SUELTO sobre la punta de la rama de trabajo, como quedan los clones de la nube (main es la predeterminada del origen)."""
    c = tmp / nombre
    git(tmp, "clone", "-q", str(origin), str(c))
    git(c, "fetch", "-q", "origin", NOMBRE_RAMA)
    git(c, "checkout", "-q", "--detach", "FETCH_HEAD")
    assert git(c, "rev-parse", "--abbrev-ref", "HEAD") == "HEAD"
    return c


def test_head_suelto_se_compara_con_la_rama_de_trabajo_y_no_con_main(repos):
    """El fallo real del 27/12: en un chat nuevo (HEAD suelto) el script comparaba con `main` y daba adelante=74 atras=20."""
    tmp, origin, _ = repos
    c = _suelto(tmp, origin, "c")
    cp = correr(["bash", str(RAMA)], c, RAMA_TRABAJO=NOMBRE_RAMA)
    v = linea(cp)
    assert cp.returncode == 0 and v["nombre"] == "HEAD" and v["compara"] == NOMBRE_RAMA and v["adelante"] == "0" and v["atras"] == "0"
    # control negativo: pedirle que compare con main (lo que hacía la versión vieja) da adelante=1 para este mismo commit
    cp2 = correr(["bash", str(RAMA), "--rama", "main"], c)
    assert cp2.returncode == 1 and linea(cp2)["compara"] == "main" and linea(cp2)["adelante"] == "1"


def test_head_suelto_usa_por_defecto_la_rama_de_trabajo_del_repo(repos):
    tmp, origin, a = repos
    git(a, "push", "-q", "origin", f"{NOMBRE_RAMA}:claude/sweet-knuth-32qz5u")
    c = _suelto(tmp, origin, "c")
    cp = correr(["bash", str(RAMA)], c)          # sin RAMA_TRABAJO ni --rama
    v = linea(cp)
    assert cp.returncode == 0 and v["compara"] == "claude/sweet-knuth-32qz5u" and v["adelante"] == "0" and v["atras"] == "0"


def test_control_negativo_head_suelto_un_commit_atras_se_ve(repos):
    tmp, origin, a = repos
    c = _suelto(tmp, origin, "c")
    (a / "dos.txt").write_text("dos\n"); git(a, "add", "."); git(a, "commit", "-q", "-m", "dos"); git(a, "push", "-q", "origin", NOMBRE_RAMA)
    cp = correr(["bash", str(RAMA)], c, RAMA_TRABAJO=NOMBRE_RAMA)
    v = linea(cp)
    assert cp.returncode == 1 and v["atras"] == "1" and v["adelante"] == "0"


def test_control_negativo_head_suelto_sin_la_rama_en_origin_no_se_da_por_bueno(repos):
    tmp, origin, _ = repos
    c = _suelto(tmp, origin, "c")
    cp = correr(["bash", str(RAMA)], c, RAMA_TRABAJO="claude/no-existe")
    v = linea(cp)
    assert cp.returncode == 1 and v["compara"] == "claude/no-existe" and v["adelante"] == "-" and v["atras"] == "-" and v["remoto"] == "-"


# ---------- higiene.sh ----------
def _higiene(a: Path) -> subprocess.CompletedProcess:
    return correr(["bash", str(HIGIENE)], a)


def test_higiene_limpia(repos):
    _, _, a = repos
    cp = _higiene(a)
    assert cp.returncode == 0 and "LIMPIO" in cp.stdout, cp.stdout + cp.stderr


@pytest.mark.parametrize("que", ["grande", "dospuntos", "clave", "ps1"])
def test_control_negativo_higiene_atrapa_cada_problema(repos, que):
    _, _, a = repos
    if que == "grande":
        with open(a / "enorme.bin", "wb") as f:
            f.truncate(21 * 1024 * 1024 + 1)
        esperado = "GRANDE"
    elif que == "dospuntos":
        (a / "a:b.txt").write_text("x"); esperado = "a:b.txt"
    elif que == "clave":
        (a / "cfg.txt").write_text("token = AKIA" + "ABCDEFGHIJKLMNOP" + "\n"); esperado = "AKIA"
    else:
        (a / "x.ps1").write_text("Write-Host 'ñ'\n", encoding="utf-8"); esperado = "NO-ASCII"
    git(a, "add", "-A"); git(a, "commit", "-q", "-m", que)
    cp = _higiene(a)
    assert cp.returncode == 1 and "HAY_PROBLEMAS" in cp.stdout and esperado in cp.stdout, cp.stdout + cp.stderr


# ---------- indice_docs.py ----------
def _arbol_docs(raiz: Path) -> Path:
    doc = raiz / "kernel" / "docs" / "GRANDE.md"
    doc.parent.mkdir(parents=True)
    cuerpo = "".join(f"linea {i} " + "x" * 90 + "\n" for i in range(160))
    doc.write_text("# Titulo\n\n## Uno\n" + cuerpo + "\n## Dos\n```\n# no es encabezado\n```\n" + cuerpo + "\n### Dos punto uno\ntexto\n")
    (raiz / "kernel" / "docs" / "CHICO.md").write_text("# Chico\n## no se indexa\n")
    return doc


def _indice(raiz: Path, *extra: str) -> subprocess.CompletedProcess:
    return correr([sys.executable, "-I", str(INDICE), "--raiz", str(raiz), *extra], raiz)


def test_indice_se_genera_y_check_pasa(tmp_path):
    _arbol_docs(tmp_path)
    assert _indice(tmp_path).returncode == 0
    texto = (tmp_path / "traspaso" / "INDICE_DOCS.md").read_text(encoding="utf-8")
    assert "kernel/docs/GRANDE.md" in texto and "CHICO.md" not in texto            # solo los de 12 KB o más
    assert "| 3–164 |" in texto and "| 165–331 |" in texto and "↳ Dos punto uno" in texto          # rangos de línea exactos (Uno, Dos y su subsección)
    assert "no es encabezado" not in texto                                                         # ignora los `#` de los bloques de código
    doc = tmp_path / "kernel" / "docs" / "GRANDE.md"
    nb, nl = len(doc.read_bytes()), doc.read_text(encoding="utf-8").count("\n")
    cabecera = [l for l in texto.splitlines() if l.startswith("## `kernel/docs/GRANDE.md`")][0]
    tokens = f"≈{nb / 2.15 / 1000:.1f}k".replace(".", ",")                                          # 2,15 bytes por token: lo medido el 27/12
    assert f", {nl} líneas, {tokens} tokens" in cabecera, cabecera
    cp = _indice(tmp_path, "--check")
    assert cp.returncode == 0 and "al día" in cp.stdout


def test_control_negativo_check_falla_si_cambia_un_encabezado(tmp_path):
    doc = _arbol_docs(tmp_path)
    assert _indice(tmp_path).returncode == 0
    doc.write_text(doc.read_text().replace("## Dos\n", "## Dos renombrado\n", 1))
    cp = _indice(tmp_path, "--check")
    assert cp.returncode == 1 and "viejo" in cp.stderr


def test_control_negativo_check_falla_si_crece_el_documento_o_falta_el_indice(tmp_path):
    doc = _arbol_docs(tmp_path)
    assert _indice(tmp_path, "--check").returncode == 1                              # todavía no existe
    assert _indice(tmp_path).returncode == 0
    doc.write_text(doc.read_text() + "una línea más\n")
    assert _indice(tmp_path, "--check").returncode == 1                              # mismos encabezados, otro tamaño


def test_el_indice_del_repo_real_esta_al_dia():
    raiz = AQUI.parents[1]
    cp = correr([sys.executable, "-I", str(INDICE), "--raiz", str(raiz), "--check"], raiz)
    assert cp.returncode == 0, cp.stderr


# ---------- pr_cuerpo.py (las funciones puras; lo de la red no se prueba acá) ----------
def _pr_cuerpo():
    import importlib.util
    spec = importlib.util.spec_from_file_location("pr_cuerpo", AQUI / "pr_cuerpo.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


CUERPO = "## A\nuno\n- **CI viejo**\n- detalle viejo\n- Las cifras\n\npie\n"


def test_pr_cuerpo_marca_y_reemplaza_sin_tocar_lo_de_afuera():
    m = _pr_cuerpo()
    marcado = m.marcar_bloque(CUERPO, "ci", "- **CI viejo**", "- Las cifras")
    assert marcado.count("<!-- bloque:ci -->") == 1 and marcado.count("<!-- /bloque:ci -->") == 1
    nuevo = m.reemplazar_bloque(marcado, "ci", "- **CI nuevo**\n- otro")
    assert "CI viejo" not in nuevo and "- **CI nuevo**\n- otro\n<!-- /bloque:ci -->" in nuevo
    assert nuevo.startswith("## A\nuno\n<!-- bloque:ci -->") and nuevo.endswith("- Las cifras\n\npie\n")   # lo de afuera, igual byte a byte


def test_control_negativo_pr_cuerpo_rechaza_marcas_que_faltan_o_se_repiten():
    m = _pr_cuerpo()
    with pytest.raises(ValueError):
        m.reemplazar_bloque(CUERPO, "ci", "x")                                       # sin marcas
    marcado = m.marcar_bloque(CUERPO, "ci", "- **CI viejo**", "- Las cifras")
    with pytest.raises(ValueError):
        m.reemplazar_bloque(marcado + marcado, "ci", "x")                            # marcas duplicadas
    with pytest.raises(ValueError):
        m.marcar_bloque(marcado, "ci", "- **CI viejo**", "- Las cifras")             # ya marcado
    with pytest.raises(ValueError):
        m.marcar_bloque(CUERPO, "ci", "no existe", "- Las cifras")                   # ancla que no está
    with pytest.raises(ValueError):
        m.marcar_bloque(CUERPO, "ci", "- Las cifras", "- **CI viejo**")              # fin antes que inicio


def test_control_negativo_pr_cuerpo_rechaza_un_ancla_repetida():
    m = _pr_cuerpo()
    with pytest.raises(ValueError):
        m.marcar_bloque("uno\n- **CI**\ndos\n- **CI**\n- Las cifras\n", "ci", "- **CI**", "- Las cifras")        # el inicio aparece dos veces: ¿cuál?
    with pytest.raises(ValueError):
        m.marcar_bloque("a\n- **CI**\n- Las cifras\nx\n- Las cifras\n", "ci", "- **CI**", "- Las cifras")        # el fin aparece dos veces


def test_control_negativo_pr_cuerpo_rechaza_la_marca_de_fin_antes_que_la_de_inicio():
    m = _pr_cuerpo()
    with pytest.raises(ValueError):
        m.reemplazar_bloque("a\n<!-- /bloque:ci -->\nb\n<!-- bloque:ci -->\nc\n", "ci", "x")
