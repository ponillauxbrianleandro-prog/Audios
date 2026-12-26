"""Lo que falló en la primera corrida real en Windows (GitHub Actions, windows-2022) y que se prueba en CUALQUIER sistema, para que no vuelva a pasar sin que nadie lo vea.

Cada prueba tiene su control negativo: una comprobación que no puede fallar no prueba nada."""
from __future__ import annotations

import json
import os
import stat
import zipfile
from pathlib import Path

import pytest

from kernel_ai.evaluation.b0 import validate_description
from kernel_ai.game.godot_project import slugify
from kernel_ai.research.webimage import host_interno, ipv4_de_inet_aton
from kernel_ai.server import ops
from kernel_ai.server.workspace import NAME_RX


# ───────────────────────────────────────── direcciones IPv4 «disfrazadas»: el filtro no puede depender del resolutor del sistema
@pytest.mark.parametrize("host, esperada", [("127.1", "127.0.0.1"), ("2130706433", "127.0.0.1"), ("0x7f000001", "127.0.0.1"), ("0177.0.0.1", "127.0.0.1"), ("10.1", "10.0.0.1"),
                                            ("0xA9.0xFE.0xA9.0xFE", "169.254.169.254"), ("192.168.1", "192.168.0.1"), ("8.8.8.8", "8.8.8.8"), ("1.1", "1.0.0.1")])
def test_las_formas_de_inet_aton_se_interpretan_sin_ayuda_del_sistema(host, esperada):
    assert str(ipv4_de_inet_aton(host)) == esperada


@pytest.mark.parametrize("host", ["08.1", "0x", "256.1.1.1", "1.2.3.4.5", "example.com", "1e3", "", "..", "127.0.0.", "0xZZ", "-1", "999999999999"])
def test_lo_que_no_es_una_direccion_numerica_no_se_confunde_con_una(host):
    assert ipv4_de_inet_aton(host) is None, host


@pytest.mark.parametrize("host", ["127.1", "2130706433", "0x7f000001", "0177.0.0.1", "0.1", "10.1", "0xA9.0xFE.0xA9.0xFE", "192.168.1"])
def test_los_hosts_internos_disfrazados_se_bloquean_sin_resolver_nombres(host, monkeypatch):
    import socket
    def sin_dns(*a, **k):
        raise OSError("sin resolutor (como `getaddrinfo(\"127.1\")` en Windows)")
    monkeypatch.setattr(socket, "getaddrinfo", sin_dns)
    assert host_interno(host), host


def test_control_negativo_una_direccion_publica_disfrazada_no_se_bloquea(monkeypatch):
    import socket
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: (_ for _ in ()).throw(OSError("sin resolutor")))
    assert not host_interno("0x08080808") and not host_interno("134744072") and not host_interno("8.526344"), "8.8.8.8 en otras formas es pública"


# ───────────────────────────────────────── nombres reservados de Windows
@pytest.mark.parametrize("nombre", ["con", "CON", "Nul", "aux", "prn", "com1", "COM9", "lpt1", "LPT9", "com0"])
def test_un_nombre_de_dispositivo_de_windows_no_vale_como_nombre_de_conjunto(nombre):
    assert NAME_RX.match(nombre) is None, nombre


@pytest.mark.parametrize("nombre", ["default", "consola", "auxiliar", "nulo", "com10", "mis-fotos", "A_1", "x" * 40])
def test_control_negativo_los_nombres_normales_siguen_valiendo(nombre):
    assert NAME_RX.match(nombre), nombre


@pytest.mark.parametrize("nombre", ["", "x" * 41, "con espacio", "ñandú", "a/b", "..", "a.b", None, 5])
def test_las_reglas_de_siempre_se_mantienen(nombre):
    assert NAME_RX.match(nombre) is None


@pytest.mark.parametrize("nombre, slug", [("Con", "con-juego"), ("NUL", "nul-juego"), ("aux", "aux-juego"), ("Com3", "com3-juego"), ("Mi Juego", "mi-juego"), ("Consola", "consola"), ("", "juego")])
def test_el_nombre_de_archivo_del_juego_no_es_un_dispositivo_de_windows(nombre, slug):
    assert slugify(nombre) == slug


# ───────────────────────────────────────── validador de privacidad: JSON duplica las barras invertidas de una ruta de Windows
def _descripcion():
    from kernel_ai.vision import describe
    import numpy as np
    from PIL import Image
    return describe, np, Image


def test_el_validador_ve_una_ruta_de_windows_aunque_json_la_escape(tmp_path):
    describe, np, Image = _descripcion()
    f = tmp_path / "x.png"
    Image.fromarray((np.random.default_rng(1).random((48, 48, 3)) * 255).astype("uint8")).save(f)
    d = describe.describe(str(f), max_side=64)
    privada = r"C:\Users\persona\AppData\Local\Temp\kb0_abc"
    fuga = json.loads(json.dumps(d))
    fuga["image"]["origen"] = privada + r"\secreto.png"
    assert validate_description(fuga, forbidden=[privada]), "la ruta escapada por JSON (C:\\\\Users…) tiene que detectarse"
    assert validate_description({**fuga, "image": {**fuga["image"], "origen": privada.replace("\\", "/") + "/secreto.png"}}, forbidden=[privada]), "con barras normales también"
    assert not validate_description(d, forbidden=[privada]), "control negativo: una descripción sin la ruta no se marca"
    assert not validate_description(d, forbidden=[""]), "una ruta vacía no marca todo"


# ───────────────────────────────────────── zip del proyecto: el bit de ejecución se marca por nombre (Windows no lo guarda en el disco)
def test_el_zip_marca_como_ejecutables_los_de_linux_y_macos_aunque_el_disco_no_lo_diga(tmp_path):
    src = tmp_path / "juego"
    src.mkdir()
    for nombre in ("mijuego.x86_64", "lanzador.sh", "Mi.AppImage", "datos.json", "LEEME.txt"):
        f = src / nombre
        f.write_bytes(b"contenido")
        os.chmod(f, 0o644)                                              # como en Windows: sin bit de ejecución
    z = tmp_path / "salida.zip"
    assert ops._zip_tree(z, src, "juego-x") == 5
    with zipfile.ZipFile(z) as zf:
        modo = {i.filename.split("/")[-1]: (i.external_attr >> 16) & 0o777 for i in zf.infolist()}
        assert zf.testzip() is None and zf.read("juego-x/datos.json") == b"contenido"
    assert modo["mijuego.x86_64"] == modo["lanzador.sh"] == modo["Mi.AppImage"] == 0o755
    assert not modo["datos.json"] & 0o111 and not modo["LEEME.txt"] & 0o111, "control negativo: los datos no se vuelven ejecutables"
    assert stat.S_ISREG(zipfile.ZipFile(z).getinfo("juego-x/mijuego.x86_64").external_attr >> 16)
