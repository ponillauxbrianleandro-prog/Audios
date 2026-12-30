"""Pedidos con palabras para entrenar un personaje: qué entiende y qué NO inventa."""
import pytest

from kernel_ai.semantic import orders, parser as P


def test_tipo_parte_estado_y_accion():
    o = orders.parse("en 3D, brazo izquierdo de metal, transpirado, corriendo")
    assert o["type"] == "3d" and o["action"] == "correr" and o["states"] == ["transpirado"]
    assert o["materials"] == {"upperarm_R": "metal", "forearm_R": "metal"}          # su izquierda = derecha de la imagen
    assert not o["unparsed"] and any("derecha de la imagen" in u for u in o["understood"])


@pytest.mark.parametrize("texto,tipo", [("en 3D + 2D", "3d2d"), ("2d sobre 3d", "3d2d"), ("en 2D y 3D", "3d2d"), ("quiero un dibujo en 3d", "3d"),
                                        ("un dibujo", "2d"), ("como resident evil, realista", "3d"), ("que salte", None)])
def test_tipos(texto, tipo):
    assert orders.parse(texto)["type"] == tipo


@pytest.mark.parametrize("texto,materiales", [
    ("brazos de oro", {"upperarm_L": "oro", "forearm_L": "oro", "upperarm_R": "oro", "forearm_R": "oro"}),
    ("la pierna derecha mecánica", {"thigh_L": "metal", "shin_L": "metal"}),
    ("pelo de madera", {"hair": "madera"}),
    ("ropa de piedra y piel de cristal", {"clothes": "piedra", "skin": "cristal"}),
    ("todo de bronce", {"all": "bronce"}),
])
def test_materiales_por_parte(texto, materiales):
    assert orders.parse(texto)["materials"] == materiales


def test_errores_de_tipeo_negaciones_y_lo_que_no_entiende():
    o = orders.parse("trasnpirado, corrinedo, sin suciedad, con zarandajas y florpitz")
    assert o["states"] == ["transpirado"] and o["action"] == "correr" and "sucio" not in o["states"]
    # control: no se inventa nada. «florpitz» no existe (desconocida); «zarandajas» existe: según haya diccionario queda entendida o desconocida, nunca aplicada
    assert "florpitz" in o["unparsed"] and "zarandajas" in o["unparsed"] + [e["palabra"] for e in o["entendidas"]]


@pytest.mark.parametrize("texto,pide", [("en 3D realista, con render de Blender", True), ("renderizalo en blender", True),
                                        ("en 3D sin blender", False), ("en 3D sin render", False), ("en 3D", False)])
def test_el_render_con_blender_se_pide_con_palabras(texto, pide):
    assert orders.parse(texto)["blender"] is pide


def test_un_pedido_vacio_no_pide_nada():
    o = orders.parse("   ")
    assert not o["type"] and not o["materials"] and not o["states"] and not o["understood"]


# ------------------------------------------------------------------------------------- el pedido de la pantalla de producción
def test_el_parser_corrige_el_tipeo_y_lo_dice():
    r = P.parse("un caballlero con capa roja y espda corriedno")
    a = r.assets[0]
    assert a.name == "caballero" and a.params["held"] == "sword" and a.params["pose"] == "run"
    assert ("caballlero", "caballero") in r.corrected


@pytest.mark.parametrize("palabra", ["caballo", "carro", "torre"])
def test_una_palabra_de_verdad_no_se_convierte_en_otra(palabra):
    r = P.parse(f"un {palabra} verde")
    assert not r.corrected and palabra in r.unparsed + [e["palabra"] for e in r.entendidas]


def test_sin_quita_lo_que_el_tipo_trae():
    con = P.parse("un caballero").assets[0].params
    sin = P.parse("un caballero sin casco y sin espada").assets[0].params
    assert con["hat"] == "helmet" and con["held"] == "sword"                           # control: sin «sin», vienen puestos
    assert "hat" not in sin and "held" not in sin
    assert P.parse("una princesa sin pelo").assets[0].params["hair"] == "bald"
