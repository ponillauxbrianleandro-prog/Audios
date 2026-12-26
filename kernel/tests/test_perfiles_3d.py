"""`tools/perfiles_3d.py` regenera la evidencia de los perfiles de 3D de cuerpo (IoU de costado contra mallas humanas reales + guarda de plausibilidad en los dibujos). Se prueba con una configuración chica
(2 cuerpos, 1 cabeza grande) y con un CONTROL NEGATIVO: el 3D sin grosor (`control_plano`) tiene que salir mal en el costado, si no la medida no distingue nada."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
CHICO = dict(cuerpos=("hombre_robusto", "mujer_robusta"), no_vistos=("mujer_robusta",), cabezas=(2.4,))


@pytest.fixture(scope="module")
def P():
    spec = importlib.util.spec_from_file_location("perfiles_3d", ROOT / "tools" / "perfiles_3d.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def corrida(P, tmp_path_factory):
    salida = tmp_path_factory.mktemp("perfiles")
    doc = P.medir(salida, solo=("inflado", "control_plano"), con_hoja=True, yaws_hoja=(0, 90), **CHICO)
    return salida, doc


def test_escribe_el_json_y_la_hoja_con_lo_que_se_midio(corrida):
    salida, doc = corrida
    leido = json.loads((salida / "perfiles_medidos.json").read_text(encoding="utf-8"))
    assert leido["commit_medido"] and set(leido["constructores"]) == {"inflado", "control_plano"}
    assert leido["no_vistos"] == ["mujer_robusta"] and leido["fuente_de_la_malla"]["licencia_de_los_datos"].startswith("CC0")
    r = leido["constructores"]["inflado"]
    assert set(r["iou_media_en_no_vistos"]) == {"90", "60", "45", "30"} and len(r["grosor_por_altura"]) == 40 and set(r["cabeza_grande_en_hombre_robusto"]) == {"1.0", "2.4"}
    assert set(r["dibujos"]) == {"vaquera", "soldado"} and r["dibujos"]["vaquera"]["violaciones"] == []
    with Image.open(salida / "hoja_dibujos_perfiles.png") as im:
        assert 4 * 400 <= im.size[1] <= 4 * 560 and im.size[0] >= 2 * 300             # 4 filas (2 dibujos x 2 constructores) de ≈ 460 px, 2 ángulos
        assert im.convert("L").getextrema()[0] < 100                                   # algo se dibujó (no es una hoja en blanco)


def test_el_3d_plano_sale_mal_en_el_costado_y_el_inflado_no(corrida):
    """Control negativo: sin grosor el costado desaparece (IoU a 90° ≈ 0); la medida tiene que poder fallar."""
    _, doc = corrida
    bien, mal = doc["constructores"]["inflado"], doc["constructores"]["control_plano"]
    assert bien["iou_media_en_no_vistos"]["90"] > 0.6 > 0.1 > mal["iou_media_en_no_vistos"]["90"]
    assert mal["error_medio_por_altura"] > 0.9 > 0.3 > bien["error_medio_por_altura"]
    assert mal["cabeza_grande_en_hombre_robusto"]["2.4"]["iou_90"] < 0.1 < bien["cabeza_grande_en_hombre_robusto"]["2.4"]["iou_90"]


def test_resumen_lista_cada_constructor_con_sus_cifras(P, corrida):
    _, doc = corrida
    txt = P.resumen(doc)
    lineas = txt.splitlines()
    assert lineas[0].startswith("commit ") and "mujer_robusta" in lineas[0]
    assert [l.split()[0] for l in lineas[2:]] == ["inflado", "control_plano"]
    assert f"{doc['constructores']['inflado']['iou_media_en_no_vistos']['90']:.3f}" in lineas[2]


def test_un_constructor_inexistente_se_rechaza_y_no_escribe_nada(P, tmp_path):
    with pytest.raises(SystemExit) as e:
        P.medir(tmp_path / "x", solo=("no_existe",), con_hoja=False, **CHICO)
    assert "no_existe" in str(e.value)
    assert not list((tmp_path / "x").glob("*.json"))


def test_la_linea_de_comandos_rapida_anda_sin_hoja(P, tmp_path, capsys):
    assert P.main([str(tmp_path / "r"), "--rapido", "--sin-hoja", "--solo", "inflado"]) == 0
    assert (tmp_path / "r" / "perfiles_medidos.json").exists() and not (tmp_path / "r" / "hoja_dibujos_perfiles.png").exists()
    assert "inflado" in capsys.readouterr().out
