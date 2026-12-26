"""Referencias del usuario (capturas de juegos de terceros en tests/fixtures/refs_usuario): están completas, coinciden con las huellas del README y NO entran en ningún paquete
(rueda, ejecutable ni APK). Con controles negativos: una configuración que sí las incluyera tiene que ser detectada."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
REFS = ROOT / "tests" / "fixtures" / "refs_usuario"


def huellas_del_readme(texto: str) -> dict:
    """`img1_pixel_vaquera.jpg` → sha256, leído de la tabla del README."""
    return {m.group(1): m.group(2) for m in re.finditer(r"\|\s*`([\w.-]+\.jpg)`\s*\|[^\n]*?`([0-9a-f]{64})`\s*\|", texto)}


def paquetes_extra(pyproject: str) -> list:
    """Lo que `[tool.setuptools.packages.find] include` agrega además de `kernel_ai*` (la rueda no puede llevar carpetas de pruebas)."""
    m = re.search(r"\[tool\.setuptools\.packages\.find\][^\[]*?include\s*=\s*\[([^\]]*)\]", pyproject, re.S)
    assert m, "no encontré `include` en [tool.setuptools.packages.find]"
    return [n for n in re.findall(r'"([^"]+)"', m.group(1)) if not n.startswith("kernel_ai")]


def test_el_readme_lista_las_tres_referencias_con_su_huella():
    h = huellas_del_readme((REFS / "README.md").read_text(encoding="utf-8"))
    assert sorted(h) == ["img1_pixel_vaquera.jpg", "img2_realista_revolver.jpg", "img3_pixel_soldado_logo.jpg"], h
    assert all(len(v) == 64 for v in h.values())


def test_las_referencias_son_las_que_dice_el_readme():
    jpgs = sorted(REFS.glob("*.jpg"))
    if not jpgs:
        pytest.skip("las referencias del usuario no están (se retiraron a pedido): las pruebas que las usan se saltean")
    h = huellas_del_readme((REFS / "README.md").read_text(encoding="utf-8"))
    for p in jpgs:
        assert p.name in h, f"{p.name} no figura en el README (procedencia y huella)"
        assert hashlib.sha256(p.read_bytes()).hexdigest() == h[p.name], f"{p.name} no coincide con la huella del README"


def test_la_rueda_solo_lleva_kernel_ai():
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert paquetes_extra(pyproject) == []
    datos = next(l for l in pyproject.splitlines() if l.startswith("kernel_ai = ["))          # package-data de kernel_ai
    assert "tests" not in datos and "refs_usuario" not in datos and "fixtures" not in datos


def test_control_negativo_una_rueda_que_incluyera_las_pruebas_se_detecta():
    malo = (ROOT / "pyproject.toml").read_text(encoding="utf-8").replace('include = ["kernel_ai*"]', 'include = ["kernel_ai*", "tests*"]')
    assert paquetes_extra(malo) == ["tests*"]


def test_el_ejecutable_y_el_apk_solo_toman_kernel_ai():
    spec = (ROOT / "packaging" / "kernel.spec").read_text(encoding="utf-8")
    assert 'collect_data_files("kernel_ai"' in spec and "refs_usuario" not in spec and "fixtures" not in spec
    gradle = (ROOT / "android" / "app" / "build.gradle.kts").read_text(encoding="utf-8")
    assert 'rootProject.file("../kernel_ai")' in gradle and "refs_usuario" not in gradle and "../tests" not in gradle and "fixtures" not in gradle
