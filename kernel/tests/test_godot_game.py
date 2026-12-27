"""Juego 2D para Godot generado por Kernel: sonido, niveles, arte y proyecto.
Lo rápido corre siempre; construir el arte y verificar con el motor real es lento (`-m slow`) y se salta si no hay Godot."""
import json
import re
import shutil
import wave

import numpy as np
import pytest

from kernel_ai.core import synth
from kernel_ai.game import art, godot, godot_project, levels
from kernel_ai.game.spec import GameSpec

import web_boot

PALETTE = ["#e0a85a", "#3b2f55", "#f6ecd0", "#7ab8a0", "#c0553a"]
GODOT = godot.find()


# ───────────────────────────────────────────────────────────── sonido procedural
@pytest.mark.parametrize("name", synth.SFX_NAMES)
def test_efectos_deterministas_audibles_y_sin_recortes(name):
    a, b = synth.sfx(name, 3), synth.sfx(name, 3)
    assert np.array_equal(a, b), "mismo nombre y semilla → mismas muestras"
    st = synth.stats(a)
    assert np.isfinite(a).all()
    assert 0.03 < st["seconds"] < 3.0
    assert st["clipped"] == 0 and -14.0 < st["peak_dbfs"] <= -0.1, st
    assert st["rms_dbfs"] > -40.0, f"{name} es casi silencio: {st}"


def test_las_medidas_de_sonido_pueden_fallar():
    """Control negativo: silencio y una señal recortada no pasan las mismas comprobaciones."""
    silencio = synth.stats(np.zeros(2000))
    assert silencio["rms_dbfs"] < -100
    recortada = synth.stats(np.clip(np.sin(np.linspace(0, 200, 4000)) * 3.0, -1, 1))
    assert recortada["clipped"] > 100


def test_musica_empalma_sin_clic_y_cambia_con_la_semilla():
    x = synth.music_loop(1)
    assert len(x) == round(8 * 4 * 60 / 108 * synth.SR)                 # 8 compases a 108 bpm: el bucle termina justo en un compás
    st = synth.stats(x)
    assert st["seam_jump"] < 0.02 and st["clipped"] == 0 and st["rms_dbfs"] > -35
    assert not np.array_equal(x, synth.music_loop(2)), "otra semilla, otra melodía"
    assert not np.array_equal(synth.music_loop(1, "bright"), synth.music_loop(1, "dark"))
    corte = np.sin(2 * np.pi * 440.7 * np.arange(len(x)) / synth.SR)    # control negativo: un seno cortado a mitad de ciclo sí salta
    assert synth.stats(corte)["seam_jump"] > 0.05


def test_write_all_escribe_wav_validos(tmp_path):
    files = synth.write_all(tmp_path, seed=5)
    assert list(files) == list(synth.SFX_NAMES) + ["music"]
    for rel in files.values():
        with wave.open(str(tmp_path / rel), "rb") as w:
            assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, synth.SR)
            assert w.getnframes() > 1000
    assert len(synth.read_wav(tmp_path / "music.wav")) > 10 * synth.SR


# ───────────────────────────────────────────────────────────── niveles
def _ground_y_at(lvl, x):
    for g in lvl["ground"]:
        if g["x"] <= x <= g["x"] + g["w"]:
            return g["y"]
    return None


@pytest.mark.parametrize("index", range(4))
def test_nivel_determinista_y_bien_formado(index):
    a = levels.build_level(7, index)
    b = levels.build_level(7, index)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    assert json.dumps(a, sort_keys=True) != json.dumps(levels.build_level(8, index), sort_keys=True)
    assert a["index"] == index + 1                                       # los archivos y las pantallas cuentan desde 1
    W = a["width"]
    assert _ground_y_at(a, a["spawn"][0]) == pytest.approx(a["spawn"][1]), "el héroe nace sobre el suelo"
    assert _ground_y_at(a, a["goal"]["x"]) == pytest.approx(a["goal"]["y"]), "la meta está sobre el suelo"
    assert 0 < a["goal"]["x"] < W
    assert all(0 <= m[0] <= W for m in a["motes"]) and all(0 <= g[0] <= W for g in a["gems"])
    xs = [g["x"] for g in a["ground"]]
    assert xs == sorted(xs) and all(g["w"] > 0 for g in a["ground"])
    for g1, g2 in zip(a["ground"], a["ground"][1:]):
        assert g1["x"] + g1["w"] <= g2["x"] + 0.5, "los tramos de suelo no se superponen"
    assert all(0 < e["x0"] < e["x1"] < W for e in a["enemies"])
    assert [m["x"] for m in a["marks"]] == sorted(m["x"] for m in a["marks"])
    assert a["time_limit"] > W / levels.PHYS["run_speed"], "el tiempo alcanza para correr el nivel entero"
    assert a["stats"]["motes"] == len(a["motes"]) and a["stats"]["gems"] == len(a["gems"])
    assert a["kill_y"] > max(g["y"] for g in a["ground"])


def test_la_dificultad_sube_y_cada_nivel_tiene_gemas():
    anchos, enem = [], []
    for i in range(4):
        sts = [levels.build_level(s, i)["stats"] for s in range(1, 9)]
        assert min(s["gems"] for s in sts) >= 2, f"nivel {i + 1}: hay semillas sin gemas"
        anchos.append(np.mean([s["tiles"] for s in sts]))
        enem.append(np.mean([s["walkers"] + s["flyers"] + s["spikes"] for s in sts]))
    assert anchos == sorted(anchos) and len(set(anchos)) == 4
    assert enem == sorted(enem) and len(set(enem)) == 4


def test_enemigos_se_mueven_por_tiempo_y_vuelven():
    lvl = levels.build_level(3, 2)
    assert any(e["kind"] == "flyer" for e in lvl["enemies"]) and any(e["kind"] == "walker" for e in lvl["enemies"])
    for e in lvl["enemies"]:
        L = e["x1"] - e["x0"]
        ida_y_vuelta = 2 * L / e["speed"]
        for t in (0.0, 1.3, 7.7, 40.0):
            x, y = levels.enemy_pos(e, t)
            assert e["x0"] - 1e-6 <= x <= e["x1"] + 1e-6
            assert levels.enemy_pos(e, t + ida_y_vuelta)[0] == pytest.approx(x, abs=1e-3), "x: ida y vuelta, periódico"
            if e["kind"] == "flyer":
                assert abs(y - e["y"]) <= e["bob"] + 1e-6
                assert levels.enemy_pos(e, t + e["period"])[1] == pytest.approx(y, abs=1e-3), "y: el vaivén tiene su propio período"
            else:
                assert y == pytest.approx(e["y"])
    e = next(e for e in lvl["enemies"] if e["kind"] == "walker")                # control negativo: no es una constante ni un período equivocado
    xs = {round(levels.enemy_pos(e, t)[0], 1) for t in np.linspace(0, 6, 25)}
    assert len(xs) > 10
    assert levels.enemy_pos(e, 0.0)[0] != pytest.approx(levels.enemy_pos(e, 0.37 * 2 * (e["x1"] - e["x0"]) / e["speed"])[0], abs=1.0)


def test_el_robot_completa_todos_los_niveles_y_sin_ayuda_no_gana():
    n = 0
    for seed in range(1, 6):
        for i in range(4):
            lvl = levels.build_level(seed, i)
            r = levels.simulate(lvl, max_seconds=lvl["time_limit"] * 1.5)
            assert r["finished"] and not r["dead"] and r["hits"] == 0, (seed, i + 1, r)
            assert r["motes"] >= 0.9 * r["motes_total"] and r["gems"] == r["gems_total"], (seed, i + 1, r)
            assert r["seconds"] < lvl["time_limit"], "gana dentro del tiempo del nivel"
            n += 1
    assert n == 20
    # controles negativos: si estos terminaran el nivel, la simulación no probaría que el nivel exige jugar
    golpes = 0
    for seed in (1, 2):
        for i in range(4):
            lvl = levels.build_level(seed, i)
            for pol in ("idle", "no_jump"):
                r = levels.simulate(lvl, max_seconds=40, policy=pol)
                assert not r["finished"], (pol, seed, i + 1)
                golpes += r["hits"] if pol == "no_jump" else 0
    assert golpes > 0, "sin saltar, los peligros sí hacen daño"


# ───────────────────────────────────────────────────────────── arte
def _wrap_ratio(img):
    a = img[..., :3].astype(float)
    return np.abs(a[:, 0] - a[:, -1]).mean() / (np.abs(a[:, :-1] - a[:, 1:]).mean() + 1e-9)


def test_el_suelo_se_repite_sin_costura_y_es_determinista():
    cap = art.default_capsule(PALETTE, mode="pixel")
    a1 = art.render_tile("earth", cap, cells=16, px=64, seed=3)
    assert np.array_equal(a1, art.render_tile("earth", cap, cells=16, px=64, seed=3))
    assert a1[..., 3].min() == 1.0, "la tierra es opaca"
    a2 = art.render_tile("earth", cap, cells=16, px=64, seed=9)
    mezcla = np.concatenate([a1[:, :8], a2[:, 8:]], axis=1)             # control negativo: dos teselas distintas pegadas no empalman
    assert _wrap_ratio(a1) < 0.6 < 1.0 < _wrap_ratio(mezcla), (_wrap_ratio(a1), _wrap_ratio(mezcla))


def test_capsula_por_defecto_pinta_con_la_paleta_y_cada_modo():
    for mode in ("pixel", "cel", "painterly"):
        cap = art.default_capsule(PALETTE, mode=mode)
        assert cap.mode == mode
        roles = art.style_palette(cap)
        assert all(re.fullmatch(r"#[0-9a-f]{6}", v) for v in roles.values()), roles
        assert {"grass", "earth", "leaf", "sky", "gold", "gem"} <= set(roles)


def test_sin_godot_no_se_aprueba_nada_y_se_dice(tmp_path, monkeypatch):
    """Sin motor en la máquina, `verify`/`probe`/`export` no inventan resultados: el estado es «omitido» (y `ok` es None, no True)."""
    monkeypatch.setattr(godot, "find", lambda *a, **k: None)
    rep = godot_project.verify(tmp_path)
    assert rep["ok"] is None and set(rep["steps"]) == {"godot"} and rep["steps"]["godot"]["status"] == "omitido", rep
    assert "No hay Godot" in rep["steps"]["godot"]["why"]
    assert godot_project.probe(tmp_path)["status"] == "omitido"
    assert godot_project.export(tmp_path, "linux")["status"] == "omitido"


# ───────────────────────────────────────────────────────────── proyecto completo (lento)
@pytest.fixture(scope="module")
def proyecto(tmp_path_factory):
    out = tmp_path_factory.mktemp("godot") / "juego"
    spec = GameSpec(name="Jardín de Luz", seed=7, palette=PALETTE, style_name="prueba")
    cap = art.default_capsule(PALETTE, mode="cel", name="prueba")
    rep = godot_project.export_project(spec, cap, out, quick=True)
    return out, rep


@pytest.mark.slow
def test_proyecto_esta_completo_y_sus_huellas_coinciden(proyecto):
    out, rep = proyecto
    for rel in ("project.godot", "export_presets.cfg", "icon.png", "README.md", "DESIGN.md", "kernel_game.json", "data/game.json", "data/strings.json", "data/art.json",
                "tests/golden.json", "audio/music.wav", "scripts/game.gd", "scripts/p2d/level.gd", "main.tscn"):
        assert (out / rel).is_file(), rel
    assert all((out / "data" / f"level_{i}.json").is_file() for i in range(1, 5))
    man = json.loads((out / "kernel_game.json").read_text(encoding="utf-8"))
    import hashlib
    for rel, meta in man["files"].items():
        data = (out / rel).read_bytes()
        assert len(data) == meta["bytes"] and hashlib.sha256(data).hexdigest() == meta["sha256"], rel
    assert man["capsule_mode"] == "cel" and all(s["finished"] for s in man["sim"])
    assert rep["levels"] == 4 and rep["mode"] == "platformer2d"
    assert not list(out.rglob("*.exe")) and not list(out.rglob("*.so")), "sin binarios"


@pytest.mark.slow
def test_presets_de_exportacion_y_projectgodot(proyecto):
    out, _ = proyecto
    pres = (out / "export_presets.cfg").read_text(encoding="utf-8")
    nombres = re.findall(r'^name="([^"]+)"', pres, re.M)
    assert nombres == ["Linux", "Windows", "macOS", "Web", "Android (APK de prueba)", "Android (AAB para Play Store)"]
    assert not re.search(r"\\u[0-9a-f]{4}", pres), "escapes \\uXXXX: Godot los lee mal (regresión: 'Unicode parsing error' al importar)"
    assert "keystore" not in pres.lower() or 'keystore/release=""' in pres, "nunca se incluyen claves de firma"
    pg = (out / "project.godot").read_text(encoding="utf-8")
    assert 'PackedStringArray("4.8", "Forward Plus")' in pg and 'rendering_method="forward_plus"' in pg and 'rendering_method.mobile="mobile"' in pg and 'rendering_method.web="gl_compatibility"' in pg
    assert "run/main_scene" in pg and "Game=" in pg and "Sfx=" in pg
    assert "compress/mode" in pg, "el WAV no debe importarse comprimido (el bucle de música depende de ello)"


@pytest.mark.slow
def test_no_pisa_una_carpeta_con_contenido(proyecto, tmp_path):
    out, _ = proyecto
    with pytest.raises(FileExistsError):
        godot_project.export_project(GameSpec(palette=PALETTE), None, out, quick=True)
    with pytest.raises(ValueError, match="mode"):
        godot_project.export_project(GameSpec(palette=PALETTE), None, tmp_path / "x", mode="carreras")
    assert not (tmp_path / "x").exists()


@pytest.mark.slow
@pytest.mark.skipif(not GODOT, reason="no hay Godot en esta máquina (engine/bootstrap.sh lo instala)")
def test_godot_importa_prueba_y_el_robot_gana_con_la_fisica_real(proyecto):
    out, _ = proyecto
    rep = godot_project.verify(out, selftest=True, timeout=900)
    pasos = {k: v["status"] for k, v in rep["steps"].items()}
    assert pasos == {"import": "pasó", "unittest": "pasó", "selftest": "pasó"}, rep
    st = rep["steps"]["selftest"]["report"]
    assert st["summary"]["levels_won"] == st["summary"]["levels"] == 4
    assert st["summary"]["controls_ok"] and st["summary"]["ui_ok"] and st["touch"]["ok"] and st["touch"]["miss_activates_nothing"]
    assert rep["steps"]["unittest"]["report"]["n"] >= 18
    assert rep["ok"] is True


@pytest.mark.slow
@pytest.mark.skipif(not GODOT, reason="no hay Godot en esta máquina")
def test_las_pruebas_unitarias_de_godot_pueden_fallar(proyecto, tmp_path):
    """Control negativo con el motor real: se altera un valor de referencia y la prueba unitaria tiene que fallar."""
    import shutil
    out, _ = proyecto
    copia = tmp_path / "roto"
    shutil.copytree(out, copia, ignore=shutil.ignore_patterns(".godot"))
    g = json.loads((copia / "tests" / "golden.json").read_text(encoding="utf-8"))
    tocado = False

    def cambia(o):
        nonlocal tocado
        if isinstance(o, dict):
            for k, v in o.items():
                if isinstance(v, (int, float)) and not isinstance(v, bool) and not tocado and k in ("x", "y"):
                    o[k] = v + 37.0
                    tocado = True
                else:
                    cambia(v)
        elif isinstance(o, list):
            for v in o:
                cambia(v)
    cambia(g)
    assert tocado, "no encontré una cifra para alterar en golden.json"
    (copia / "tests" / "golden.json").write_text(json.dumps(g), encoding="utf-8")
    env = godot_project._engine_env()
    godot_project._run([GODOT, "--headless", "--path", str(copia), "--import"], copia, 600, env)
    r = godot_project._run([GODOT, "--headless", "--path", str(copia), "--", "--unittest"], copia, 300, env)
    m = re.search(r"KGAME_UNITTEST (\{.*\})", r["out"])
    assert m, r["out"][-400:]
    rep = json.loads(m.group(1))
    assert rep["ok"] is False and rep["failed"], rep


@pytest.mark.slow
@pytest.mark.skipif(not GODOT, reason="no hay Godot en esta máquina")
def test_un_script_que_no_compila_falla_en_segundos_en_vez_de_colgarse(proyecto, tmp_path):
    """Control negativo: la plantilla común se compila en los proyectos 2D y 3D. Si un script no carga, la prueba tiene que fallar YA con un mensaje claro
    (antes el proceso quedaba colgado hasta el tiempo límite de cinco minutos y el informe no decía por qué)."""
    import shutil
    out, _ = proyecto
    copia = tmp_path / "no_compila"
    shutil.copytree(out, copia, ignore=shutil.ignore_patterns(".godot"))
    with open(copia / "scripts" / "unit_tests.gd", "a", encoding="utf-8") as f:
        f.write("\n\nfunc _rompe() -> void:\n\tvar x := ClaseQueNoExiste.algo()\n")
    env = godot_project._engine_env()
    godot_project._run([GODOT, "--headless", "--path", str(copia), "--import"], copia, 600, env)
    r = godot_project._run([GODOT, "--headless", "--path", str(copia), "--", "--unittest"], copia, 60, env)
    assert not r["timeout"], "se colgó en vez de fallar"
    assert r["rc"] == 3 and "KGAME_FATAL" in (r["out"] + r["err"]), (r["rc"], (r["out"] + r["err"])[-400:])
    assert "KGAME_UNITTEST" not in r["out"]


@pytest.mark.slow
@pytest.mark.skipif(not GODOT, reason="no hay Godot en esta máquina")
def test_el_ejecutable_exportado_corre_el_juego_y_falla_si_el_paquete_no_lleva_un_dato(proyecto, tmp_path):
    """El ejecutable de Linux EXPORTADO (sin el proyecto abierto) corre el juego con el robot. Control negativo: si el paquete sale sin el archivo de un nivel,
    la misma prueba tiene que fallar (si no, «exportó» solo querría decir que Godot escribió un archivo)."""
    import shutil
    out, _ = proyecto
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
    out, _ = request.getfixturevalue("proyecto")
    d = tmp_path / "juego"
    shutil.copytree(out, d, ignore=shutil.ignore_patterns(".godot", "build"))
    e = godot_project.export(d, "web", env=godot_project._engine_env())
    assert e["status"] == "pasó", e
    build = d / "build" / "web"
    shots = tmp_path / "web2d"
    res = web_boot.boot(build, shots)
    web_boot.assert_game_ran(res, shots)
    (build / "index.wasm").unlink()
    mal = web_boot.boot(build, tmp_path / "roto", timeout_ms=15_000)
    assert mal["ready_ms"] is None and mal["rc"] == 2 and mal["errors"], mal


def test_renderizador_por_destino_sin_techo():
    """G1: no se fija el renderizador más modesto; cada destino usa el que le corresponde y gl_compatibility solo si se pide."""
    from kernel_ai.game import godot_project as gp
    auto = gp.project_godot("X", "d", {}, "explore3d", "#101010")
    assert 'rendering_method="forward_plus"' in auto and 'rendering_method.mobile="mobile"' in auto and 'rendering_method.web="gl_compatibility"' in auto
    assert "msaa_3d=2" in auto and "directional_shadow/size=4096" in auto and "use_taa=true" in auto
    mob = gp.project_godot("X", "d", {}, "explore3d", "#101010", renderer="mobile")
    assert 'rendering_method="mobile"' in mob and "use_taa" not in mob and '"Mobile")' in mob
    compat = gp.project_godot("X", "d", {}, "explore3d", "#101010", renderer="gl_compatibility")
    assert 'rendering_method="gl_compatibility"' in compat and 'rendering_method.mobile="gl_compatibility"' in compat and "msaa_3d=1" in compat
    # control negativo: un nombre inventado no baja el nivel en silencio a lo modesto, vuelve a «auto»
    assert 'rendering_method="forward_plus"' in gp.project_godot("X", "d", {}, "platformer2d", "#101010", renderer="inventado")
    from kernel_ai.game.spec import GameSpec
    assert any("renderer" in e for e in GameSpec(renderer="inventado").validate()) and not any("renderer" in e for e in GameSpec(renderer="mobile").validate())
