"""Juego 3D y híbrido para Godot generado por Kernel: la isla (world3d), sus comprobaciones geométricas y el proyecto.
Lo rápido corre siempre; construir el arte y verificar con el motor real es lento (`-m slow`) y se salta si no hay Godot."""
import copy
import hashlib
import json
import math
import os
import re
import shutil
from pathlib import Path

import numpy as np
import pytest

from kernel_ai.game import art, godot, godot_project, godot3d, world3d
from kernel_ai.game.spec import GameSpec

import web_boot

PALETTE = ["#e0a85a", "#3b2f55", "#f6ecd0", "#7ab8a0", "#c0553a"]
GODOT = godot.find()


# ───────────────────────────────────────────────────────────── la isla
@pytest.mark.parametrize("index", range(4))
def test_isla_determinista_y_distinta_por_semilla(index):
    a, b = world3d.build_level(7, index), world3d.build_level(7, index)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    assert json.dumps(a, sort_keys=True) != json.dumps(world3d.build_level(8, index), sort_keys=True)
    assert a["index"] == index + 1
    assert len(a["heights"]) == a["res"] ** 2


@pytest.mark.parametrize("seed", range(1, 7))
def test_todas_las_islas_pasan_la_comprobacion_geometrica(seed):
    for i in range(4):
        lvl = world3d.build_level(seed, i)
        assert world3d.check(lvl) == [], (seed, i + 1)
        spec = world3d.DIFFICULTY3D[i]
        st = lvl["stats"]
        assert st["gems"] >= min(2, spec["gems"]) and st["motes"] >= 0.9 * spec["motes"], (seed, i + 1, st)
        assert lvl["goal"]["need"] == world3d.GOAL_NEED and math.ceil(lvl["goal"]["need"] * st["motes"]) < st["motes"], "la baliza pide una fracción de las motas, no todas"
        assert [c["ri"] for c in lvl["checkpoints"]] == sorted(c["ri"] for c in lvl["checkpoints"])


def test_la_dificultad_sube_con_cada_zona():
    medias = {k: [] for k in ("motes", "slimes", "route_m", "extent")}
    for i in range(4):
        sts = [world3d.build_level(s, i)["stats"] for s in range(1, 5)]
        for k in medias:
            medias[k].append(float(np.mean([s[k] for s in sts])))
    for k, v in medias.items():
        assert v == sorted(v) and len(set(v)) == 4, (k, v)


def _water_point(lvl):
    h = world3d.heights_of(lvl)
    j, i = np.unravel_index(int(np.argmin(h)), h.shape)                               # el punto más profundo del mapa
    assert h[j, i] < -0.3, "el mapa de prueba no tiene agua"
    return world3d.pos_of(lvl["res"], int(i), int(j))


def test_las_comprobaciones_geometricas_pueden_fallar():
    """Controles negativos: cada alteración concreta de un nivel sano tiene que producir EL error que le corresponde."""
    base = world3d.build_level(3, 1)
    assert world3d.check(base) == []
    wx, wz = _water_point(base)

    def falla(mutar, buscado):
        lvl = copy.deepcopy(base)
        mutar(lvl)
        errs = world3d.check(lvl)
        assert any(buscado in e for e in errs), (buscado, errs)

    def mota_en_el_agua(lvl):
        lvl["motes"][0] = [wx, wz]

    def arbol_en_la_ruta(lvl):
        a, b = lvl["route"][len(lvl["route"]) // 3], lvl["route"][len(lvl["route"]) // 3 + 1]
        lvl["trees"].append({"x": (a[0] + b[0]) / 2, "z": (a[1] + b[1]) / 2, "r": 2.0, "h": 6.0, "kind": "pine", "y": 1.0, "trunk": 0.6})

    def ruta_por_el_agua(lvl):
        lvl["route"].insert(len(lvl["route"]) // 2, [wx, wz])

    def baliza_movida(lvl):
        lvl["goal"]["x"] += 6.0

    def ruta_pasa_por_la_baliza(lvl):                                                  # la baliza queda a mitad de camino y la ruta sigue y vuelve sobre sus pasos (sin chocar con nada)
        r = lvl["route"]
        m = len(r) // 2
        lvl["route"] = r + [list(p) for p in reversed(r[m:-1])]
        lvl["goal"]["x"], lvl["goal"]["z"] = r[m][0], r[m][1]

    def cristal_en_la_cuesta(lvl):
        h = world3d.heights_of(lvl)
        res = lvl["res"]
        peor = max(((world3d._flat(h, *world3d.pos_of(res, i, j), 1.5), i, j) for j in range(4, res - 4, 2) for i in range(4, res - 4, 2)
                    if h[j, i] > 0.6))
        assert peor[0] > 0.5, "el mapa de prueba no tiene una cuesta lo bastante irregular"
        lvl["gems"][0] = list(world3d.pos_of(res, peor[1], peor[2]))

    def checkpoint_con_indice_roto(lvl):
        lvl["checkpoints"][1]["ri"] = int(lvl["checkpoints"][1]["ri"]) + 3

    def babosa_en_el_agua(lvl):
        lvl["enemies"][0]["cx"], lvl["enemies"][0]["cz"] = wx, wz

    def poco_tiempo(lvl):
        lvl["time_limit"] = 5

    def mota_lejos_de_la_ruta(lvl):                                                    # en tierra firme y sin obstáculos, pero a más de 3 m de cualquier tramo de la ruta
        h = world3d.heights_of(lvl)
        res = lvl["res"]
        ruta = np.asarray(world3d.polyline([(q[0], q[1]) for q in lvl["route"]], 0.5))
        obst = [(t["x"], t["z"], t["trunk"]) for t in lvl["trees"]] + [(o["x"], o["z"], o["r"] * 0.9) for o in lvl["rocks"]]
        for j in range(3, res - 3):
            for i in range(3, res - 3):
                x, z = world3d.pos_of(res, i, j)
                if h[j, i] > 1.0 and float(np.min(np.hypot(ruta[:, 0] - x, ruta[:, 1] - z))) > 3.0 and all(math.hypot(x - ox, z - oz) > r + 1.0 for ox, oz, r in obst):
                    lvl["motes"][0] = [x, z]
                    return
        raise AssertionError("no encontré un punto seco lejos de la ruta")

    falla(mota_en_el_agua, "motes[0] en el agua")
    falla(arbol_en_la_ruta, "obstáculo")
    falla(ruta_por_el_agua, "agua")
    falla(baliza_movida, "no termina en la baliza")
    falla(ruta_pasa_por_la_baliza, "baliza antes del final")
    falla(cristal_en_la_cuesta, "gems[0]: el suelo varía")
    falla(checkpoint_con_indice_roto, "checkpoints[1]")
    falla(babosa_en_el_agua, "babosa")
    falla(poco_tiempo, "tiempo")
    falla(mota_lejos_de_la_ruta, "motes[0] queda a más de")


def test_altura_exacta_en_los_vertices_y_en_cada_triangulo():
    """La malla, el colisionador, la ruta y las colecciones usan la misma fórmula: dos triángulos por celda con la diagonal (i+1,j)–(i,j+1)."""
    lvl = world3d.build_level(5, 2)
    h = world3d.heights_of(lvl)
    res, cell = lvl["res"], lvl["cell"]
    rng = np.random.default_rng(1)
    celdas_curvas = 0
    for _ in range(60):
        i, j = int(rng.integers(0, res - 1)), int(rng.integers(0, res - 1))
        x0, z0 = world3d.pos_of(res, i, j)
        for di, dj in ((0, 0), (1, 0), (0, 1), (1, 1)):
            assert world3d.height_at(h, x0 + di * cell, z0 + dj * cell) == pytest.approx(h[j + dj, i + di], abs=1e-9)
        c1 = world3d.height_at(h, x0 + cell / 3, z0 + cell / 3)                         # baricentro del triángulo (i,j),(i+1,j),(i,j+1)
        assert c1 == pytest.approx((h[j, i] + h[j, i + 1] + h[j + 1, i]) / 3, abs=1e-9)
        c2 = world3d.height_at(h, x0 + 2 * cell / 3, z0 + 2 * cell / 3)                 # baricentro del triángulo (i+1,j+1),(i,j+1),(i+1,j)
        assert c2 == pytest.approx((h[j + 1, i + 1] + h[j + 1, i] + h[j, i + 1]) / 3, abs=1e-9)
        if abs((h[j, i] + h[j + 1, i + 1]) - (h[j, i + 1] + h[j + 1, i])) > 0.05:     # control negativo: con la otra diagonal el resultado sería distinto
            celdas_curvas += 1
            otra = h[j, i] + (h[j + 1, i + 1] - h[j, i]) / 3                         # con la diagonal (i,j)–(i+1,j+1) ese punto cae sobre la propia diagonal
            assert abs(c1 - otra) > 1e-3
    assert celdas_curvas > 3, "el relieve de prueba es demasiado plano para distinguir las dos diagonales"
    half = world3d.half_extent(res)
    assert world3d.height_at(h, -1e6, -1e6) == pytest.approx(h[0, 0]) and world3d.height_at(h, 1e6, 1e6) == pytest.approx(h[-1, -1], abs=0.05)
    assert abs(half - (res - 1) * cell / 2) < 1e-9


def test_las_babosas_recorren_un_circulo_y_son_periodicas():
    lvl = world3d.build_level(2, 3)
    assert lvl["enemies"], "el nivel 4 tiene babosas"
    for e in lvl["enemies"]:
        T = 2 * math.pi / abs(e["w"])
        for t in (0.0, 1.7, 9.3, 41.0):
            x, z = world3d.enemy_pos(e, t)
            assert math.hypot(x - e["cx"], z - e["cz"]) == pytest.approx(e["r"], abs=1e-9)
            assert world3d.enemy_pos(e, t + T) == pytest.approx((x, z), abs=1e-6)
    e = lvl["enemies"][0]                                                              # control negativo: no es una posición fija ni un período equivocado
    p0, p1 = world3d.enemy_pos(e, 0.0), world3d.enemy_pos(e, 0.31 * 2 * math.pi / abs(e["w"]))
    assert math.hypot(p0[0] - p1[0], p0[1] - p1[1]) > 0.3 * e["r"]


def test_el_oraculo_de_pruebas_incluye_bordes_y_un_punto_fuera_del_mapa():
    lvls = [world3d.build_level(7, i) for i in range(4)]
    g = godot3d.golden(lvls)
    assert len(g["enemy_pos3"]) >= 8 and len(g["height_at"]) >= 30
    half = world3d.half_extent(lvls[0]["res"])
    assert any(abs(p["x"]) >= half - 1e-6 or abs(p["z"]) >= half - 1e-6 for p in g["height_at"] if p["level"] == 1), "falta un punto en el borde"
    assert any(abs(p["x"]) > half or abs(p["z"]) > half for p in g["height_at"]), "falta un punto fuera del mapa (la altura se recorta al borde)"


# ───────────────────────────────────────────────────────────── calibración de color: lógica (rápida)
def _probe(pal, terrain_lit, terrain_sh, toon_lit, toon_sh, fade=None):
    rep = {"palette": pal, "terrain": {"lit": terrain_lit, "shadow": terrain_sh}, "toon": {"lit": toon_lit, "shadow": toon_sh}}
    rep["fade"] = {"near": 0.0, "far": 0.8, "plain": 0.8, "sprite": 0.0} if fade is None else fade       # lo que mide el motor: cerca (y el cartel) desaparece, lejos y el control se ven
    return rep


def test_la_plantilla_comun_no_nombra_lo_que_solo_existe_en_un_modo():
    """Los scripts comunes (`godot_game/scripts/*.gd`) se compilan en los proyectos 2D y en los 3D. Si uno nombra una `class_name` de un solo modo, o hace
    `preload` de un archivo de `p2d/` o `p3d/`, GDScript no lo puede compilar en el otro modo (lo detectó la prueba 2D con el motor: `Terrain3D` en las pruebas unitarias).
    Lo de cada modo se alcanza con `load()` en tiempo de ejecución."""
    import re
    from pathlib import Path
    base = Path(godot_project.__file__).parent / "templates"
    clases = lambda d: {m.group(1) for f in d.rglob("*.gd") for m in re.finditer(r"^class_name\s+(\w+)", f.read_text(encoding="utf-8"), re.M)}
    solo3d, solo2d = clases(base / "godot_game_3d"), clases(base / "godot_game" / "scripts" / "p2d")
    assert {"Terrain3D", "Island"} <= solo3d, "la prueba tiene que ver las clases 3D (si no, no prueba nada)"
    comunes = sorted((base / "godot_game" / "scripts").glob("*.gd"))
    assert len(comunes) >= 8

    def codigo(texto):                                   # sin comentarios ni cadenas, para no marcar las explicaciones
        return "\n".join(re.sub(r'"(?:[^"\\]|\\.)*"', '""', l.split("#", 1)[0]) for l in texto.splitlines())

    def malos(nombre, texto):
        c = codigo(texto)
        out = [n for n in sorted(solo3d | solo2d) if re.search(rf"\b{n}\b", c)]
        if re.search(r'preload\(\s*"res://scripts/p[23]d/', texto):
            out.append("preload de un archivo de un modo")
        return out
    for f in comunes:
        assert not malos(f.name, f.read_text(encoding="utf-8")), f"{f.name}: {malos(f.name, f.read_text(encoding='utf-8'))}"
    # control negativo: el chequeo ve justo la línea que ya nos falló una vez, y el preload de un modo
    assert malos("x.gd", "var y := Terrain3D.height_at(c[0])") == ["Terrain3D"]
    assert malos("x.gd", 'const L = preload("res://scripts/p3d/level.gd")') == ["preload de un archivo de un modo"]
    assert malos("x.gd", '# Terrain3D solo en un comentario\nvar t := "Terrain3D"') == []


def test_la_calibracion_acepta_lo_medido_con_el_motor_y_rechaza_los_errores_conocidos():
    pal = [163.0, 165.0, 73.0]
    k = lambda r: [round(c * r, 1) for c in pal]                      # color de paleta × razón de brillo (aproximado: sirve para la lógica de rangos)
    ok = _probe(pal, k(0.98), k(0.73), k(1.12), k(0.72))
    assert all(c["ok"] for c in godot_project.probe_checks(ok))
    # doble conversión a lineal (el terreno sale a la mitad de brillo): tiene que fallar
    mal = godot_project.probe_checks(_probe(pal, k(0.45), k(0.3), k(1.12), k(0.72)))
    assert not next(c for c in mal if c["name"] == "terrain/lit")["ok"]
    # sol sumado en lineal sin calibrar (se pasa de claro): falla
    mal = godot_project.probe_checks(_probe(pal, k(0.98), k(0.73), k(1.7), k(0.72)))
    assert not next(c for c in mal if c["name"] == "toon/lit")["ok"]
    # sin diferencia entre sol y sombra (el sol no llega): falla
    mal = godot_project.probe_checks(_probe(pal, k(0.8), k(0.8), k(1.12), k(0.72)))
    assert not next(c for c in mal if c["name"] == "terrain/sol_vs_sombra")["ok"]
    # falta una zona: falla, no se salta en silencio
    faltan = godot_project.probe_checks({"palette": pal, "terrain": {"lit": k(1.0)}, "toon": {}})
    assert any(not c["ok"] for c in faltan)


def test_la_calibracion_del_desvanecido_del_escenario_cerca_de_la_camara_puede_fallar():
    pal = [163.0, 165.0, 73.0]
    k = lambda r: [round(c * r, 1) for c in pal]
    base = (pal, k(0.98), k(0.73), k(1.12), k(0.72))
    nombre = lambda checks, n: next(c for c in checks if c["name"] == n)
    assert all(c["ok"] for c in godot_project.probe_checks(_probe(*base)))
    # el árbol pegado a la cámara se sigue viendo (el desvanecido no actúa): falla
    assert not nombre(godot_project.probe_checks(_probe(*base, fade={"near": 0.8, "far": 0.8, "plain": 0.8, "sprite": 0.0})), "escenario/cerca_desaparece")["ok"]
    # el cartel del modo híbrido pegado a la cámara se sigue viendo: falla
    assert not nombre(godot_project.probe_checks(_probe(*base, fade={"near": 0.0, "far": 0.8, "plain": 0.8, "sprite": 0.8})), "escenario/cartel_cerca_desaparece")["ok"]
    # el desvanecido borra también lo lejano: falla
    assert not nombre(godot_project.probe_checks(_probe(*base, fade={"near": 0.0, "far": 0.0, "plain": 0.8, "sprite": 0.0})), "escenario/lejos_se_ve")["ok"]
    # el control (sin desvanecido) tampoco se ve: la medición no distingue «dibujado» de «descartado», y no prueba nada
    mal = godot_project.probe_checks(_probe(*base, fade={"near": 0.0, "far": 0.8, "plain": 0.0, "sprite": 0.0}))
    assert not nombre(mal, "escenario/control_sin_desvanecido_se_ve")["ok"]
    # el motor no devolvió la medición: falla, no se salta en silencio
    sin = {"palette": pal, "terrain": {"lit": k(0.98), "shadow": k(0.73)}, "toon": {"lit": k(1.12), "shadow": k(0.72)}}
    assert [c["name"] for c in godot_project.probe_checks(sin) if not c["ok"]] == ["escenario/cerca_desaparece", "escenario/lejos_se_ve", "escenario/control_sin_desvanecido_se_ve", "escenario/cartel_cerca_desaparece"]


# ───────────────────────────────────────────────────────────── proyecto completo (lento)
@pytest.fixture(scope="module")
def proyecto3d(tmp_path_factory):
    out = tmp_path_factory.mktemp("godot3d") / "juego"
    spec = GameSpec(name="Jardín de Luz", seed=7, palette=PALETTE, style_name="prueba")
    cap = art.default_capsule(PALETTE, mode="cel", name="prueba")
    rep = godot_project.export_project(spec, cap, out, mode="explore3d", dimension="3d", quick=True)
    return out, rep


@pytest.mark.slow
def test_proyecto_3d_esta_completo_y_sus_huellas_coinciden(proyecto3d):
    out, rep = proyecto3d
    for rel in ("project.godot", "export_presets.cfg", "icon.png", "README.md", "DESIGN.md", "kernel_game.json", "data/game.json", "data/strings.json", "data/art.json",
                "tests/golden.json", "audio/music.wav", "scripts/game.gd", "scripts/p3d/level.gd", "scripts/p3d/terrain3d.gd", "scripts/p3d/bot.gd", "scripts/p3d/probe.gd", "shaders/toon.gdshader",
                "shaders/terrain.gdshader", "shaders/water.gdshader", "main.tscn"):
        assert (out / rel).is_file(), rel
    assert not (out / "scripts" / "p2d").exists(), "el proyecto 3D no arrastra el juego 2D"
    assert all((out / "data" / f"level_{i}.json").is_file() for i in range(1, 5))
    cfg = json.loads((out / "data" / "game.json").read_text(encoding="utf-8"))
    assert cfg["mode"] == "explore3d" and cfg["dimension"] == "3d" and cfg["phys"] == world3d.PHYS
    assert set(cfg["controls"]) == set(godot3d.CONTROLS)
    gold = json.loads((out / "tests" / "golden.json").read_text(encoding="utf-8"))
    assert gold["enemy_pos3"] and gold["height_at"]
    man = json.loads((out / "kernel_game.json").read_text(encoding="utf-8"))
    for rel, meta in man["files"].items():
        data = (out / rel).read_bytes()
        assert len(data) == meta["bytes"] and hashlib.sha256(data).hexdigest() == meta["sha256"], rel
    assert rep["levels"] == 4 and rep["mode"] == "explore3d" and rep["dimension"] == "3d"
    assert all(not s["geometry_errors"] for s in rep["sim"])
    assert not list(out.rglob("*.exe")) and not list(out.rglob("*.so")), "sin binarios"
    pg = (out / "project.godot").read_text(encoding="utf-8")
    assert 'PackedStringArray("4.8", "Forward Plus")' in pg and 'renderer/rendering_method.mobile="mobile"' in pg and 'physics_engine="Jolt Physics"' in pg and "mipmaps/generate" in pg
    pres = (out / "export_presets.cfg").read_text(encoding="utf-8")
    assert "keystore" not in pres.lower() or 'keystore/release=""' in pres, "nunca se incluyen claves de firma"


@pytest.mark.slow
def test_dimension_invalida_no_deja_nada_escrito(tmp_path):
    spec = GameSpec(name="X", palette=PALETTE)
    with pytest.raises(ValueError, match="dimension"):
        godot_project.export_project(spec, None, tmp_path / "a", mode="explore3d", dimension="holograma")
    with pytest.raises(ValueError, match="dimension"):
        godot3d.export_project(spec, None, tmp_path / "b", dimension="2d")
    assert not (tmp_path / "a").exists() and not (tmp_path / "b").exists()


@pytest.mark.slow
def test_no_pisa_una_carpeta_con_contenido_3d(proyecto3d):
    out, _ = proyecto3d
    with pytest.raises(FileExistsError):
        godot3d.export_project(GameSpec(palette=PALETTE), None, out, quick=True)


@pytest.mark.slow
@pytest.mark.skipif(not GODOT, reason="no hay Godot en esta máquina (engine/bootstrap.sh lo instala)")
def test_godot_importa_prueba_y_el_robot_gana_el_3d_con_la_fisica_real(proyecto3d):
    out, _ = proyecto3d
    rep = godot_project.verify(out, selftest=True, timeout=900)
    pasos = {k: v["status"] for k, v in rep["steps"].items()}
    hay_pantalla = bool(os.environ.get("DISPLAY") or shutil.which("xvfb-run"))
    assert pasos == {"import": "pasó", "unittest": "pasó", "selftest": "pasó", "probe": "pasó" if hay_pantalla else "omitido"}, rep
    st = rep["steps"]["selftest"]["report"]
    assert st["mode"] == "explore3d"
    assert st["summary"]["levels_won"] == st["summary"]["levels"] == 4
    assert st["summary"]["controls_ok"] and st["summary"]["ui_ok"] and st["touch"]["ok"] and st["touch"]["miss_activates_nothing"]
    for lv in st["levels"]:                                                            # el bot recoge todo y no necesita ayuda para salir de los atascos
        assert lv["won"] and lv["gems"] == lv["gems_total"] and lv["hits"] == 0, lv
        assert lv["motes"] >= 0.9 * lv["motes_total"], lv
    c = st["controls"]
    assert not c["idle"]["won"] and c["idle"]["hits"] == 0                              # sin tocar nada no se gana ni se recibe daño
    assert not c["straight"]["won"]                                                    # ignorar la ruta y el agua no lleva a la meta
    assert c["chase"]["hits"] >= 1                                                     # las babosas sí hacen daño
    assert c["no_jump"]["gems"] == 0                                                   # sin saltar no se alcanza ningún cristal
    assert c["gate"]["ok"] and c["gate"]["locked_without_orbs"] and c["gate"]["wins_with_orbs"]
    assert c["stomp"]["ok"] and c["stomp"]["stomps"] == 1 and c["stomp"]["hits"] == 0
    assert rep["steps"]["unittest"]["report"]["n"] >= 20


def _godot_run(copia, args, timeout=300):
    env = godot_project._engine_env()
    return godot_project._run([GODOT, "--headless", "--path", str(copia), *args], copia, timeout, env)


@pytest.mark.slow
@pytest.mark.skipif(not GODOT, reason="no hay Godot en esta máquina")
@pytest.mark.parametrize("que", ["enemy_pos3", "height_at"])
def test_las_pruebas_unitarias_3d_de_godot_pueden_fallar(proyecto3d, tmp_path, que):
    """Control negativo con el motor real: se altera un valor de referencia del oráculo y la prueba unitaria tiene que fallar."""
    out, _ = proyecto3d
    copia = tmp_path / "roto"
    shutil.copytree(out, copia, ignore=shutil.ignore_patterns(".godot"))
    g = json.loads((copia / "tests" / "golden.json").read_text(encoding="utf-8"))
    campo = "y" if que == "height_at" else "x"
    g[que][0][campo] += 0.37
    (copia / "tests" / "golden.json").write_text(json.dumps(g), encoding="utf-8")
    _godot_run(copia, ["--import"], 600)
    r = _godot_run(copia, ["--", "--unittest"], 300)
    m = re.search(r"KGAME_UNITTEST (\{.*\})", r["out"])
    assert m, r["out"][-400:]
    rep = json.loads(m.group(1))
    assert rep["ok"] is False and rep["failed"], rep


@pytest.mark.slow
@pytest.mark.skipif(not GODOT, reason="no hay Godot en esta máquina")
def test_el_autotest_3d_falla_si_el_juego_se_rompe(proyecto3d, tmp_path):
    """Control negativo del autotest: un personaje que casi no avanza no llega a la baliza antes de que se acabe el tiempo, y la prueba debe decirlo.
    (Con el salto roto el juego sigue siendo ganable: los cristales son un extra opcional y la ruta no exige saltar; eso lo cubre el control `no_jump`.)"""
    out, _ = proyecto3d
    copia = tmp_path / "sin_avance"
    shutil.copytree(out, copia, ignore=shutil.ignore_patterns(".godot"))
    cfg = json.loads((copia / "data" / "game.json").read_text(encoding="utf-8"))
    cfg["phys"]["speed"] = 0.5
    (copia / "data" / "game.json").write_text(json.dumps(cfg), encoding="utf-8")
    _godot_run(copia, ["--import"], 600)
    r = _godot_run(copia, ["--fixed-fps", "60", "--", "--selftest", "--levels=1"], 580)
    m = re.search(r"KGAME_SELFTEST (\{.*\})", r["out"])
    assert m, r["out"][-400:]
    rep = json.loads(m.group(1))
    assert rep["ok"] is False and rep["summary"]["levels_won"] < rep["summary"]["levels"], rep["summary"]


HAY_PANTALLA = bool(os.environ.get("DISPLAY") or shutil.which("xvfb-run"))


@pytest.mark.slow
@pytest.mark.skipif(not GODOT or not HAY_PANTALLA, reason="hace falta Godot y una pantalla (xvfb-run)")
def test_el_color_en_pantalla_es_fiel_a_la_paleta_con_el_motor_real(proyecto3d):
    out, _ = proyecto3d
    _godot_run(out, ["--import"], 600)                # sin el caché de clases (`.godot`) el proyecto no compila: esta prueba no tiene que depender de que otra importe antes
    r = godot_project.probe(out)
    assert r["status"] == "pasó", r
    assert set(r["renderers"]) == {"forward_plus", "mobile"} and all(x["status"] in ("pasó", "omitido") for x in r["renderers"].values()), r["renderers"]
    rep = r["report"]
    assert len(rep["palette"]) == 3 and all(0 <= c <= 255 for c in rep["palette"])
    assert len(r["checks"]) == 10
    assert {c["name"] for c in r["checks"] if c["name"].startswith("escenario/")} == {"escenario/cerca_desaparece", "escenario/lejos_se_ve", "escenario/control_sin_desvanecido_se_ve",
                                                                                       "escenario/cartel_cerca_desaparece"}


@pytest.mark.slow
@pytest.mark.skipif(not GODOT or not HAY_PANTALLA, reason="hace falta Godot y una pantalla (xvfb-run)")
@pytest.mark.parametrize("error,archivo,viejo,nuevo,que_falla,renderer", [
    ("terreno con el color linealizado dos veces", "shaders/terrain.gdshader", "vcol = COLOR.rgb;", "vcol = to_lin(COLOR.rgb);", "terrain/lit", "gl_compatibility"),
    ("el sol lineal de Forward+ sin calibrar", "shaders/toon.gdshader", "const float SUN_LINEAR = 0.8;", "const float SUN_LINEAR = 3.0;", "toon/lit", "forward_plus"),
    ("el sol lineal de Mobile sin calibrar", "shaders/terrain.gdshader", "const float SUN_LINEAR = 0.8;", "const float SUN_LINEAR = 0.0;", "terrain/lit", "mobile"),
    ("sol sin calibrar para la pasada aditiva", "shaders/toon.gdshader", "if (LIGHT_IS_DIRECTIONAL) {", "if (false) {", "toon/lit", "gl_compatibility"),
    ("el escenario no se puntea cerca de la cámara (sombreador)", "shaders/toon.gdshader", "if (near_fade_max > 0.0) {", "if (false) {", "escenario/cerca_desaparece", "gl_compatibility"),
    ("el escenario no se puntea cerca de la cámara (material)", "scripts/p3d/props3d.gd", 'shm.set_shader_parameter("near_fade_max", NEAR_FADE_MAX)', "pass", "escenario/cerca_desaparece", "gl_compatibility"),
    ("los carteles del híbrido no se puntean cerca de la cámara", "scripts/p3d/props3d.gd", "sm.distance_fade_mode = BaseMaterial3D.DISTANCE_FADE_PIXEL_DITHER",
     "sm.distance_fade_mode = BaseMaterial3D.DISTANCE_FADE_DISABLED", "escenario/cartel_cerca_desaparece", "gl_compatibility"),
])
def test_la_calibracion_de_color_falla_con_los_errores_que_ya_tuvimos(proyecto3d, tmp_path, error, archivo, viejo, nuevo, que_falla, renderer):
    """Control negativo: se vuelve a introducir cada error de color que costó encontrar y la calibración tiene que detectarlo."""
    out, _ = proyecto3d
    copia = tmp_path / "roto"
    shutil.copytree(out, copia, ignore=shutil.ignore_patterns(".godot"))
    f = copia / archivo
    txt = f.read_text(encoding="utf-8")
    assert txt.count(viejo) == 1, f"el parche no aplica: {error}"
    f.write_text(txt.replace(viejo, nuevo), encoding="utf-8")
    _godot_run(copia, ["--import"], 600)
    r = godot_project.probe(copia, renderers=[renderer])
    assert r["status"] == "falló", (error, r)
    assert not next(c for c in r["checks"] if c["name"] == que_falla)["ok"], (error, r["checks"])


@pytest.mark.slow
@pytest.mark.skipif(not GODOT, reason="no hay Godot en esta máquina")
def test_el_ejecutable_exportado_corre_el_juego_y_falla_si_el_paquete_no_lleva_un_dato(proyecto3d, tmp_path):
    """El ejecutable de Linux EXPORTADO (sin el proyecto abierto) corre el juego con el robot. Control negativo: si el paquete sale sin el archivo de un nivel,
    la misma prueba tiene que fallar (si no, «exportó» solo querría decir que Godot escribió un archivo)."""
    import shutil
    out, _ = proyecto3d
    ok = tmp_path / "completo"
    roto = tmp_path / "sin_nivel"
    for d in (ok, roto):
        shutil.copytree(out, d, ignore=shutil.ignore_patterns(".godot", "build"))
    (roto / "data" / "level_1.json").unlink()
    env = godot_project._engine_env()
    for d in (ok, roto):
        e = godot_project.export(d, "linux", env=env)
        assert e["status"] == "pasó" and e["bytes"] > 10_000_000, e
    bien = godot_project.selftest_build(ok, "linux", levels="1", env=env)
    assert bien["status"] == "pasó" and bien["summary"]["levels_won"] == 1, bien
    mal = godot_project.selftest_build(roto, "linux", levels="1", env=env)
    assert mal["status"] == "falló" and not (mal.get("summary") or {}).get("levels_won"), mal
    assert godot_project.selftest_build(ok, "windows")["status"] == "omitido", "lo que esta máquina no puede ejecutar se dice, no se aprueba"


@pytest.mark.slow
@pytest.mark.skipif(not GODOT, reason="no hay Godot en esta máquina")
@pytest.mark.skipif(web_boot.NODE is None, reason="hace falta Node.js con Playwright para abrir la exportación web en un navegador")
def test_la_exportacion_web_arranca_en_un_navegador_y_juega(request, tmp_path):
    """La compilación WEB exportada se abre en Chromium (WebGL por software): menú, nivel 1, imagen dibujada que cambia al jugar, sin errores de consola.
    Control negativo: sin el WebAssembly el motor no arranca y la prueba tiene que decirlo (si no, «arrancó» no probaría nada)."""
    out, _ = request.getfixturevalue("proyecto3d")
    d = tmp_path / "juego"
    shutil.copytree(out, d, ignore=shutil.ignore_patterns(".godot", "build"))
    e = godot_project.export(d, "web", env=godot_project._engine_env())
    assert e["status"] == "pasó", e
    build = d / "build" / "web"
    shots = tmp_path / "web3d"
    res = web_boot.boot(build, shots)
    web_boot.assert_game_ran(res, shots)
    (build / "index.wasm").unlink()
    mal = web_boot.boot(build, tmp_path / "roto", timeout_ms=15_000)
    assert mal["ready_ms"] is None and mal["rc"] == 2 and mal["errors"], mal


# Mediciones reales de `--probe` hechas con Godot 4.8 (lavapipe) el 26/12/2026 sobre el mismo proyecto de prueba.
_PAL = [115.0, 177.0, 138.0]
_ANTES_FORWARD = {"palette": _PAL, "terrain": {"lit": [140.4, 176.3, 169.6], "shadow": [132.3, 166.9, 162.7]}, "toon": {"lit": [98.1, 149.0, 120.3], "shadow": [86.7, 132.6, 110.0]},
                  "fade": {"far": 0.596, "near": 0.016, "plain": 0.553, "sprite": 0.016}}
_AHORA_FORWARD = {"palette": _PAL, "terrain": {"lit": [118.4, 175.0, 133.2], "shadow": [92.4, 138.0, 108.9]}, "toon": {"lit": [130.1, 191.3, 143.9], "shadow": [88.1, 132.2, 104.6]},
                  "fade": {"far": 0.569, "near": 0.016, "plain": 0.561, "sprite": 0.016}}
_AHORA_MOBILE = {"palette": _PAL, "terrain": {"lit": [117.2, 174.0, 132.3], "shadow": [92.1, 138.2, 108.7]}, "toon": {"lit": [128.4, 189.6, 142.5], "shadow": [87.1, 132.0, 104.1]},
                 "fade": {"far": 0.565, "near": 0.016, "plain": 0.565, "sprite": 0.02}}


def test_la_calibracion_acepta_forward_plus_y_mobile_y_rechaza_los_sombreadores_viejos():
    """G1: pasar a Forward+/Mobile sin adaptar los sombreadores lavaba el color (terreno claro y sin sombra). Con controles negativos medidos."""
    malos = [c["name"] for c in godot_project.probe_checks(_ANTES_FORWARD) if not c["ok"]]
    assert "terrain/shadow" in malos and "terrain/sol_vs_sombra" in malos, malos
    assert not [c for c in godot_project.probe_checks(_AHORA_FORWARD) if not c["ok"]]
    assert not [c for c in godot_project.probe_checks(_AHORA_MOBILE) if not c["ok"]]


def test_los_sombreadores_se_adaptan_al_renderizador():
    sh = Path(godot_project.TEMPLATE).parent / "godot_game_3d" / "shaders"
    for n in ("toon.gdshader", "terrain.gdshader"):
        t = (sh / n).read_text(encoding="utf-8")
        assert "CURRENT_RENDERER == RENDERER_COMPATIBILITY" in t and "SUN_LINEAR" in t and "to_lin(vcol)" in t, n


def test_el_proyecto_calibra_con_cada_renderizador_que_usa(tmp_path):
    (tmp_path / "project.godot").write_text('[rendering]\n\nrenderer/rendering_method="forward_plus"\nrenderer/rendering_method.mobile="mobile"\nrenderer/rendering_method.web="gl_compatibility"\n', encoding="utf-8")
    assert godot_project._project_renderers(tmp_path) == ["forward_plus", "mobile"]
    (tmp_path / "project.godot").write_text('[rendering]\n\nrenderer/rendering_method="gl_compatibility"\nrenderer/rendering_method.mobile="gl_compatibility"\n', encoding="utf-8")
    assert godot_project._project_renderers(tmp_path) == ["gl_compatibility"]
