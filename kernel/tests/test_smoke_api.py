"""La prueba de humo por API (packaging/smoke_api.py) que CI le corre al servidor de la app de Android dentro del emulador, probada acá contra un servidor REAL en un hilo.

Una prueba que no puede fallar no prueba nada: además de que pase contra un servidor correcto (clave obligatoria), se comprueba que FALLA contra uno que no pide clave,
con una clave equivocada y sin servidor. La corrida completa (6 estilos, repintados, juegos) es lenta: va marcada `slow` y se corre a mano antes de subir cambios al script."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from test_android_entry import Arranque, _entorno_limpio, app_android  # noqa: F401  (las fixtures se reutilizan tal cual)
from test_server import Running

SCRIPT = Path(__file__).resolve().parents[1] / "packaging" / "smoke_api.py"
PYTHON = sys.executable                  # el de verdad: algunas pruebas cambian `sys.executable` (Android simulado) y el cliente de la prueba de humo tiene que seguir corriendo


def correr(url, token, tmp_path, *extra, timeout=120):
    out = tmp_path / "resumen.json"
    p = subprocess.run([PYTHON, str(SCRIPT), "--url", url, "--token", token, "--json-out", str(out), "--out-dir", str(tmp_path / "png"), *extra],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    return p.returncode, p.stdout + p.stderr, (json.loads(out.read_text(encoding="utf-8")) if out.is_file() else None)


def test_los_controles_de_seguridad_pasan_contra_un_servidor_que_exige_la_clave(app_android, tmp_path):
    _, st = app_android
    rc, out, res = correr(f"http://127.0.0.1:{st['port']}", st["token"], tmp_path, "--only", "auth")
    assert rc == 0, out
    assert res["ok"] == res["total"] >= 8 and not res["bad"], out


def test_con_una_clave_equivocada_la_prueba_falla(app_android, tmp_path):
    _, st = app_android
    rc, out, res = correr(f"http://127.0.0.1:{st['port']}", "x" * len(st["token"]), tmp_path, "--only", "auth")
    assert rc == 1 and res["bad"], out                                    # entra con la clave de verdad y sin ella no: con una mala, «con la clave entra» falla


def test_contra_un_servidor_que_no_pide_clave_la_prueba_falla(tmp_path):
    srv = Running(lan=False)                                              # el servidor de escritorio de siempre: acepta pedidos sin clave
    try:
        rc, out, res = correr(f"http://127.0.0.1:{srv.port}", "cualquiera", tmp_path, "--only", "auth")
        assert rc == 1, out
        assert any("NO deja pasar un pedido sin clave" in b or "sin la clave no pasa NADA" in b for b in res["bad"]), res["bad"]
    finally:
        srv.stop()


def test_sin_servidor_la_prueba_falla_y_lo_dice(tmp_path):
    rc, out, res = correr("http://127.0.0.1:1", "x", tmp_path, "--only", "auth", timeout=60)
    assert rc == 1 and res and "el servidor responde" in res["bad"][0], out


@pytest.mark.parametrize("clave", ["-x_y-z", "--doble", "-h"])
def test_una_clave_que_empieza_con_guion_no_se_confunde_con_una_opcion(clave, tmp_path):
    """La clave de la app es base64 «url-safe» (`secrets.token_urlsafe`): 1 de cada 64 empieza con «-» y argparse la tomaba por una opción («argument --token: expected one
    argument», código 2 y sin resumen): la prueba de humo, la de este archivo y CI se ponían rojos AL AZAR. Sin servidor, porque lo que se mide es que el script llegue a probar."""
    rc, out, res = correr("http://127.0.0.1:1", clave, tmp_path, "--only", "auth", timeout=60)
    assert rc == 1 and res and "el servidor responde" in res["bad"][0], out


def test_el_argumento_de_la_clave_se_arma_con_igual_y_no_toca_lo_demas():
    import importlib.util
    spec = importlib.util.spec_from_file_location("smoke_api_bajo_prueba", SCRIPT)
    smoke = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(smoke)
    assert smoke._argv(["--url", "u", "--token", "-a", "--only", "auth"]) == ["--url", "u", "--token=-a", "--only", "auth"]
    assert smoke._argv(["--token=-a", "--only", "auth"]) == ["--token=-a", "--only", "auth"]          # ya viene con «=»: no se toca
    assert smoke._argv(["--url", "u", "--token"]) == ["--url", "u", "--token"]                          # sin valor: argparse dice lo de siempre


# ───────────────────────────────────────────────────────────── la réplica de punta a punta (lo que en el APK no podía correr)
def _url(st):
    return f"http://127.0.0.1:{st['port']}"


def test_el_paso_de_replica_pasa_con_el_sello_en_este_proceso_como_en_android(app_android, tmp_path, monkeypatch):
    """Android simulado en la PC: el servidor de la app corre en un hilo de ESTE proceso, así que lo que se cambia acá lo ve el sello. Es lo que CI le exige al emulador (`--sello-en-proceso`)."""
    monkeypatch.setenv("KERNEL_SELLO_EN_PROCESO", "1")
    _, st = app_android
    rc, out, res = correr(_url(st), st["token"], tmp_path, "--only", "replica", "--sello-en-proceso", timeout=1200)
    assert rc == 0 and not res["bad"], out
    assert res["total"] >= 15 and "en este proceso" in out
    for png in ("replica-comparacion", "personaje-nuevo-comparacion", "replica-poses", "replica-3d-vistas"):
        assert (tmp_path / "png" / f"{png}.png").read_bytes()[:4] == b"\x89PNG", png
    assert "poses: se hace el ciclo de 8 cuadros" in out and "3D por capas: el GLB con material existe" in out         # los pasos nuevos corrieron de verdad (no se saltearon)


def test_el_paso_de_replica_exige_el_modo_en_este_proceso_y_solo_eso_falla(app_android, tmp_path):
    """Control negativo: en una PC normal el sello lanza otro Python; con `--sello-en-proceso` la prueba falla por esa razón y por ninguna otra."""
    _, st = app_android
    rc, out, res = correr(_url(st), st["token"], tmp_path, "--only", "replica", "--sello-en-proceso", timeout=1200)
    assert rc == 1, out
    assert len(res["bad"]) == 2 and all("corrió en este proceso" in b for b in res["bad"]), res["bad"]
    assert "proceso aparte" in out


def test_el_paso_de_replica_habria_atrapado_el_defecto_del_apk(app_android, tmp_path, monkeypatch):
    """El defecto real: `sys.executable` era `app_process` y el sello lanzaba ESO en vez de un Python. Con el código de antes (se asume que hay Python aparte) el sello da `ok: false`
    con ERROR y la prueba de humo tiene que ponerse en rojo: sin esto, el paso nuevo del emulador podría pasar siempre."""
    from kernel_ai import aislado
    falso = tmp_path / "app_process64"
    falso.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    falso.chmod(0o755)
    monkeypatch.setattr(sys, "executable", str(falso))
    monkeypatch.setattr(aislado, "hay_python_aparte", lambda: True)                      # el supuesto de antes
    _, st = app_android
    rc, out, res = correr(_url(st), st["token"], tmp_path, "--only", "replica", timeout=1200)
    assert rc == 1, out
    assert any("repintada SIN la imagen" in b for b in res["bad"]) and any("vestido SIN la imagen" in b for b in res["bad"]), res["bad"]


def test_el_humo_se_pone_en_rojo_si_las_poses_o_el_3d_salen_mal(app_android, tmp_path, monkeypatch):
    """Control negativo de los pasos de poses y de 3D por capas: se falsean los resultados del servidor DESPUÉS de que el trabajo real corrió (la pose cero deja de repintar idéntica, el frente 3D
    no calza con la silueta, el GLB queda trunco) y la prueba de humo tiene que ponerse en rojo por esas tres comprobaciones y por ninguna otra: un paso que siempre da «bien» no prueba nada."""
    from kernel_ai.character.replica import extras
    poses0, solido0 = extras.poses, extras.solido

    def _retocar(archivo, **cambios):
        d = json.loads(archivo.read_text(encoding="utf-8"))
        d.update(cambios)
        archivo.write_text(json.dumps(d), encoding="utf-8")

    def poses_mal(modelo, salida, **kw):
        doc = poses0(modelo, salida, **kw)
        _retocar(Path(salida) / "replica_poses.json", pose_cero_identica=False)
        return doc

    def solido_mal(ref, salida, *a, **kw):
        doc = solido0(ref, salida, *a, **kw)
        _retocar(Path(salida) / "solido_medidas.json", iou_frente_vs_2d=0.42)
        (Path(salida) / "solido_pbr.glb").write_bytes(b"glTF" + b"\0" * 100)
        return doc

    monkeypatch.setattr(extras, "poses", poses_mal)
    monkeypatch.setattr(extras, "solido", solido_mal)
    _, st = app_android
    rc, out, res = correr(_url(st), st["token"], tmp_path, "--only", "replica", timeout=1200)       # sin `--sello-en-proceso`: acá el sello corre aparte y está bien
    assert rc == 1, out
    malas = res["bad"]
    assert len(malas) == 3, malas
    assert any("poses: se hace el ciclo de 8 cuadros" in b for b in malas), malas
    assert any("el frente calza con la silueta" in b for b in malas), malas
    assert any("el GLB con material existe" in b for b in malas), malas
    assert "pose cero idéntica False" in out and "IoU 0.42" in out, out                              # y cada una dice POR QUÉ falló (el detalle sale en la línea «MAL … → …»)


@pytest.mark.slow
def test_la_corrida_completa_pasa_contra_el_servidor_de_la_app(app_android, tmp_path):
    """Lo mismo que corre CI en el emulador: subir referencias, 6 estilos aprendidos y repintados, una pintura, los juegos de Godot 2D y de Roblox, el estilo exportado."""
    _, st = app_android
    rc, out, res = correr(f"http://127.0.0.1:{st['port']}", st["token"], tmp_path, timeout=1500)
    # En la computadora de desarrollo hay PyTorch, Godot y/o Rojo: el diagnóstico de la app de Android dice que NO los trae, y acá sí. Lo único que puede fallar es esa verdad.
    malas = [b for b in (res or {"bad": ["sin resumen"]})["bad"] if "dice la verdad sobre lo que no trae" not in b]
    assert not malas, out
    assert (tmp_path / "png" / "repintada-pixel.png").is_file() and (tmp_path / "png" / "pintura-nueva.png").is_file()
