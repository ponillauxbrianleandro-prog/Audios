"""El protagonista como modelo 3D con esqueleto, y el pedido de un juego en tercera persona."""
import json
import struct

import numpy as np

from kernel_ai.dibujo import modelo
from kernel_ai.dibujo.ficha import desde_texto
from kernel_ai.juegos.crear import pide_3d


def test_el_glb_tiene_esqueleto_pesos_y_animaciones_que_mueven(tmp_path):
    r = modelo.exportar(desde_texto("Vera, exploradora de 31 años, campera verde oliva y botas"), tmp_path / "h.glb")
    datos = (tmp_path / "h.glb").read_bytes()
    assert datos[:4] == b"glTF" and len(datos) == r["bytes"]
    largo = struct.unpack("<I", datos[12:16])[0]
    d = json.loads(datos[20:20 + largo])
    binario = datos[28 + largo:]
    assert len(d["skins"][0]["joints"]) == len(modelo.HUESOS) == 21 and {a["name"] for a in d["animations"]} == {"reposo", "caminar", "correr", "saltar", "apuntar", "disparar", "herida", "morir"}

    def leer(i, tipo, ancho):
        a = d["accessors"][i]
        v = d["bufferViews"][a["bufferView"]]
        return np.frombuffer(binario, tipo, a["count"] * ancho, v["byteOffset"]).reshape(-1, ancho)

    for prim in d["meshes"][0]["primitives"]:
        w = leer(prim["attributes"]["WEIGHTS_0"], np.float32, 4)
        assert np.allclose(w.sum(1), 1, atol=1e-4) and leer(prim["attributes"]["JOINTS_0"], np.uint16, 4).max() < len(modelo.HUESOS)
        assert "NORMAL" in prim["attributes"]
    con_relieve = [m for m in d["materials"] if "normalTexture" in m]
    assert len(con_relieve) >= 6 and all("TEXCOORD_0" in p["attributes"] for p in d["meshes"][0]["primitives"] if "normalTexture" in d["materials"][p["material"]])
    assert any(m.get("alphaMode") == "MASK" for m in d["materials"])
    muslo = d["skins"][0]["joints"][modelo.HUESOS.index("muslo_L")]
    giros = {}
    for a in d["animations"]:
        c = next(c for c in a["channels"] if c["target"] == {"node": muslo, "path": "rotation"})
        giros[a["name"]] = np.ptp(leer(a["samplers"][c["sampler"]]["output"], np.float32, 4), axis=0).max()
    assert giros["correr"] > giros["caminar"] > 0.1 > giros["reposo"]              # quieto no mueve las piernas


def test_al_apuntar_las_dos_manos_quedan_juntas_al_frente(tmp_path):
    c, _ = modelo.piezas_3d(desde_texto("Vera"))
    juntas = {a: c.M[c.a["index"][de]][:, :3] @ c.a["head"][c.a["index"][de]] + c.M[c.a["index"][de]][:, 3] for de, a in modelo.DE_ANATOMIA.items()}
    g = {}
    modelo._empunar(g, juntas, 0.0)

    def mano(lado):                                    # posición de la muñeca con las rotaciones puestas (hombro -> codo -> mano)
        arriba = g[f"brazo_{lado}"]
        codo = juntas[f"brazo_{lado}"] + arriba @ (juntas[f"antebrazo_{lado}"] - juntas[f"brazo_{lado}"])
        return codo + arriba @ g[f"antebrazo_{lado}"] @ (juntas[f"mano_{lado}"] - juntas[f"antebrazo_{lado}"])

    ancho = np.linalg.norm(juntas["brazo_L"] - juntas["brazo_R"])
    assert np.linalg.norm(mano("L") - mano("R")) < 0.45 * ancho            # juntas en el arma
    assert min(mano("L")[2] - juntas["brazo_L"][2], mano("R")[2] - juntas["brazo_R"][2]) > ancho        # bien adelante
    reposo = np.linalg.norm(juntas["mano_L"] - juntas["mano_R"])
    assert reposo > ancho                                                   # control: sin empuñar, las manos cuelgan separadas


def test_solo_un_pedido_en_3d_arma_el_juego_en_3d():
    assert pide_3d(["una aventura en tercera persona"]) and pide_3d(["juego 3D de ruinas"])
    assert not pide_3d(["un juego de plataformas con doble salto"])
