"""La compuerta anti-primitivas rechaza figuras geométricas como arte final y deja pasar siluetas anatómicas."""
import numpy as np
import pytest

from kernel_ai.dibujo import compuerta as C
from kernel_ai.juegos import faro


def _anatomia():
    from kernel_ai.academia.tresde.construir import _grupo
    from kernel_ai.dibujo import contornos as CT
    from kernel_ai.pro3d import anatomia as A
    a = A.cargar()
    V, F = a["V"], a["f_body"]
    grupo = np.array([_grupo(a["bones"][i]) for i in a["bi"][np.arange(len(V)), a["bw"].argmax(1)]])
    k = 500 / np.ptp(V[:, 1])
    P = np.stack([(V[:, 0] - V[:, 0].min()) * k + 10, (V[:, 1].max() - V[:, 1]) * k + 10], 1).astype(np.int32)
    capas = []
    for g in sorted(set(grupo)):
        m = np.zeros((530, P[:, 0].max() + 20), bool)
        for f in F[(grupo[F] == g).sum(1) >= 2]:
            m |= CT.rellenar(m.shape, P[f])
        capas.append({"nombre": g, "mascara": m})
    return capas


def _yy_xx():
    return np.mgrid[0:200, 0:200].astype(float)


@pytest.mark.parametrize("figura", ["elipse", "cápsula", "caja", "triángulo"])
def test_una_figura_geometrica_se_rechaza_aunque_no_declare_su_origen(figura):
    y, x = _yy_xx()
    m = {"elipse": ((x - 100) / 70) ** 2 + ((y - 100) / 40) ** 2 <= 1,
         "cápsula": np.hypot(x - 40 - np.clip((x - 40) / 120, 0, 1) * 120, y - 100) <= 28 - 12 * np.clip((x - 40) / 120, 0, 1),
         "caja": (abs(x - 100) < 60) & (abs(y - 100) < 35),
         "triángulo": (y < 170) & (y > 30 + 2 * abs(x - 100))}[figura]
    assert not C.revisar([{"nombre": figura, "mascara": m}])["pasa"]


def test_la_luma_de_faro_sale_rechazada():
    r = C.revisar(C.capas_de_escena(faro.heroe()[0][1]))
    assert not r["pasa"]
    assert any(x["nombre"].startswith("adel1") for x in r["rechazadas"])
    with pytest.raises(C.ArteGeometrico):
        C.exigir(C.capas_de_escena(faro.heroe()[0][1]))


def test_una_silueta_anatomica_pasa():
    r = C.revisar(_anatomia())
    assert r["pasa"], r["rechazadas"]
    assert len(r["medidas"]) >= 6


def test_el_origen_declarado_basta_y_una_lista_vacia_no_pasa():
    capas = _anatomia()
    capas[0]["origen"] = ["capsule"]
    assert not C.revisar(capas)["pasa"]
    assert not C.revisar([])["pasa"]


def test_la_hoja_se_dibuja_desde_el_texto_y_cada_pieza_pasa_la_compuerta():
    from kernel_ai.dibujo import hoja
    from kernel_ai.dibujo.ficha import desde_texto
    f = desde_texto("se llama Vera, 12 años, campera azul, pelo rubio")
    assert f["edad"] == 21 and f["ropa"]["campera"] == "#3d5570"            # la edad nunca baja de la adulta
    c, piezas, mechones = hoja.armar(f)
    v = hoja.vista(c, 0.0)
    v.k, v.size = v.k / 4, (v.size[0] // 4, v.size[1] // 4)
    from kernel_ai.dibujo.pintor import Pintor
    p = Pintor(c, f, piezas, mechones, v)
    assert C.revisar([{"nombre": n, "mascara": m} for n, m in p.buf["enteras"].items() if n != "ojos"])["pasa"]
    img = p.pintar()
    assert img.shape == (v.size[1], v.size[0], 3) and img.std() > 0.1


def test_la_escena_3d_tiene_ojos_pelo_y_cejas_sin_abrir_blender():
    from kernel_ai.dibujo import hoja, render
    from kernel_ai.dibujo.ficha import desde_texto
    f = desde_texto("Vera")
    c, piezas, mech = hoja.armar(f)
    datos, desc = render.escena(c, f, piezas, mech)
    assert len(datos["pelo_n"]) > 10000 and len(datos["cejas_n"]) > 500 and "iris_L_V" in datos and "cornea_R_V" in datos
    assert datos["pelo_n"].sum() == len(datos["pelo_p"]) == len(datos["pelo_r"]) == len(datos["pelo_c"])
    assert all(np.isfinite(v).all() for k, v in datos.items() if v.dtype.kind == "f")
    assert {d["material"] for d in desc} >= {"piel", "cuero", "lona", "sarga", "punto"}


def test_un_acabado_inventado_se_rechaza(tmp_path):
    from kernel_ai.core.errors import UserError
    from kernel_ai.dibujo import hoja
    with pytest.raises(UserError):
        hoja.producir("Vera", tmp_path, acabado="acuarela-magica")
