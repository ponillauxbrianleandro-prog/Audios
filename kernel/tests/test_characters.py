"""«Mis personajes»: fichas, imágenes numeradas, análisis, entrenamiento (rehacer desde cero, pose nueva y animación), escenarios, API y MCP.
Los personajes de prueba son originales (maniquíes del renderizador propio). Las redes de visión son opcionales: sin ellas también tiene que andar."""
import base64
import io
import json
import sqlite3
import struct
import zipfile
from urllib.parse import quote

import numpy as np
from scipy import ndimage as ndi
import pytest
from PIL import Image

from kernel_ai.character import rig, trainer
from kernel_ai.character.library import CharacterError, Library
from kernel_ai.nn import onnxlite
from kernel_ai.render import builders, sdf
from test_server import Client, Running

CON_REDES = onnxlite.available("u2netp") and onnxlite.available("movenet_lightning")


def png(arr) -> bytes:
    b = io.BytesIO()
    Image.fromarray((np.clip(arr, 0, 1) * 255 + 0.5).astype(np.uint8)).save(b, "PNG")
    return b.getvalue()


def hero(pose="idle", size=320, seed=3, **params) -> bytes:
    """Un personaje original sobre fondo blanco, como el que dibujaría alguien."""
    sc = builders.humanoid(dict(dict(pose=pose, outfit="overalls", hat="cap"), **params), None, seed=seed)
    r = sdf.render_scene(sc, size=size, aspect=0.75)
    return png(0.97 * (1 - r["mask"][..., None]) + r["rgb"])


def landscape(w=420, h=300) -> bytes:
    """Un escenario sencillo: cielo con nubes, montañas, pasto, camino y una casa."""
    rng = np.random.default_rng(5)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    horizon = h * 0.52
    img = np.zeros((h, w, 3), np.float32)
    t = np.clip(yy / horizon, 0, 1)[..., None]
    img[:] = np.array([0.25, 0.45, 0.82]) * (1 - t) + np.array([0.55, 0.72, 0.92]) * t
    for cx, cy, r in ((80, 40, 22), (110, 36, 26), (300, 60, 20)):
        img[(xx - cx) ** 2 + (yy - cy) ** 2 < r * r] = (0.95, 0.96, 0.98)
    ridge = horizon - 60 * np.maximum(0, 1 - np.abs(xx - w * 0.4) / 120) - 40 * np.maximum(0, 1 - np.abs(xx - w * 0.85) / 90)
    img[(yy > ridge) & (yy < horizon)] = (0.40, 0.46, 0.62)
    ground = yy >= horizon
    img[ground] = (0.32, 0.55, 0.22)
    path = ground & (np.abs(xx - w * 0.45) < (yy - horizon) * 0.45 + 8)
    img[path] = (0.66, 0.54, 0.38)
    img[ground] = np.clip(img[ground] + rng.normal(0, 0.025, (int(ground.sum()), 1)), 0, 1)
    house = (np.abs(xx - w * 0.74) < 36) & (yy > horizon - 40) & (yy < horizon + 18)
    img[house] = (0.82, 0.66, 0.46)
    roof = (yy > horizon - 66) & (yy <= horizon - 40) & (np.abs(xx - w * 0.74) < (yy - (horizon - 66)) * 1.7)
    img[roof] = (0.60, 0.20, 0.16)
    return png(img)


def nuevo(lib: Library, name="Héroe", **kw):
    c = lib.create(name, **kw)
    return c["id"]


# ───────────────────────────────────────────────────────────── biblioteca
def test_las_imagenes_se_numeran_no_se_duplican_y_lo_borrado_queda_en_copia(kernel_home):
    lib = Library()
    cid = nuevo(lib)
    a, b = hero("idle"), hero("wave")
    assert lib.add_image(cid, a)["seq"] == 1
    assert lib.add_image(cid, b)["seq"] == 2
    again = lib.add_image(cid, a)
    assert again["new"] is False and again["seq"] == 1 and again["count"] == 2
    lib.remove_image(cid, 1)
    assert [it.seq for it in lib.refs(cid).items() if it.has_pixels] == [2]
    assert list((kernel_home / "backups" / "personajes-borrados" / cid).glob("imagen-000001-*.png"))
    assert lib.add_image(cid, hero("run"))["seq"] == 3             # los números no se reusan
    header = lib.header(lib.get(cid))
    assert header["n_refs"] == 2 and header["n_runs"] == 0
    assert lib.delete(cid) and not (kernel_home / "characters" / cid).exists()
    assert list((kernel_home / "backups" / "personajes-borrados").glob(f"{cid}-*"))
    with pytest.raises(CharacterError):
        lib.get(cid)


def test_borrar_un_personaje_sin_imagenes_cierra_su_base(kernel_home):
    lib = Library()
    cid = nuevo(lib)
    lib.add_image(cid, hero("idle"))
    lib.remove_image(cid, 1)
    store = lib.refs(cid)
    assert len(store) == 0 and not store                             # vacío: en Python vale «falso», y así se quedaba abierto
    assert lib.delete(cid) is True
    with pytest.raises(sqlite3.ProgrammingError):                    # cerrada: en Windows una base abierta no deja mover la carpeta
        store.db.execute("SELECT 1")


@pytest.mark.parametrize("bad", ["../x", "c_1/../../etc", "", "C_ABC", "a" * 50])
def test_los_identificadores_raros_se_rechazan(kernel_home, bad):
    with pytest.raises(CharacterError):
        Library().get(bad)


def test_el_analisis_encuentra_al_protagonista_y_su_esqueleto(kernel_home):
    lib = Library()
    cid = nuevo(lib)
    lib.add_image(cid, hero("idle", size=400))
    a = lib.analysis(cid, 1, 640)
    j = a.joints
    assert a.view == "front" and a.cut["kind"] == "character"
    assert j["head_top"][1] < j["neck"][1] < j["pelvis"][1] < j["knee_L"][1] < j["ankle_L"][1]
    assert j["shoulder_L"][0] < j["shoulder_R"][0]                  # izquierda y derecha de la IMAGEN
    ys = np.nonzero(a.mask > 0.5)[0]
    assert 0.2 < (j["neck"][1] - ys.min()) / (ys.max() - ys.min()) < 0.5


@pytest.mark.parametrize("con_red", [True, False])
def test_el_codo_de_un_brazo_pegado_a_la_armadura_no_queda_hundido_en_el_torso(kernel_home, monkeypatch, con_red):
    if not con_red:
        monkeypatch.setattr(rig, "_movenet_points", lambda *a, **k: {})
    lib = Library()
    cid = nuevo(lib)
    lib.add_image(cid, hero("idle", size=560, build="stocky", outfit="armor", hat="none", hair="ponytail"))
    a = lib.analysis(cid, 1, 768)
    ys = np.nonzero(a.mask > 0.5)[0]
    H = float(ys.max() - ys.min() + 1)
    for side, sgn in (("L", -1), ("R", 1)):
        s, e, w = (a.joints[f"{k}_{side}"] for k in ("shoulder", "elbow", "wrist"))
        linea = s[0] + (w[0] - s[0]) * (e[1] - s[1]) / (w[1] - s[1])
        assert (linea - e[0]) * sgn < 0.035 * H, (side, s, e, w)


def test_las_correcciones_a_mano_mandan(kernel_home):
    lib = Library()
    cid = nuevo(lib)
    lib.add_image(cid, hero("idle"))
    lib.set_overrides(cid, 1, view="back", joints={"neck": [0.5, 0.33]})
    a = lib.analysis(cid, 1, 640)
    assert a.view == "back" and a.joints_source["neck"] == "vos"
    assert a.joints["neck"] == pytest.approx([0.5 * a.mask.shape[1], 0.33 * a.mask.shape[0]], abs=0.5)
    paint = np.zeros((426, 320, 4), np.float32)
    paint[0:80, 0:80] = 1.0                                          # pintar: «esto también es el personaje»
    lib.set_overrides(cid, 1, mask_add=png(paint))
    assert lib.analysis(cid, 1, 640).mask[10:50, 10:50].mean() > 0.9
    lib.set_overrides(cid, 1, reset=True)
    b = lib.analysis(cid, 1, 640)
    assert b.view == "front" and b.mask[10:50, 10:50].mean() < 0.1
    with pytest.raises(CharacterError):
        lib.set_overrides(cid, 1, joints={"cola": [0.5, 0.5]})


def test_en_fondos_con_detalle_un_hueco_con_los_colores_del_personaje_se_rellena_y_uno_con_los_del_fondo_no():
    from kernel_ai.character import cutout

    rgb = np.zeros((200, 200, 3), np.float32) + (0.30, 0.55, 0.20)          # pasto
    rgb += np.random.default_rng(1).normal(0, 0.02, rgb.shape).astype(np.float32)
    body = np.zeros((200, 200), bool)
    body[40:180, 60:140] = True
    rgb[body] = (0.82, 0.85, 0.90)                                          # armadura clara
    missed, window = np.zeros_like(body), np.zeros_like(body)
    missed[60:90, 80:120] = True                                            # un pedazo de armadura que la red no vio
    window[120:150, 80:120] = True                                          # acá sí se ve el pasto de atrás (entre brazo y torso)
    rgb[window] = (0.30, 0.55, 0.20)
    out = cutout._fill_small_holes(body & ~missed & ~window, np.clip(rgb, 0, 1).astype(np.float32), None)
    assert out[missed].all()
    assert not out[window].any()


def test_borrar_un_personaje_no_pierde_nada_aunque_no_se_pueda_mover_la_carpeta(kernel_home, monkeypatch):
    from kernel_ai.character import library as library_mod
    from kernel_ai.core import paths

    lib = Library()
    cid = nuevo(lib)
    lib.add_image(cid, hero("idle"))

    def ocupado(src, dst):
        raise PermissionError("el archivo está en uso")

    monkeypatch.setattr(library_mod.os, "rename", ocupado)            # lo que hace Windows con un archivo abierto
    monkeypatch.setattr(library_mod.time, "sleep", lambda s: None)
    assert lib.delete(cid) is True
    assert not lib.headers() and not lib.dir(cid).exists()
    copia = next((paths.sub("backups") / "personajes-borrados").glob(f"{cid}-*"))
    assert (copia / "character.json").exists() and list((copia / "refs" / "images").iterdir())
    lib.close()


def test_un_personaje_parecido_reusa_la_base_y_uno_de_otro_cuerpo_no(kernel_home):
    from kernel_ai.character import kinship

    lib = Library()
    a_id, b_id, c_id = (nuevo(lib, n) for n in ("Caballera", "Escudero", "Cabezón"))
    ficha = dict(hat="none", size=400)
    lib.add_image(a_id, hero("idle", outfit="armor", hair="long", **ficha))
    lib.add_image(b_id, hero("idle", outfit="tunic", hair="short", seed=8, **ficha))
    lib.add_image(c_id, hero("idle", outfit="tunic", hair="short", head_ratio=0.45, **ficha))
    auto = lib.analysis(a_id, 1, 640)
    h, w = auto.mask.shape
    x, y = auto.joints["elbow_L"]
    lib.set_overrides(a_id, 1, joints={"elbow_L": [x / w - 0.02, y / h]})            # la persona corrige un codo
    a = lib.analysis(a_id, 1, 640)
    lib.modify(a_id, lambda m: m["learned"].update(base=kinship.describe({1: a}, 1)))

    b = lib.analysis(b_id, 1, 640)
    found = kinship.find(lib, b_id, b)
    assert found and found["id"] == a_id and found["score"] <= kinship.LIMIT
    moved, used = kinship.transfer(b, found["fixes"])
    assert used == ["elbow_L"] and moved.joints_source["elbow_L"] == "base"
    assert moved.joints["elbow_L"][0] < b.joints["elbow_L"][0] and moved.joints["neck"] == b.joints["neck"]
    assert moved.puppet.part("forearm_L") is not None
    assert kinship.find(lib, c_id, lib.analysis(c_id, 1, 640)) is None               # otro cuerpo: desde cero
    lib.set_overrides(b_id, 1, joints={"elbow_L": [b.joints["elbow_L"][0] / w, y / h]})
    mine = lib.analysis(b_id, 1, 640)
    assert kinship.transfer(mine, found["fixes"])[1] == []                            # lo que corregiste en este manda
    lib.close()


def test_el_grosor_prestado_cambia_el_3d_y_no_pisa_tu_vista_de_costado(kernel_home):
    from kernel_ai.character import mesh3d

    lib = Library()
    cid = nuevo(lib)
    lib.add_image(cid, hero("idle", size=400, outfit="armor", hat="none"))
    a = lib.analysis(cid, 1, 640)
    plain = mesh3d.build(a.puppet)
    thick = mesh3d.build(a.puppet, profile=[0.3] * 64)
    torso = lambda m: max(float(np.abs(p.verts[:, 2]).max()) for p in m.parts if p.name == "torso")  # noqa: E731
    assert torso(thick) > torso(plain) * 1.2 and "grosor tomado de un personaje parecido" in thick.notes
    own = mesh3d.build(a.puppet, side=a, profile=[0.3] * 64)
    assert "profundidad medida en tu vista de costado" in own.notes and torso(own) != torso(thick)
    lib.close()


def test_entrenar_un_parecido_en_3d_usa_la_base_y_lo_cuenta(kernel_home):
    lib = Library()
    a_id, b_id = nuevo(lib, "Caballera"), nuevo(lib, "Escudero")
    ficha = dict(hat="none", size=360, hair="long")
    lib.add_image(a_id, hero("idle", outfit="armor", **ficha))
    lib.add_image(a_id, hero("wave", outfit="armor", **ficha))
    lib.set_overrides(a_id, 2, view="side")                                          # la segunda foto es su vista de costado
    lib.add_image(b_id, hero("idle", outfit="tunic", seed=8, **ficha))
    quick = {"quality": "rapida", "budget": 5, "order": {"type": "3d2d"}}
    first = trainer.train(lib, a_id, quick)
    assert "base" not in first and lib.get(a_id)["learned"]["base"]["side"]
    second = trainer.train(lib, b_id, quick)
    assert second["base"]["id"] == a_id and second["base"]["reused"] == ["el grosor medido en su vista de costado"], second.get("base")
    lent, got = np.array(lib.get(a_id)["learned"]["base"]["side"]), np.array(lib.get(b_id)["learned"]["shared"]["side"])
    assert lent.max() > 0 and np.all(np.abs(got - lent) <= 0.151 * lent + 1e-4)              # el grosor prestado, ajustado al volumen
    lib.close()


def test_el_titere_en_reposo_es_tu_imagen_y_los_brazos_no_se_llevan_el_pelo(kernel_home):
    from kernel_ai.character import puppet as puppet_mod

    lib = Library()
    cid = nuevo(lib)
    lib.add_image(cid, hero("idle", size=720, outfit="armor", hat="none", hair="long"))
    a = lib.analysis(cid, 1, 1024)
    pup = puppet_mod.build(a.rgb, a.mask, a.joints, a.net_face)

    def rotos(parts):
        lienzo = Image.new("RGBA", (pup.width, pup.height), (246, 246, 246, 255))
        for part in sorted(parts, key=lambda x: x.z):
            lienzo.alpha_composite(part.image, (int(part.origin[0]), int(part.origin[1])))
        d = np.abs(np.asarray(lienzo.convert("RGB"), np.float32) / 255 - a.rgb).max(-1)
        return int((d[ndi.binary_erosion(a.mask > 0.99, iterations=2)] > 40 / 255).sum())

    assert rotos(pup.parts) == 0                                                     # en reposo, las piezas juntas son tu imagen
    assert rotos([x for x in pup.parts if x.name != "head"]) > 1000                  # control: sin la cabeza se nota
    for name in ("upperarm_L", "upperarm_R"):
        rgba = np.asarray(pup.part(name).image, np.float32) / 255
        px = rgba[rgba[..., 3] > 0.5][:, :3]
        pelo = (px[:, 0] > px[:, 2] * 1.4) & (px.max(axis=1) < 0.5)                  # castaño oscuro
        assert pelo.mean() < 0.05, (name, float(pelo.mean()))
    lib.close()


def test_la_limpieza_del_fondo_borra_manchas_sin_rayar_una_sombra():
    from kernel_ai.character import reconstruct as recon

    h, w = 900, 900
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    target = np.full((h, w, 3), 0.96, np.float32)
    shadow = np.exp(-(((xx - 450) / 180) ** 2 + ((yy - 720) / 60) ** 2))[..., None]       # sombra suave
    target -= 0.2 * shadow
    fg = np.zeros((h, w), bool)
    fg[180:480, 330:570] = True
    cv = recon.RecordingCanvas(w, h, (1.0, 1.0, 1.0), seed=0)
    cv.img[:] = target
    cv.img[40:70, 30:60] -= 0.012                                                        # mancha tenue en el fondo liso
    cv.img[692:700, 420:480] += 0.02                                                     # y otra dentro de la sombra
    before = cv.img.copy()
    recon._clean_background(cv, target, fg, w)
    assert np.abs(cv.img[45:65, 35:55] - target[45:65, 35:55]).max() < 0.004 < np.abs(before[45:65, 35:55] - target[45:65, 35:55]).max()
    zone = shadow[..., 0] > 0.15                                                         # la sombra no se empareja (no salen franjas)
    peor, antes = float(np.abs(cv.img - target)[zone].max()), float(np.abs(before - target)[zone].max())
    assert peor <= antes + 0.004, (peor, antes)


# ───────────────────────────────────────────────────────────── entrenar
def test_entrenar_rehace_la_imagen_arma_otra_pose_y_una_animacion(kernel_home):
    lib = Library()
    cid = nuevo(lib)
    lib.add_image(cid, hero("idle"))
    steps = []
    run = trainer.train(lib, cid, {"quality": "rapida", "budget": 5}, progress=lambda f, m: steps.append((f, m)))
    assert [s["key"] for s in run["sections"]] == ["recon", "pose", "anim"]
    fracs = [f for f, _m in steps]
    assert fracs == sorted(fracs) and fracs[-1] == 1.0
    folder = lib.run_dir(cid, run["id"])
    recon, pose, anim = run["sections"]
    assert recon["metrics"]["pct"] >= 80, recon["metrics"]
    a = np.asarray(Image.open(folder / "original.png").convert("RGB"), np.float32) / 255
    b = np.asarray(Image.open(folder / recon["image"]).convert("RGB"), np.float32) / 255
    assert float(np.abs(a - b).mean()) < 0.06                        # es tu imagen
    c = Image.open(folder / pose["image"]).convert("RGB")
    assert np.abs(np.asarray(c.resize((a.shape[1], a.shape[0])), np.float32) / 255 - a).mean() > 0.02      # otra pose, no la misma
    with Image.open(folder / anim["image"]) as im:
        assert im.n_frames >= 12
    assert len(recon["steps"]) >= 3 and all((folder / st["image"]).is_file() for st in recon["steps"] if st.get("image"))
    assert recon["total_strokes"] > 100 and (folder / recon["strokes"]).stat().st_size > 1000      # cada pincelada, para «Procedimiento»
    assert recon["frames"] and all((folder / fr["image"]).is_file() for fr in recon["frames"])
    meta = lib.get(cid)
    assert meta["learned"]["refs"] == [1] and meta["runs"][-1]["pct"] == recon["metrics"]["pct"]
    assert lib.header(meta)["last_run"]["id"] == run["id"]
    # agregar otra foto y reentrenar: aprende de la nueva (la otra pose) sin perder la anterior
    lib.add_image(cid, hero("wave"))
    again = trainer.train(lib, cid, {"quality": "rapida", "budget": 5})
    assert again["refs"] == [1, 2] and again["new_refs"] == [2] and again["learned_poses"] == 1
    meta = lib.get(cid)
    assert meta["learned"]["refs"] == [1, 2] and [r["id"] for r in meta["runs"]] == [run["id"], again["id"]]


def test_un_escenario_se_rehace_en_3d_y_exporta_el_glb(kernel_home):
    lib = Library()
    cid = nuevo(lib, "Valle", kind="environment")
    lib.add_image(cid, landscape())
    run = trainer.train(lib, cid, {"quality": "rapida", "budget": 5})
    assert run["type"] == "environment" and [s["key"] for s in run["sections"]] == ["recon", "model", "pose", "anim"]
    folder = lib.run_dir(cid, run["id"])
    recon, model = run["sections"][0], run["sections"][1]
    assert recon["metrics"]["pct"] >= 75, recon["metrics"]
    data = (folder / model["model"]).read_bytes()
    magic, version, length = struct.unpack("<4sII", data[:12])
    assert magic == b"glTF" and version == 2 and length == len(data)
    env = lib.get(cid)["learned"]
    assert env and (folder / run["sections"][3]["image"]).is_file()


@pytest.mark.skipif(not CON_REDES, reason="la detección automática de escenarios usa las redes de visión")
def test_una_imagen_sin_protagonista_se_reconoce_como_escenario(kernel_home):
    lib = Library()
    cid = nuevo(lib, "Paisaje")
    lib.add_image(cid, landscape())
    from kernel_ai.character import seeing
    assert seeing.see(lib, cid, 1, 640).kind == "environment"            # la decisión que usan «Obra nueva» y el entrenamiento (forma de la figura + red de poses)


# ───────────────────────────────────────────────────────────── API
@pytest.fixture
def srv():
    r = Running()
    yield r
    r.stop()


@pytest.fixture
def api(srv):
    return Client(srv.port)


def test_api_crear_subir_corregir_entrenar_y_ver(api, kernel_home, caplog):
    st, _, c = api.post("/api/characters", {"name": "Maniquí"})
    assert st == 201 and c["n_refs"] == 0 and c["id"].startswith("c_")
    cid = c["id"]
    st, _, r = api.req("POST", f"/api/characters/{cid}/images", body=hero("idle"), headers={"X-Filename": quote("héroe.png")})
    assert st == 201 and r["seq"] == 1 and r["count"] == 1
    st, _, r = api.req("POST", f"/api/characters/{cid}/images", body=b"esto no es una imagen", headers={"X-Filename": "x.png"})
    assert st == 400
    st, h, data = api.get(f"/api/characters/{cid}/images/1?side=96", raw=True)
    assert st == 200 and h["content-type"] == "image/png" and max(Image.open(io.BytesIO(data)).size) == 96
    st, _, a = api.get(f"/api/characters/{cid}/images/1/analysis")
    assert st == 200 and a["view"] == "front" and 0 < a["joints"]["neck"][1] < 1
    st, h, mask = api.get(f"/api/characters/{cid}/images/1/mask", raw=True)
    assert st == 200 and Image.open(io.BytesIO(mask)).mode == "L"
    st, _, o = api.req("PUT", f"/api/characters/{cid}/images/1/corrections", json_body={"view": "side"})
    assert st == 200 and o["view"] == "side"
    st, _, _o = api.req("PUT", f"/api/characters/{cid}/images/1/corrections", json_body={"reset": True})
    assert st == 200
    st, _, parsed = api.post("/api/orders", {"text": "en 3d, brazo izquierdo de metal, mojado"})
    assert st == 200 and parsed["type"] and parsed["materials"] and parsed["states"]
    st, _, job = api.post("/api/jobs", {"kind": "train_character", "params": {"character": cid, "quality": "rapida", "budget": 5, "mode": "estudio"}})
    assert st == 202
    job = api.wait_job(job["id"])
    assert job["status"] == "done", job
    res = job["result"]
    assert res["character"] == cid and res["pct"] >= 80
    st, _, d = api.get(f"/api/characters/{cid}")
    assert st == 200 and d["images"][0]["trained"] and d["runs"][0]["id"] == res["run"] and d["learned"]["style"]
    st, _, run = api.get(f"/api/characters/{cid}/runs/{res['run']}")
    assert st == 200 and run["id"] == res["run"]
    recon = run["sections"][0]
    st, h, img = api.get(f"/api/characters/{cid}/runs/{res['run']}/files/{recon['image']}", raw=True)
    assert st == 200 and h["content-type"] == "image/png" and img[:4] == b"\x89PNG"
    st, h, _log = api.get(f"/api/characters/{cid}/runs/{res['run']}/files/{recon['strokes']}", raw=True)
    assert st == 200 and "attachment" in h["content-disposition"]
    for bad in ("..%2F..%2Fcharacter.json", "../../character.json", "%2Fetc%2Fpasswd", "run.py"):
        st, _, _b = api.get(f"/api/characters/{cid}/runs/{res['run']}/files/{bad}", raw=True)
        assert st in (400, 404), bad
    st, _, _b = api.get("/api/characters/..%2F..%2Fsettings.json")
    assert st in (400, 404)
    st, _, up = api.req("PUT", f"/api/characters/{cid}", json_body={"name": "Maniquí azul", "type": "3d2d"})
    assert st == 200 and up["name"] == "Maniquí azul" and up["type"] == "3d2d"
    st, _, _r = api.req("POST", f"/api/characters/{cid}/images", body=hero("wave"), csrf=False)
    assert st == 403
    st, _, r = api.req("DELETE", f"/api/characters/{cid}/images/1")
    assert st == 200 and r["removed"]
    st, _, r = api.req("DELETE", f"/api/characters/{cid}")
    assert st == 200 and r["removed"], r
    avisos = [x.getMessage() for x in caplog.records if "plan B" in x.getMessage()]
    assert not avisos, avisos                                          # la carpeta se movió entera (en Windows: nada quedó abierto)
    st, _, lst = api.get("/api/characters")
    assert st == 200 and lst["characters"] == []


def test_un_trabajo_de_entrenar_con_parametros_raros_falla_con_mensaje(api):
    st, _, c = api.post("/api/characters", {"name": "Vacío"})
    cid = c["id"]
    for params, texto in ((({"character": cid}), "agregá"), ({"character": "c_nada0000"}, "no existe"), ({"character": cid, "quality": "ultra"}, "quality"),
                          ({"character": cid, "mode": "magia"}, "mode"), ({"character": cid, "mode": "estudio"}, "agregá"), ({}, "falta")):
        st, _, job = api.post("/api/jobs", {"kind": "train_character", "params": params})
        assert st == 202
        job = api.wait_job(job["id"])
        assert job["status"] == "failed" and texto in job["error"].lower(), job


def test_api_obra_nueva_dibuja_desde_la_ficha_y_entrega_informe(api, kernel_home):
    """El modo normal: el dibujo sale de una ficha (sin pasarle la imagen al generador), con procedimiento, animación, variantes e informe; sin «% de parecido»."""
    st, _, c = api.post("/api/characters", {"name": "Héroe"})
    cid = c["id"]
    st, _, r = api.req("POST", f"/api/characters/{cid}/images", body=hero("idle"), headers={"X-Filename": "heroe.png"})
    assert st == 201
    st, _, prev = api.post("/api/orders", {"text": "que corra, con ropa azul", "mode": "obra"})
    assert st == 200 and prev["mode"] in ("mismo", "cambios") and prev["action"] == "run" and prev["understood"], prev
    st, _, job = api.post("/api/jobs", {"kind": "train_character", "params": {"character": cid, "quality": "rapida", "text": "que corra, con ropa azul"}})
    assert st == 202
    job = api.wait_job(job["id"], timeout=600)
    assert job["status"] == "done", job
    res = job["result"]
    assert res["type"] == "obra" and res["mode"] == "cambios" and res["pct"] is None and res["character"] == cid, res
    st, _, run = api.get(f"/api/characters/{cid}/runs/{res['run']}")
    assert st == 200 and run["type"] == "obra" and isinstance(run["pixel"], bool), run
    keys = [x["key"] for x in run["sections"]]
    for k in ("see", "style", "plan", "obra", "anim", "edit", "report"):          # «cambios»: la edición pedida reemplaza a las variantes
        assert k in keys, keys
    assert not any(x.get("metrics", {}).get("pct") for x in run["sections"]), "la obra nueva no se mide por parecido con tu imagen"
    obra = next(x for x in run["sections"] if x["key"] == "obra")
    st, h, img = api.get(f"/api/characters/{cid}/runs/{res['run']}/files/{obra['image']}", raw=True)
    assert st == 200 and img[:4] == b"\x89PNG"
    st, h, strokes = api.get(f"/api/characters/{cid}/runs/{res['run']}/files/{obra['strokes']}", raw=True)
    assert st == 200 and len(strokes) > 1000
    st, h, rep = api.get(f"/api/characters/{cid}/runs/{res['run']}/files/report.json", raw=True)
    informe = json.loads(rep)
    assert st == 200 and any("no recibió ninguna imagen" in x for x in informe["lines"]), informe
    st, _, d = api.get(f"/api/characters/{cid}")
    assert d["runs"][0]["id"] == res["run"] and d["runs"][0]["cover"] == "obra.png" and d["runs"][0]["pct"] is None
    # corrección «esto sí es del personaje»: solo piezas que Kernel dejó afuera, con un tamaño de trabajo conocido
    for body, texto in (({"include_excluded": 99}, "ya no está excluida"), ({"include_excluded": 0}, "número de la pieza"), ({"include_excluded": True}, "número de la pieza"),
                        ({"include_excluded": 1, "side": 7}, "tamaño de trabajo"), ({"include_excluded": 1, "side": True}, "tamaño de trabajo")):
        st, _, e = api.req("PUT", f"/api/characters/{cid}/images/1/corrections", json_body=body)
        assert st == 400 and texto in json.dumps(e, ensure_ascii=False), (body, st, e)


# ───────────────────────────────────────────────────────────── MCP y respaldo
def test_mcp_crea_el_personaje_agrega_imagenes_y_entiende_pedidos(kernel_home, tmp_path):
    from kernel_ai.mcp import server as mcp

    f = tmp_path / "heroe.png"
    f.write_bytes(hero("idle"))
    c = mcp.Ctx()
    try:
        def call(name, args=None):
            r = mcp.call_tool(c, name, args or {})
            assert not r["isError"], r
            return json.loads(r["content"][0]["text"])

        ficha = call("kernel_character_create", {"name": "Del MCP"})
        assert call("kernel_character_add_image", {"character": ficha["id"], "path": str(f)})["seq"] == 1
        assert call("kernel_character", {"character": ficha["id"]})["images"][0]["width"] == 320
        assert [x["id"] for x in call("kernel_characters")["characters"]] == [ficha["id"]]
        parsed = call("kernel_parse_order", {"text": "escenario de noche con lluvia"})
        assert parsed["kind"] == "environment" and parsed["time"] and parsed["weather"]
        assert mcp.call_tool(c, "kernel_character", {"character": "../x"})["isError"]
    finally:
        c.close()


def test_el_respaldo_incluye_los_personajes_aunque_la_base_este_abierta(kernel_home, tmp_path):
    from kernel_ai.cli import make_backup

    lib = Library()
    cid = nuevo(lib)
    lib.add_image(cid, hero("idle"))                          # la base queda abierta, con lo último todavía en el archivo -wal
    lib.analysis(cid, 1, 640)
    z = make_backup(tmp_path / "copia.zip")
    with zipfile.ZipFile(z) as zf:
        names = zf.namelist()
        assert f"characters/{cid}/character.json" in names
        assert any(n.startswith(f"characters/{cid}/refs/images/") for n in names)
        assert not any("/cache/" in n for n in names)
        db = tmp_path / "refs.sqlite"
        db.write_bytes(zf.read(f"characters/{cid}/refs/dataset.sqlite"))
    con = sqlite3.connect(db)
    try:
        assert con.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 1
    finally:
        con.close()
    lib.close()


def test_api_replica_de_una_imagen_de_pixel_art_con_su_verificacion(api, kernel_home):
    """Trabajo «replica»: la vaquera (arte de píxeles) → polígonos, comparación, etapas y medidas; se pueden pedir por la API."""
    from pathlib import Path
    ref = (Path(__file__).parent / "fixtures" / "refs_usuario" / "img1_pixel_vaquera.jpg").read_bytes()
    st, _, c = api.post("/api/characters", {"name": "Vaquera"})
    cid = c["id"]
    st, _, r = api.req("POST", f"/api/characters/{cid}/images", body=ref, headers={"X-Filename": "vaquera.jpg"})
    assert st == 201, r
    seq = r["seq"] if "seq" in r else 1
    st, _, info = api.get(f"/api/characters/{cid}/images/{seq}/replica")
    assert st == 200 and info == {"done": False}
    st, _, j = api.post("/api/jobs", {"kind": "replica", "params": {"character": cid, "seq": seq}})
    assert st in (200, 201, 202), j
    job = api.wait_job(j["id"], timeout=600)
    assert job["status"] == "done", job
    assert job["result"]["kind"] == "pixel" and job["result"]["all_gates"] is True
    st, _, info = api.get(f"/api/characters/{cid}/images/{seq}/replica")
    assert info["done"] and info["all_gates"] and "replica_comparacion.png" in info["files"] and info["verify"]["ok"]
    st, h, png = api.get(f"/api/characters/{cid}/images/{seq}/replica/replica_comparacion.png", raw=True)
    assert st == 200 and png[:4] == b"\x89PNG"
    st, _, e = api.get(f"/api/characters/{cid}/images/{seq}/replica/../../../etc/passwd")
    assert st in (400, 404)
    st, _, e = api.get(f"/api/characters/{cid}/images/{seq}/replica/otra_cosa.png")
    assert st in (400, 404)
    st, _, j = api.post("/api/jobs", {"kind": "replica", "params": {"character": cid}})
    assert st in (400, 422) or api.wait_job(j["id"])["status"] == "failed"


def test_api_replica_extra_poses_personaje_nuevo_y_3d(api, kernel_home):
    """Trabajo «replica_extra»: con la réplica de la vaquera, sus poses, el personaje nuevo (con sus guardas) y el 3D por capas; y se rechaza lo que no calza."""
    from pathlib import Path
    refs = Path(__file__).parent / "fixtures" / "refs_usuario"
    st, _, c = api.post("/api/characters", {"name": "Vaquera"})
    cid = c["id"]
    st, _, r = api.req("POST", f"/api/characters/{cid}/images", body=(refs / "img1_pixel_vaquera.jpg").read_bytes(), headers={"X-Filename": "vaquera.jpg"})
    seq = r.get("seq", 1)
    st, _, j = api.post("/api/jobs", {"kind": "replica_extra", "params": {"character": cid, "seq": seq, "modo": "poses"}})      # sin réplica previa: tiene que fallar
    assert api.wait_job(j["id"], timeout=120)["status"] == "failed"
    st, _, j = api.post("/api/jobs", {"kind": "replica", "params": {"character": cid, "seq": seq}})
    assert api.wait_job(j["id"], timeout=600)["status"] == "done"
    for modo in ("poses", "nuevo", "solido"):
        st, _, j = api.post("/api/jobs", {"kind": "replica_extra", "params": {"character": cid, "seq": seq, "modo": modo}})
        job = api.wait_job(j["id"], timeout=900)
        assert job["status"] == "done" and job["result"]["hecho"] is True, (modo, job)
    st, _, info = api.get(f"/api/characters/{cid}/images/{seq}/replica")
    assert info["poses"]["pose_cero_identica"] is True and info["nuevo"]["ok"] is True and info["solido"]["iou_frente_vs_2d"] > 0.98 and info["solido"]["texturas_incompletas"] == []
    for f, mime in (("replica_poses.png", b"\x89PNG"), ("nuevo_comparacion.png", b"\x89PNG"), ("solido_vistas.png", b"\x89PNG"), ("solido.glb", b"glTF")):
        st, _, body = api.get(f"/api/characters/{cid}/images/{seq}/replica/{f}", raw=True)
        assert st == 200 and body[:4] == mime, f
    st, _, j = api.post("/api/jobs", {"kind": "replica_extra", "params": {"character": cid, "seq": seq, "modo": "otro"}})
    assert st in (400, 422) or api.wait_job(j["id"])["status"] == "failed"


def test_personaje_nuevo_con_un_cuerpo_que_el_armario_de_la_vaquera_no_calza(tmp_path, monkeypatch):
    """El armario de la vaquera está dibujado para SU cuerpo: con el soldado (otras proporciones) la app ya no dibuja mal ni se rinde, prueba el armario por filas (hitos medidos de su cuerpo) con sus compuertas y su sello.
    Si TAMPOCO se puede, dice por qué las dos veces (el de la vaquera y el de filas) y no deja una comparación a medias."""
    from pathlib import Path

    from kernel_ai.style import resultado2, resultado2_filas
    soldado = Path(__file__).parent / "fixtures" / "refs_usuario" / "img3_pixel_soldado_logo.jpg"
    r = resultado2.vestir_imagen(soldado, tmp_path / "o", tmp_path / "t")
    assert r["hecho"] is True and r["ok"] is True and r["armario"].startswith("por filas") and "proporciones" in r["ruta"] and "armario por filas" in r["ruta"]
    assert (tmp_path / "o" / "nuevo_comparacion.png").read_bytes()[:4] == b"\x89PNG" and (tmp_path / "o" / "nuevo_medidas.json").is_file()
    monkeypatch.setattr(resultado2_filas, "no_se_puede_vestir", lambda a: "motivo de prueba: no hay cuerpo que vestir")                 # control: si el de filas tampoco puede, se dice y no se dibuja
    r2 = resultado2.vestir_imagen(soldado, tmp_path / "o2", tmp_path / "t2")
    assert r2["hecho"] is False and "proporciones" in r2["motivo"] and "motivo de prueba" in r2["motivo"] and not (tmp_path / "o2" / "nuevo_comparacion.png").exists()


def test_api_estilos_medidos_dicen_que_hace_icónico_a_cada_uno(api, kernel_home):
    """Dos réplicas pixel de personajes distintos: la galería trae los descriptores de cada una y, contra la otra, los que más la separan; con una sola dice que no hay contra qué comparar."""
    from pathlib import Path
    refs = Path(__file__).parent / "fixtures" / "refs_usuario"
    st, _, g = api.get("/api/styles/measured")
    assert st == 200 and g["estilos"] == [] and g["nota"]
    for nombre, f in (("Vaquera", "img1_pixel_vaquera.jpg"), ("Soldado", "img3_pixel_soldado_logo.jpg")):
        st, _, c = api.post("/api/characters", {"name": nombre})
        st, _, r = api.req("POST", f"/api/characters/{c['id']}/images", body=(refs / f).read_bytes(), headers={"X-Filename": f})
        st, _, j = api.post("/api/jobs", {"kind": "replica", "params": {"character": c["id"], "seq": r.get("seq", 1)}})
        assert api.wait_job(j["id"], timeout=600)["status"] == "done"
        if nombre == "Vaquera":
            st, _, g = api.get("/api/styles/measured")
            assert len(g["estilos"]) == 1 and g["estilos"][0]["iconico"] == [] and g["nota"]
    st, _, g = api.get("/api/styles/measured")
    assert [e["name"] for e in g["estilos"]] == sorted(e["name"] for e in g["estilos"]) or len(g["estilos"]) == 2
    for e in g["estilos"]:
        assert e["tipo"] == "pixel" and "largo_de_rampa" in e["descriptores"] and len(e["iconico"]) == 4 and e["iconico"][0]["separacion"] >= e["iconico"][-1]["separacion"] > 0
    assert g["nota"] is None


def _replica_con_investigador(api, nombre, investigador, monkeypatch, por_nombre=False):
    from pathlib import Path
    from kernel_ai.research import investigate
    monkeypatch.setattr(investigate, "investigate", investigador)
    ref = (Path(__file__).parent / "fixtures" / "refs_usuario" / "img1_pixel_vaquera.jpg").read_bytes()
    st, _, c = api.post("/api/characters", {"name": nombre})
    st, _, r = api.req("POST", f"/api/characters/{c['id']}/images", body=ref, headers={"X-Filename": "v.jpg"})
    seq = r.get("seq", 1)
    st, _, j = api.post("/api/jobs", {"kind": "replica", "params": {"character": c["id"], "seq": seq, "por_nombre": por_nombre}})
    job = api.wait_job(j["id"], timeout=600)
    st, _, info = api.get(f"/api/characters/{c['id']}/images/{seq}/replica")
    return job, info


def test_la_replica_investiga_y_lo_muestra(api, kernel_home, monkeypatch):
    """(a) Con un investigador simulado, la corrida deja la sección «investigar» (fuentes, hallazgos, licencia y autoría) en las medidas y en el resumen; las consultas salen de lo medido, no del nombre."""
    vistas = {}

    def falso(home, queries, **kw):
        vistas["q"] = [q["q"] for q in queries]
        vistas["palette"] = kw.get("own_palette")
        return {"status": "ok", "queries": queries, "sources": [{"source": "wikimedia", "label": "Wikimedia", "found": 1, "error": ""}], "n_findings": 1, "pixels_saved": False,
                "findings": [{"title": "Hoja de modelo", "creator": "Alguien", "license": "CC0", "page_url": "https://commons.wikimedia.org/x"}], "lines": ["Wikimedia: 1 hallazgo (CC0, Alguien)"]}
    job, info = _replica_con_investigador(api, "Vaquera Secreta", falso, monkeypatch)
    assert job["status"] == "done" and job["result"]["research"] == "ok", job
    assert info["investigar"]["n_findings"] == 1 and info["investigar"]["findings"][0]["license"] == "CC0" and info["investigar"]["por_nombre"] is False
    assert "pixel art" in " ".join(vistas["q"]) and not any("secreta" in q.lower() for q in vistas["q"])      # el nombre no salió sin permiso


def test_la_replica_termina_y_lo_dice_si_investigar_falla(api, kernel_home, monkeypatch):
    """(b) Si el investigador lanza una excepción, la réplica igual termina con todas sus puertas y la sección dice que falló (y de qué tipo)."""
    def roto(home, queries, **kw):
        raise OSError("sin red")
    job, info = _replica_con_investigador(api, "Vaquera", roto, monkeypatch)
    assert job["status"] == "done" and job["result"]["all_gates"] is True and job["result"]["research"] == "error", (job.get("error"), job.get("message"))
    assert info["investigar"]["status"] == "error" and "OSError" in info["investigar"]["lines"][0] and info["done"]


def test_control_negativo_sin_research_en_el_resumen_la_prueba_falla(api, kernel_home, monkeypatch):
    """(c) Control negativo: si la réplica no investigara (investigar devuelve nada), la comprobación del punto (a) tiene que fallar: una prueba que no puede fallar no prueba nada."""
    from kernel_ai.character import replica_research
    monkeypatch.setattr(replica_research, "investigar", lambda *a, **k: {"status": "omitida", "lines": [], "n_findings": 0})
    job, info = _replica_con_investigador(api, "Vaquera", lambda *a, **k: {}, monkeypatch)
    with pytest.raises(AssertionError):
        assert job["result"]["research"] == "ok" and info["investigar"]["n_findings"] == 1
