"""Generador de juegos «coleccionista»: GameSpec, contenido/tema/textos deterministas, exportador Rojo y verificación con las herramientas reales."""
import json
import random
import shutil
import subprocess

import pytest

from kernel_ai.game import collector, rojo
from kernel_ai.game.spec import GameSpec

PALETTE = ["#e0a85a", "#3b2f55", "#f6ecd0", "#7ab8a0", "#c0553a"]


def spec(**kw) -> GameSpec:
    base = dict(name="Jardín de Luz", seed=7, palette=PALETTE, style_name="prueba")
    base.update(kw)
    return GameSpec(**base)


# ───────────────────────────────────────────────────────────── GameSpec
def test_spec_valida_por_defecto_y_viaja_como_json():
    s = spec()
    assert s.validate() == []
    back = GameSpec.from_dict(json.loads(json.dumps(s.to_dict())))
    assert back == s
    # claves desconocidas (de una versión futura) no rompen la lectura
    assert GameSpec.from_dict({**s.to_dict(), "campo_nuevo": 1}) == s


@pytest.mark.parametrize("campo, valor", [("name", "  "), ("name", "x" * 61), ("archetype", "carreras"), ("lang", "fr"), ("platform", "playstation"),
                                          ("palette", ["rojo"]), ("palette", ["#12345"]), ("palette", [{"color": "#ffffff"}]), ("codes", [{"code": "ab", "reward": {}}]),
                                          ("codes", [{"code": "VALIDO", "reward": "mucho"}])])
def test_spec_rechaza_valores_invalidos(campo, valor):
    errs = spec(**{campo: valor}).validate()
    assert errs, f"{campo}={valor!r} debería ser inválido"
    assert any(campo in e for e in errs)


def test_exportar_o_generar_con_spec_invalida_falla_con_mensaje(tmp_path):
    with pytest.raises(ValueError, match="lang"):
        collector.generate(spec(lang="fr"))
    with pytest.raises(ValueError, match="platform"):
        rojo.export_collector(spec(platform="atari"), tmp_path / "x")
    assert not (tmp_path / "x").exists(), "no debe crear nada si la especificación es inválida"


def test_afinado_rechaza_claves_y_formas_desconocidas():
    assert any("rebirthGrwoth" in e for e in spec(tuning={"rebirthGrwoth": 5}).validate()), "una errata en el afinado no puede ignorarse en silencio"
    assert any("zoneCost" in e for e in spec(tuning={"zoneCost": [0, 1, 2]}).validate()), "una lista con otra longitud rompería el contenido"
    assert any("rebirthBase" in e for e in spec(tuning={"rebirthBase": "mucho"}).validate())
    assert spec(tuning={"rebirthBase": 30000, "zoneCost": [0, 1, 2, 3]}).validate() == []


# ───────────────────────────────────────────────────────────── determinismo y variación
def test_generar_es_determinista_byte_a_byte():
    a, b = collector.generate(spec()), collector.generate(spec())
    assert a == b and set(a) == {"src/shared/Content.luau", "src/shared/Theme.luau", "src/shared/Strings.luau", "src/shared/AssetIds.luau"}
    assert all(t.startswith("--!nocheck") for t in a.values())


def test_otra_semilla_o_paleta_o_idioma_cambian_lo_que_corresponde():
    base = collector.generate(spec())
    assert collector.generate(spec(seed=8))["src/shared/Content.luau"] != base["src/shared/Content.luau"], "la semilla cambia nombres/genomas/trazado"
    otra = collector.generate(spec(palette=["#2255cc", "#ffffff", "#101820"]))
    assert otra["src/shared/Theme.luau"] != base["src/shared/Theme.luau"], "la paleta cambia el tema"
    assert otra["src/shared/Strings.luau"] == base["src/shared/Strings.luau"], "la paleta no toca los textos"
    en = collector.generate(spec(lang="en"))
    assert en["src/shared/Content.luau"] != base["src/shared/Content.luau"] and en["src/shared/Theme.luau"] == base["src/shared/Theme.luau"]
    assert en["src/shared/Strings.luau"] == base["src/shared/Strings.luau"], "Strings lleva ambos idiomas"


def test_contenido_es_de_un_solo_idioma_y_textos_tienen_ambos_con_las_mismas_claves():
    es, en = collector.build_content(spec()), collector.build_content(spec(lang="en"))
    assert es["lang"] == "es" and en["lang"] == "en"
    assert [z["id"] for z in es["zones"]] == [z["id"] for z in en["zones"]], "los ids no dependen del idioma"
    assert es["zones"][0]["name"] != en["zones"][0]["name"]
    st = collector.build_strings(spec())
    assert set(st["es"]) == set(st["en"])
    assert set(st["es"]["err"]) == set(st["en"]["err"])


def test_afinado_cambia_la_economia_y_nada_mas():
    base = collector.build_content(spec())
    fuerte = collector.build_content(spec(tuning={"rebirthBase": 99000, "zoneCost": [0, 9000, 99000, 999000]}))
    assert fuerte["rebirth"]["baseCoins"] == 99000 and base["rebirth"]["baseCoins"] != 99000
    assert [z["unlock"]["coins"] for z in fuerte["zones"]] == [0, 9000, 99000, 999000]
    assert [w["id"] for w in fuerte["wisps"]] == [w["id"] for w in base["wisps"]]


# ───────────────────────────────────────────────────────────── tema: legibilidad garantizada para cualquier paleta
def test_contraste_de_la_interfaz_con_paletas_al_azar():
    r = random.Random(11)
    peor = {}
    for _ in range(120):
        pal = ["#%06x" % r.randrange(1 << 24) for _ in range(r.randint(1, 6))]
        t = collector.build_theme(spec(palette=pal))
        u = t["ui"]
        pares = {"texto/panel": (u["text"], u["panel"], 7), "texto/panel2": (u["text"], u["panel2"], 7), "texto/fondo": (u["text"], u["bg"], 7), "sub/panel": (u["sub"], u["panel"], 4.5),
                 "bueno/panel": (u["good"], u["panel"], 4.5), "texto/principal": (u["text"], u["accent"], 3.5), "texto/alterno": (u["text"], u["accent2"], 3.5),
                 "texto/peligro": (u["text"], u["bad"], 3.5)}
        for z, c in t["zones"].items():
            pares[f"acento {z}/panel"] = (c["accent"], u["panel"], 4.5)
        for k, (a, b, minimo) in pares.items():
            ratio = collector.contrast(a, b)
            peor[k] = min(peor.get(k, 99), ratio)
            assert ratio >= minimo, f"{k}: {ratio:.2f} < {minimo} con la paleta {pal}"
    assert len(peor) >= 11


def test_control_negativo_del_contraste():
    """El verificador de contraste tiene que poder fallar: blanco sobre blanco es 1:1, blanco sobre negro 21:1."""
    assert collector.contrast([255, 255, 255], [255, 255, 255]) == pytest.approx(1.0)
    assert collector.contrast([255, 255, 255], [0, 0, 0]) == pytest.approx(21.0)


def test_paletas_vacias_o_extremas_dan_un_tema_completo():
    for pal in ([], ["#000000"], ["#ffffff"], ["#ff0000", "#00ff00", "#0000ff"], [{"hex": "#808080", "weight": 5}]):
        t = collector.build_theme(spec(palette=pal))
        assert set(t) == {"ui", "zones", "hub", "lighting"} and set(t["zones"]) == set(collector.ZONE_IDS)
        for c in t["ui"].values():
            assert len(c) == 3 and all(0 <= v <= 255 for v in c)


# ───────────────────────────────────────────────────────────── exportador
def test_exportar_escribe_un_proyecto_completo_con_huellas(tmp_path):
    out = tmp_path / "juego"
    rep = rojo.export_collector(spec(), out, format=False)
    assert rep["title"] == "Jardín de Luz" and rep["format"] == {"ran": False}
    meta = json.loads((out / "kernel-game.json").read_text(encoding="utf-8"))
    assert meta["archetype"] == "collector" and meta["spec"]["name"] == "Jardín de Luz"
    for rel in ("default.project.json", "README.md", "src/shared/Content.luau", "src/server/Main.server.luau", "src/client/Hud.client.luau", "tests/run.luau", "selene.toml", "stylua.toml"):
        assert (out / rel).is_file(), rel
    for rel, sha in meta["files"].items():
        assert rojo._sha(out / rel) == sha, f"la huella de {rel} no coincide"
    proj = json.loads((out / "default.project.json").read_text(encoding="utf-8"))
    assert proj["name"] == "Jardín de Luz" and proj["tree"]["ReplicatedStorage"]["Shared"]["$path"] == "src/shared"
    # no se llevan cachés ni binarios de compilación de la plantilla
    assert not list(out.rglob("__pycache__")) and not list(out.rglob("*.rbxl"))


def test_exportar_dos_veces_es_identico_y_no_borra_archivos_ajenos(tmp_path):
    out = tmp_path / "juego"
    out.mkdir()
    (out / "mis_notas.txt").write_text("no tocar", encoding="utf-8")
    rojo.export_collector(spec(), out, format=False)
    a = {p.relative_to(out).as_posix(): p.read_bytes() for p in out.rglob("*") if p.is_file()}
    rojo.export_collector(spec(), out, format=False)
    b = {p.relative_to(out).as_posix(): p.read_bytes() for p in out.rglob("*") if p.is_file()}
    assert a == b and b["mis_notas.txt"] == b"no tocar"


def test_la_plantilla_no_incluye_archivos_temporales_de_desarrollo():
    nombres = {p.name for p in rojo.TEMPLATE.rglob("*") if p.is_file()}
    assert not {n for n in nombres if n.startswith("_")}, "archivos temporales en la plantilla: " + ", ".join(sorted(n for n in nombres if n.startswith("_")))
    assert not any(n.endswith((".rbxl", ".rbxlx", ".pyc")) for n in nombres)


# ───────────────────────────────────────────────────────────── verificación con las herramientas reales (Rojo, Lune, StyLua, Selene)
HERRAMIENTAS = {n: rojo.find_tool(n) for n in ("rojo", "lune", "stylua", "selene")}
faltan = [n for n, p in HERRAMIENTAS.items() if not p]


@pytest.mark.slow
@pytest.mark.skipif(bool(faltan), reason=f"faltan herramientas de Roblox en este equipo: {faltan} (engine/bootstrap.sh las instala)")
def test_proyecto_exportado_pasa_rojo_lune_stylua_y_selene(tmp_path):
    out = tmp_path / "juego"
    rep = rojo.export_collector(spec(), out)
    assert rep["format"]["ok"], rep["format"]
    for fmt in ("rbxl", "rbxlx"):
        r = subprocess.run([HERRAMIENTAS["rojo"], "build", "-o", f"juego.{fmt}"], cwd=out, capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, r.stderr
        assert (out / f"juego.{fmt}").stat().st_size > 20_000
    r = subprocess.run([HERRAMIENTAS["lune"], "run", "tests/run"], cwd=out, capture_output=True, text=True, timeout=900)
    resumen = [l for l in r.stdout.splitlines() if l.startswith("RESULT")]
    assert r.returncode == 0 and resumen and "failed=0" in resumen[-1], r.stdout[-2500:] + r.stderr[-800:]
    r = subprocess.run([HERRAMIENTAS["stylua"], "--check", "."], cwd=out, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-800:] + r.stderr[-400:]
    r = subprocess.run([HERRAMIENTAS["selene"], "."], cwd=out, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-500:]


@pytest.mark.slow
@pytest.mark.skipif(bool(faltan), reason=f"faltan herramientas de Roblox en este equipo: {faltan}")
def test_dos_juegos_distintos_pasan_el_mismo_conjunto_de_pruebas(tmp_path):
    """El generador no está pegado a una sola semilla/paleta/idioma: un juego en inglés con otra paleta también tiene que pasar todo."""
    out = tmp_path / "game_en"
    rojo.export_collector(spec(name="Skyward Glow", lang="en", seed=99, palette=["#2255cc", "#f2f2f2", "#101820", "#d93f6a"]), out)
    r = subprocess.run([HERRAMIENTAS["lune"], "run", "tests/run"], cwd=out, capture_output=True, text=True, timeout=900)
    resumen = [l for l in r.stdout.splitlines() if l.startswith("RESULT")]
    assert r.returncode == 0 and resumen and "failed=0" in resumen[-1], r.stdout[-2500:] + r.stderr[-800:]
