"""«Enviar informe»: un zip chico para pedir correcciones, armado a pedido de la persona, SIN sus imágenes originales y SIN la clave de acceso.

Cada garantía tiene su control negativo: la prueba de «no lleva la clave» primero comprueba que la clave SÍ estaba en el registro (si no, no probaría nada), y la de «no lleva tus
imágenes» deja la imagen original en la carpeta de la corrida (donde de verdad vive) y mira que no viaje ni por nombre ni por contenido."""
import io
import json
import re
import zipfile
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from kernel_ai import android, report
from kernel_ai.character.library import Library
from kernel_ai.core import jsonio, paths

TOKEN = "t0k3n-S3cr3t0-que-no-puede-viajar-0123456789abcdefABCDEF"


def _png(w=120, h=160, seed=3) -> bytes:
    rng = np.random.default_rng(seed)
    a = (rng.random((h, w, 3)) * 255).astype(np.uint8)
    b = io.BytesIO()
    Image.fromarray(a).save(b, "PNG")
    return b.getvalue()


@pytest.fixture
def datos(kernel_home):
    """Una carpeta de datos con clave, registro (que la menciona), un personaje con imagen del usuario y una corrida terminada."""
    home = paths.home()
    (home / "token").write_text(TOKEN, encoding="utf-8")
    (home / "logs").mkdir(exist_ok=True)
    # el relleno va PRIMERO: el informe lleva el final del registro, y lo que importa (con la clave adentro) tiene que quedar en ese final
    (home / "logs" / "server.log").write_text("linea de relleno\n" * 40_000 + f"2026-01-01 INFO arranque\n2026-01-01 INFO GET /?token={TOKEN} 200\n2026-01-01 WARNING Authorization: Bearer {TOKEN}\n",
                                              encoding="utf-8")
    lib = Library()
    meta = lib.create("Vaquera de prueba")
    cid = meta["id"]
    original = _png(seed=11)
    lib.add_image(cid, original, filename="mi-foto-privada.png")
    rid, folder = lib.new_run(cid)
    (folder / "original.png").write_bytes(original)                         # la imagen de la persona vive en la carpeta de la corrida: NO tiene que viajar
    (folder / "see.jpg").write_bytes(original)
    (folder / "obra.png").write_bytes(_png(200, 260, seed=5))              # lo que Kernel dibujó: sí viaja, en miniatura
    jsonio.write_json(folder / "run.json", {"id": rid, "type": "obra", "created": "2026-01-01T00:00:00", "sections": [{"key": "obra", "title": "Obra", "metrics": {"capped": False}, "image": "obra.png"}]})
    jsonio.write_json(folder / "report.json", {"decisions": ["pose: ready"], "note": f"Authorization: Bearer {TOKEN}"})
    jsonio.write_json(folder / "card.json", {"v": 1, "top": {"kind": "tshirt", "color": "#a8a7a2"}})
    lib.modify(cid, lambda m: m["runs"].append({"id": rid, "created": "2026-01-01T00:00:00", "quality": "rapida", "type": "obra", "pct": None}))
    return {"cid": cid, "rid": rid, "original": original, "folder": folder, "home": home}


def _leer(path):
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        return {n: z.read(n) for n in z.namelist()}


def test_el_informe_lleva_lo_necesario(datos, tmp_path):
    res = report.build(tmp_path / "i.zip", "Redmi de prueba · Android 14")
    z = _leer(res["path"])
    assert set(z) >= {"LEEME.txt", "sistema.json", "registro.txt", "trabajos.json", "personajes.json"}
    assert set(res["entries"]) == set(z)
    sistema = json.loads(z["sistema.json"])
    assert sistema["kernel"] and sistema["python"] and "Redmi de prueba" in sistema["device"] and sistema["schema_version"] >= 1
    assert "Redmi de prueba" in z["registro.txt"].decode("utf-8") and "arranque" in z["registro.txt"].decode("utf-8")
    base = f"corridas/{datos['cid']}/{datos['rid']}/"
    assert {base + "report.json", base + "card.json", base + "run.json", base + "obra-miniatura.png"} <= set(z), sorted(z)
    chars = json.loads(z["personajes.json"])
    assert chars[0]["name"] == "Vaquera de prueba" and chars[0]["images"] == 1 and chars[0]["runs"][0]["id"] == datos["rid"]


def test_el_informe_no_lleva_la_clave_control_negativo(datos, tmp_path):
    crudo = (datos["home"] / "logs" / "server.log").read_text(encoding="utf-8")
    assert TOKEN in crudo, "control: la clave SÍ está en el registro de origen (si no, esta prueba no probaría nada)"
    assert TOKEN in (datos["folder"] / "report.json").read_text(encoding="utf-8")
    z = _leer(report.build(tmp_path / "i.zip")["path"])
    for nombre, datos_ in z.items():
        assert TOKEN.encode() not in datos_, f"la clave viaja en {nombre}"
        assert TOKEN[:24].encode() not in datos_, f"un pedazo de la clave viaja en {nombre}"
    assert b"<clave>" in z["registro.txt"] or b"<oculto>" in z["registro.txt"], "se tiene que ver que se tapó algo"
    # y la función que tapa es la que hace el trabajo (no un efecto de que el registro quedó recortado)
    assert TOKEN not in report.redact(f"x token={TOKEN} y") and "<clave>" in report.redact(f"x token={TOKEN} y")
    assert report.redact("sin claves acá") == "sin claves acá"


def test_el_informe_no_lleva_tus_imagenes_originales_control_negativo(datos, tmp_path):
    # control: la imagen original está en la corrida y en la ficha del personaje; hay otras imágenes (la obra) que sí viajan
    assert (datos["folder"] / "original.png").read_bytes() == datos["original"]
    z = _leer(report.build(tmp_path / "i.zip")["path"])
    assert not any(re.search(r"original|see\.jpg|refs|mi-foto-privada|datasets", n) for n in z), sorted(z)
    for nombre, contenido in z.items():
        assert datos["original"] not in contenido, f"los bytes de tu imagen viajan en {nombre}"
        assert b"mi-foto-privada" not in contenido, f"el nombre de tu archivo viaja en {nombre}"
        if nombre.endswith(".png"):
            im = Image.open(io.BytesIO(contenido))
            assert max(im.size) <= report.THUMB
            orig = np.asarray(Image.open(io.BytesIO(datos["original"])).convert("RGB").resize(im.size), np.float32)
            assert np.abs(np.asarray(im.convert("RGB"), np.float32) - orig).mean() > 20, "la miniatura no puede ser tu imagen"
    miniatura = [n for n in z if n.endswith("obra-miniatura.png")]
    assert len(miniatura) == 1, "la obra terminada (lo que Kernel dibujó) sí viaja, en miniatura"


def test_el_informe_es_chico_aunque_el_registro_sea_enorme(datos, tmp_path):
    assert (datos["home"] / "logs" / "server.log").stat().st_size > 500_000
    res = report.build(tmp_path / "i.zip")
    assert res["bytes"] < 400_000, res["bytes"]
    assert len(_leer(res["path"])["registro.txt"]) < report.MAX_LOG + 2000


def test_sin_datos_tambien_arma_un_informe_util(tmp_path):
    z = _leer(report.build(tmp_path / "vacio.zip", "PC")["path"])
    assert "todavía no hay registro" in z["registro.txt"].decode("utf-8")
    assert json.loads(z["personajes.json"]) == [] and json.loads(z["trabajos.json"]) == []


def test_solo_las_ultimas_corridas_viajan(datos, tmp_path):
    lib = Library()
    for i in range(report.MAX_RUNS + 3):
        rid, folder = lib.new_run(datos["cid"])
        jsonio.write_json(folder / "run.json", {"id": rid, "type": "obra", "sections": []})
        jsonio.write_json(folder / "report.json", {"n": i})
        lib.modify(datos["cid"], lambda m, rid=rid, i=i: m["runs"].append({"id": rid, "created": f"2026-02-{i + 1:02d}T00:00:00", "quality": "rapida", "type": "obra", "pct": None}))
    z = _leer(report.build(tmp_path / "i.zip")["path"])
    corridas = {n.split("/")[2] for n in z if n.startswith("corridas/")}
    assert len(corridas) == report.MAX_RUNS, corridas


def test_una_corrida_nueva_reintenta_si_el_id_choca(datos, monkeypatch):
    """El id lleva 16 bits al azar: dos corridas en el mismo segundo chocan 1 de cada 65 536 veces (ya rompió `test_solo_las_ultimas_corridas_viajan` en una corrida limpia). La segunda tiene que pedir otro."""
    lib = Library()
    sufijos = iter(["abcd", "abcd", "abcd", "ef01"])
    monkeypatch.setattr("kernel_ai.character.library.time.strftime", lambda f, *a: "20260101_000000")
    monkeypatch.setattr("kernel_ai.character.library.secrets.token_hex", lambda n: next(sufijos))
    r1, f1 = lib.new_run(datos["cid"])
    r2, f2 = lib.new_run(datos["cid"])
    assert (r1, r2) == ("r_20260101_000000_abcd", "r_20260101_000000_ef01") and f1 != f2 and f1.is_dir() and f2.is_dir()


def test_el_puente_de_android_arma_el_zip_o_devuelve_el_motivo(datos, tmp_path):
    destino = tmp_path / "cache" / "informe.zip"
    assert android.report_zip(str(destino), "Redmi · Android 14") == ""
    assert "sistema.json" in _leer(destino)
    carpeta = tmp_path / "ocupada"
    carpeta.mkdir()
    err = android.report_zip(str(carpeta), "x")                                 # un destino imposible (es una carpeta): da el motivo en vez de explotar
    assert err and len(err) <= 300, err


def test_la_carpeta_de_informes_guarda_solo_los_ultimos_cinco(datos):
    carpeta = paths.home() / "reports"
    carpeta.mkdir(parents=True, exist_ok=True)
    viejos = [carpeta / f"informe-20200101-0000{i:02d}.zip" for i in range(8)]
    for f in viejos:
        f.write_bytes(b"PK")
    nuevo = report.build_in_reports_folder("PC")
    quedan = sorted(p.name for p in carpeta.glob("informe-*.zip"))
    assert quedan == [f.name for f in viejos[4:]] + [nuevo["name"]], quedan


# ───────────────────────────────────────────────────────────── por el servidor (PC)
def test_el_servidor_arma_y_sirve_el_informe(datos):
    from test_server import Client, Running
    r = Running()
    try:
        c = Client(r.port)
        st, _, out = c.post("/api/report")
        assert st == 201 and re.fullmatch(r"informe-\d{8}-\d{6}\.zip", out["name"]) and out["url"] == f"/api/report/{out['name']}" and "sistema.json" in out["entries"]
        st, h, cuerpo = c.get(out["url"], raw=True)
        assert st == 200 and h["content-type"] == "application/zip" and "attachment" in h["content-disposition"] and h["cache-control"] == "no-store"
        assert cuerpo[:2] == b"PK" and len(cuerpo) == out["bytes"]
        with zipfile.ZipFile(io.BytesIO(cuerpo)) as z:
            assert all(TOKEN.encode() not in z.read(n) for n in z.namelist())
        # sin el encabezado de «cambia algo» no se arma; y solo se sirven los informes con el nombre exacto (nada de rutas)
        assert c.req("POST", "/api/report", json_body={}, csrf=False)[0] in (400, 403)
        for malo in ("../token", "informe-1.zip", "informe-20200101-000000.zip", "..%2ftoken", "informe-20200101-000000.zip/../../token"):
            assert c.get(f"/api/report/{malo}")[0] in (400, 404), malo
    finally:
        r.stop()
