"""El recetario técnico: bien formado, y cada efecto apunta a algo que el dibujante usa de verdad."""
import pytest

from kernel_ai.dibujo import facs, luz, medios
from kernel_ai.dibujo.cuerpo import EXPRESIONES, POSES
from kernel_ai.dibujo.ficha import desde_texto
from kernel_ai.dibujo.hoja import ACABADOS
from kernel_ai.lengua import glosario as G

GRADOS = {"blanco y negro", "sepia", "desaturado", "saturado", "cálido", "frío", "teal and orange", "pastel"}


def test_el_recetario_es_grande_y_cada_efecto_es_valido():
    from kernel_ai.pro3d import anatomia as A
    t = G.terminos()
    assert len(t) >= 800 and sum(1 for d in t if d["efecto"]) >= 150
    assert len({G.plano(d["es"]) for d in t}) == len(t)
    rasgos = {k[6:].rsplit("_", 2)[0] for k in A.cargar() if k.startswith("morph_")}
    validos = {"luz": set(luz.ESQUEMAS), "acabado": set(ACABADOS), "grado": GRADOS, "expresion": set(EXPRESIONES), "camara.encuadre": set(luz.ENCUADRES),
               "pelo.largo": {"corto", "hombros", "largo"}, "medio": set(medios.MEDIOS), "pose": set(POSES), "ropa.largo_campera": {"cadera", "muslo", "rodilla"}}
    numericos = {"camara.elevacion", "camara.giro", "camara.focal", "linea.grosor", "cel.bandas", "pecas", "desgaste", "pelo.onda", "pelo.volumen",
                 "brillo_ojos", "humedad", "pelo.raiz_hasta", "pelo.nacimiento", "pelo.despeinado", "fondo.objetos"} | {f"au.{u}" for u in facs.NOMBRES}
    colores = {"piel", "ojos", "pelo.raiz", "pelo.puntas"} | {f"ropa.{p}" for p in desde_texto("")["ropa"]}
    for d in t:
        for k, v in (d["efecto"] or {}).items():
            if k.startswith("rasgos."):
                assert k[7:] in rasgos and -1 <= v <= 1, (d["es"], k, v)
            elif k in numericos:
                assert isinstance(v, float), (d["es"], k, v)
            elif k in validos:
                assert v in validos[k], (d["es"], k, v)
            elif k in colores:
                assert isinstance(v, str) and len(v) == 7 and v.startswith("#"), (d["es"], k, v)
            else:
                raise AssertionError(f"{d['es']}: el dibujante no usa «{k}»")


@pytest.mark.parametrize("pedido,clave,valor", [("al atardecer", "luz", "atardecer"), ("estilo anime", "acabado", "cel"), ("en blanco y negro", "grado", "blanco y negro"),
                                                 ("con ojos ámbar", "ojos", "#b3812f"), ("enojada", "expresion", "enojada")])
def test_un_termino_cambia_la_ficha_y_sin_el_no(pedido, clave, valor):
    assert desde_texto("Vera " + pedido).get(clave) == valor and desde_texto("Vera").get(clave) != valor


def test_buscar_encuentra_por_cualquier_idioma_y_por_explicacion():
    assert any(d["es"] == "contraluz" for d in G.buscar("rim light"))
    assert any(d["es"] == "contraluz" for d in G.buscar("recorta la silueta"))
    assert not G.buscar("zzzz inexistente") and all(d["efecto"] for d in G.buscar(con_efecto=True))
    # Wikipedia, o la documentación técnica de donde sale la técnica de retrato
    permitidas = ("https://en.wikipedia.org/wiki/", "https://docs.unity3d.com/", "https://manual.reallusion.com/", "https://renderman.pixar.com/",
                  "https://yelzkizi.org/", "https://scienceinsights.org/")
    assert all(u.startswith(permitidas) for u in G.fuentes().values())


def test_los_esquemas_de_luz_y_el_etalonaje_se_distinguen():
    import numpy as np
    from PIL import Image
    assert luz.esquema({"luz": "noche"}) != luz.esquema({}) and not np.allclose(luz.direccion({"luz": "lateral"}), luz.direccion({}))
    im = Image.new("RGB", (4, 4), (200, 100, 50))
    gris = np.asarray(luz.etalonar(im, "blanco y negro"))
    assert (gris[..., 0] == gris[..., 2]).all() and luz.etalonar(im, None) is im
