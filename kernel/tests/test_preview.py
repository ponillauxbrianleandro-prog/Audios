"""Vista previa del juego dibujada con el motor (tools/game_preview.py): cámaras calculadas del propio volcado, hoja de contacto y, con las herramientas reales, de punta a punta."""
import importlib.util
import math
import os
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from kernel_ai.game import rojo
from kernel_ai.game.spec import GameSpec

TOOL = Path(__file__).resolve().parents[1] / "tools" / "game_preview.py"
_spec = importlib.util.spec_from_file_location("game_preview", TOOL)
GP = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(GP)


COPA = 28.0                                                                                              # lo más alto que Kernel pone sobre una isla (árboles, cristales)


def _circulo(x, z, r, y=0.0, n=96):
    return [(x + r * math.cos(2 * math.pi * i / n), y, z + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def _extremos(d):
    """Todo lo que tiene que verse del mundo, muestreado mucho más fino que el código: el borde de la isla central y de cada isla (círculos de 96 puntos), lo más alto que
    hay sobre ellas (árboles, cristales, hasta cerca del borde) y el farol."""
    out = _circulo(0.0, 0.0, 35.0) + [(0.0, 26.0, 0.0)]                # la isla central mide 30 de radio; el borde de la vista le da 5 de aire
    for z in d["zones"].values():
        out += _circulo(z["x"], z["z"], z["radius"]) + _circulo(z["x"], z["z"], z["radius"] * 0.8, COPA) + [(z["x"], COPA, z["z"])]
    return out


LAYOUTS = {
    "cuadrado": {"meadow": (106.0, 106.0, 50.0), "caves": (-106.0, 106.0, 50.0), "peaks": (-106.0, -106.0, 50.0), "isles": (106.0, -106.0, 50.0)},
    "todo_al_fondo": {"a": (-170.0, -230.0, 40.0), "b": (0.0, -260.0, 62.0), "c": (170.0, -230.0, 40.0)},       # asimétrico: lo que limita el encuadre es lo lejano, no lo cercano
    "todo_adelante": {"a": (-60.0, 150.0, 45.0), "b": (60.0, 190.0, 45.0)},
    "una_isla_lejana": {"solo": (0.0, -420.0, 80.0)},                                                                  # ancho chico y fondo enorme: manda el alto del cuadro
    "ancho": {"l": (-420.0, 0.0, 50.0), "r": (420.0, 0.0, 50.0)},                                                      # fondo chico y ancho enorme: manda el ancho del cuadro
    "gigantes": {"l": (-200.0, 80.0, 180.0), "r": (200.0, 80.0, 180.0)},                                                # islas enormes: la perspectiva ensancha mucho el borde cercano
    "isla_chica": {"a": (40.0, 0.0, 45.0)},                                                                            # mundo chico: acá mandan las copas de los árboles
    "sin_zonas": {},                                                                                                 # solo la isla central
}


def _dump(gallery=True, layout="cuadrado", rows=1):
    zones = {z: {"id": z, "x": x, "z": zz, "radius": r} for z, (x, zz, r) in LAYOUTS[layout].items()}
    parts = [{"p": "World.Hub.Ground", "s": "Cylinder", "m": "Grass", "z": [2, 60, 60], "t": [0, -1, 0], "r": [1, 0, 0, 0, 1, 0, 0, 0, 1], "c": [200, 200, 100], "a": 0}]
    if gallery:
        for i in range(8 * rows):
            parts.append({"p": f"Gallery.w{i}.Body", "s": "Ball", "m": "SmoothPlastic", "z": [1, 1, 1], "t": [-700 + (i % 8) * 6, 3, -700 + (i // 8) * 7], "r": [1, 0, 0, 0, 1, 0, 0, 0, 1], "c": [255, 0, 0], "a": 0})
        for i in range(3):
            parts.append({"p": f"GalleryTiers.w.Body{i}", "s": "Ball", "m": "SmoothPlastic", "z": [1, 1, 1], "t": [-700 + i * 6, 3, -760], "r": [1, 0, 0, 0, 1, 0, 0, 0, 1], "c": [255, 0, 0], "a": 0})
    return {"zones": zones, "parts": parts, "lights": [], "lighting": {}, "game": "Prueba"}


def test_las_camaras_miran_cada_zona_desde_el_lado_del_centro():
    d = _dump()
    views = {v["name"]: v for v in GP.views_from_dump(d)}
    assert {"mundo", "hub", "zona_meadow", "zona_caves", "zona_peaks", "zona_isles", "companeros", "niveles"} <= set(views)
    assert views["mundo"]["aspect"] == pytest.approx(16 / 9) and views["companeros"]["aspect"] == 3.0 and views["niveles"]["aspect"] == 2.0, "cada vista elige su formato"
    assert GP.size_for("1600x900", 2.0) == "1600x800" and GP.size_for("640x360", 3.0) == "640x213"
    for zid, z in d["zones"].items():
        v = views[f"zona_{zid}"]
        cx, cz, r = z["x"], z["z"], z["radius"]
        cam, look = v["cam"], v["look"]
        # la cámara está del lado del centro (más cerca del origen que la zona) y mira hacia la zona, no hacia afuera
        assert math.hypot(cam[0], cam[2]) < math.hypot(cx, cz), f"la cámara de {zid} no está del lado del centro"
        assert (look[0] - cam[0]) * cx + (look[2] - cam[2]) * cz > 0, f"la cámara de {zid} mira hacia otro lado"
        assert math.hypot(look[0] - cx, look[2] - cz) < r, f"el punto que mira {zid} cae fuera de la isla"
        assert v["exclude"] == "Gallery" and 20 < v["fov"] < 90 and all(math.isfinite(x) for x in cam + look)
    gal = views["companeros"]
    assert gal["only"] == "Gallery." and gal["look"][0] == pytest.approx(-700 + 21) and gal["cam"][2] > -700   # delante de la fila, mirando a la galería
    assert views["niveles"]["only"] == "GalleryTiers."


def _ndc(view, p, aspect):
    """Proyección en perspectiva como la de Godot (fov vertical, cámara que mira a `look` con +Y arriba): (x, y) en [-1, 1] si el punto entra en el cuadro; None si queda detrás."""
    cam, look = np.array(view["cam"], float), np.array(view["look"], float)
    f = look - cam
    f /= np.linalg.norm(f)
    right = np.cross(f, [0.0, 1.0, 0.0])
    right /= np.linalg.norm(right)
    up = np.cross(right, f)
    v = np.array(p, float) - cam
    depth = float(v @ f)
    if depth <= 0.1:
        return None
    t = math.tan(math.radians(view["fov"]) / 2)
    return float(v @ right) / (depth * t * aspect), float(v @ up) / (depth * t)


@pytest.mark.parametrize("layout", list(LAYOUTS))
@pytest.mark.parametrize("rows", [1, 4, 14])
def test_el_mundo_y_la_galeria_entran_enteros_en_el_cuadro_con_cualquier_formato(layout, rows):
    """Encuadre medido con un proyector propio del test (numpy, no el del código): todo el mundo entra con las islas redondas muestreadas fino."""
    d = _dump(layout=layout, rows=rows)
    for aspect in (16 / 9, 4 / 3, 21 / 9):
        views = {v["name"]: v for v in GP.views_from_dump(d, aspect=aspect)}
        # mundo: la isla central, los cuatro extremos de cada isla (izquierda/derecha/cerca/lejos) y la copa de lo más alto (árboles) están dentro del cuadro de SU formato
        v = views["mundo"]
        aspect_mundo = v["aspect"]
        extremos = _extremos(d)
        for p in extremos:
            n = _ndc(v, p, aspect_mundo)
            # el código promete un borde del 5%: se admite hasta 0,96 por el muestreo más grueso del código (16 puntos por isla contra 96 acá)
            assert n is not None and abs(n[0]) <= 0.96 and abs(n[1]) <= 0.96, f"{layout}, aspecto {aspect:.2f}: algo del mundo se sale del cuadro (o pisa el borde) en {p}: {n}"
        # control: la misma cámara acercada a la mitad sí deja algo afuera (si no, la prueba no distingue un buen encuadre de uno malo)
        cam, look = np.array(v["cam"], float), np.array(v["look"], float)
        cerca = dict(v, cam=tuple(look + (cam - look) * 0.5))
        afuera = [_ndc(cerca, p, aspect_mundo) for p in extremos]
        assert any(n is None or abs(n[0]) > 1.0 or abs(n[1]) > 1.0 for n in afuera), "control: a mitad de distancia tiene que perderse algo"
        # galería: el centro de cada pieza entra con margen, en la imagen apaisada que pide la propia vista
        g = views["companeros"]
        ga = g["aspect"]
        for p in d["parts"]:
            if p["p"].startswith("Gallery."):
                n = _ndc(g, p["t"], ga)
                assert n is not None and abs(n[0]) <= 0.96 and abs(n[1]) <= 0.96, f"la galería se sale del cuadro en {p['t']}: {n}"
                x, y, zz = p["t"]
                for q in ((x, y + 3.0, zz), (x, y - 2.0, zz)):          # orejas arriba, tentáculos abajo
                    n = _ndc(g, q, ga)
                    assert n is not None and abs(n[0]) <= 1.0 and abs(n[1]) <= 1.0, f"lo que sobresale de la pieza en {p['t']} se sale del cuadro: {n}"
        # niveles: tres compañeros en fila (con alas, halos y tentáculos) enteros en su propio formato
        tv = views["niveles"]
        for p in d["parts"]:
            if p["p"].startswith("GalleryTiers."):
                x, y, zz = p["t"]
                for q in ((x - 2.0, y + 3.0, zz), (x + 2.0, y - 2.0, zz)):
                    n = _ndc(tv, q, tv["aspect"])
                    assert n is not None and abs(n[0]) <= 1.0 and abs(n[1]) <= 1.0, f"la fila de niveles se corta en {q}: {n}"
        cerca = dict(g, cam=tuple(np.array(g["look"]) + (np.array(g["cam"]) - np.array(g["look"])) * 0.5))
        assert any((n := _ndc(cerca, p["t"], ga)) is None or abs(n[0]) > 1.0 or abs(n[1]) > 1.0 for p in d["parts"] if p["p"].startswith("Gallery.")), "control: de cerca la galería se corta"


@pytest.mark.parametrize("layout", list(LAYOUTS))
def test_el_mundo_se_mira_desde_el_centro_de_lo_que_hay_y_se_aprovecha_el_cuadro(layout):
    d = _dump(layout=layout, gallery=False)
    v = {v["name"]: v for v in GP.views_from_dump(d)}["mundo"]
    ex = _extremos(d)
    centro = ((min(p[0] for p in ex) + max(p[0] for p in ex)) / 2, -6.0, (min(p[2] for p in ex) + max(p[2] for p in ex)) / 2)
    # a lo ancho: el centro de todo lo que hay (isla central e islas), no el origen; a lo largo: ese centro corrido hacia un lado u otro para centrar en vertical, siempre dentro de lo que hay
    zmin, zmax = min(p[2] for p in ex), max(p[2] for p in ex)
    assert v["look"][0] == pytest.approx(centro[0]) and v["look"][1] == -6.0 and zmin - 1e-6 <= v["look"][2] <= zmax + 1e-6, f"{layout}: el mundo se mira desde {v['look']}, no desde el centro {centro}"
    # se aprovecha el cuadro: lo que más se acerca al borde está casi tocándolo (si no, la imagen desperdicia espacio)
    ns = [_ndc(v, p, v["aspect"]) for p in ex]
    assert max(max(abs(n[0]), abs(n[1])) for n in ns) >= 0.9, f"{layout}: el mundo queda chico en el cuadro"
    # y queda centrado en vertical (en una vista aérea, centrando en el suelo, sobraba cielo arriba)
    ys = [n[1] for n in ns]
    assert abs((min(ys) + max(ys)) / 2) <= 0.1, f"{layout}: el contenido queda descentrado en vertical ({(min(ys) + max(ys)) / 2:+.2f})"


def test_la_galeria_se_ve_con_lente_largo_y_las_cuatro_filas_salen_casi_del_mismo_tamano():
    """Con un lente ancho la fila del fondo se ve mucho más chica que la de adelante y los compañeros de una zona no se pueden comparar con los de otra."""
    d = _dump(rows=4)
    g = {v["name"]: v for v in GP.views_from_dump(d)}["companeros"]
    cam, look = np.array(g["cam"], float), np.array(g["look"], float)
    f = (look - cam) / np.linalg.norm(look - cam)
    prof = [float((np.array(p["t"], float) - cam) @ f) for p in d["parts"] if p["p"].startswith("Gallery.")]
    assert max(prof) / min(prof) <= 1.2, f"la fila del fondo se ve {max(prof) / min(prof):.2f} veces más chica que la de adelante"


def test_el_proyector_del_codigo_coincide_con_el_del_test():
    """Dos implementaciones independientes de la misma proyección (una en Python puro, otra con numpy) tienen que dar lo mismo, signo incluido: izquierda es negativo y derecha, positivo."""
    r = np.random.default_rng(3)
    for _ in range(200):
        look = tuple(r.uniform(-300, 300, 3))
        cam = (look[0] + r.uniform(-80, 80), look[1] + r.uniform(30, 200), look[2] + r.uniform(60, 400))
        v = dict(cam=cam, look=look, fov=float(r.uniform(25, 70)))
        p = tuple(np.array(look) + r.uniform(-60, 60, 3))
        a = GP._ndc(cam, look, v["fov"], 1.7, p)
        b = _ndc(v, p, 1.7)
        assert (a is None) == (b is None)
        if a:
            assert a == pytest.approx(b, abs=1e-9)
    v = dict(cam=(0.0, 50.0, 100.0), look=(0.0, 0.0, 0.0), fov=40.0)
    assert GP._ndc(v["cam"], v["look"], 40.0, 1.0, (10.0, 0.0, 0.0))[0] > 0 > GP._ndc(v["cam"], v["look"], 40.0, 1.0, (-10.0, 0.0, 0.0))[0]


def test_sin_galeria_no_se_inventan_vistas_de_companeros():
    nombres = {v["name"] for v in GP.views_from_dump(_dump(gallery=False))}
    assert "companeros" not in nombres and "niveles" not in nombres and "mundo" in nombres


def test_la_hoja_de_contacto_junta_solo_las_vistas_que_salieron(tmp_path):
    d = _dump()
    views = GP.views_from_dump(d)
    shots = {}
    for i, v in enumerate(views):
        if v["name"] == "zona_peaks":
            continue                                           # una vista que falló no tiene que romper la hoja
        p = tmp_path / f"{v['name']}.png"
        Image.new("RGB", (320, round(320 / v["aspect"])), (40 + i * 20, 90, 140)).save(p)
        shots[v["name"]] = p
    out = tmp_path / "hoja.jpg"
    GP.contact_sheet(shots, views, "«Prueba» — vista previa", out)
    im = Image.open(out)
    assert im.width == 1600 and im.height > 700
    assert len(np.unique(np.asarray(im).reshape(-1, 3), axis=0)) > 5


@pytest.mark.slow
def test_vista_previa_de_punta_a_punta_con_lune_y_godot(tmp_path):
    lune, engine = GP.find_lune(), GP.find_engine()
    if not lune or not engine or not (GP.REPO / "engine" / "project-templates" / "partview").is_dir():
        pytest.skip("faltan lune o el motor")
    out_dir = tmp_path / "juego"
    rojo.export_collector(GameSpec(name="Jardín de Luz", seed=7, palette=["#8c8268", "#485949", "#c1e4de"]), out_dir, format=False)
    prev = tmp_path / "prev"
    assert GP.main([str(out_dir), "--out", str(prev), "--size", "640x360", "--only", "mundo,hub,companeros", "--keep-dump"]) == 0
    imgs = {n: np.asarray(Image.open(prev / f"{n}.png").convert("RGB"), np.float32) for n in ("mundo", "hub", "companeros")}
    aspectos = {v["name"]: v["aspect"] for v in GP.views_from_dump(__import__("json").loads((prev / "piezas.json").read_text(encoding="utf-8")), aspect=640 / 360)}
    for n, a in imgs.items():
        assert a.shape == (round(640 / aspectos[n]), 640, 3) and a.std() > 10, f"la vista {n} salió en blanco o con otro formato: {a.shape}"
    chicas = {n: np.asarray(Image.open(prev / f"{n}.png").convert("RGB").resize((160, 90)), np.float32) for n in ("mundo", "hub", "companeros")}   # formatos distintos: se comparan a un mismo tamaño
    assert np.abs(chicas["mundo"] - chicas["hub"]).mean() > 5, "dos cámaras distintas dieron la misma imagen"
    assert np.abs(chicas["hub"] - chicas["companeros"]).mean() > 5, "dos cámaras distintas dieron la misma imagen"
    assert (prev / "hoja_vista_previa.jpg").is_file()
    dump = __import__("json").loads((prev / "piezas.json").read_text(encoding="utf-8"))
    assert len(dump["parts"]) > 300 and dump["game"] == "Jardín de Luz"
