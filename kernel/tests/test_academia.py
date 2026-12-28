"""La Academia: la escalera completa sale idéntica sin usar la referencia, y cada control falla cuando tiene que fallar.

Casi todo corre sin los modelos grandes (`ojos=False`): las partes salen de las familias de color. Lo que necesita los ojos se salta si no están."""
from __future__ import annotations

import ast
import json

import numpy as np
import pytest
from PIL import Image

from kernel_ai.academia import diagnostico, escalera, juez, lienzo, sello, visor
from kernel_ai.academia.alumno import Alumno
from kernel_ai.academia.cerebro import Cerebro
from kernel_ai.academia.cuaderno import Cuaderno
from kernel_ai.core.errors import UserError
from tests import originales


@pytest.fixture(scope="module")
def datos(tmp_path_factory):
    d = tmp_path_factory.mktemp("academia")
    rutas = originales.generar(d / "originales")
    return d, {p.stem: p for p in rutas}


def _correr(d, ref, nombre, *, cerebro=None, alumno=None, ojos=False, hasta=8):
    cer = cerebro or Cerebro(d / f"{nombre}_cerebro.json")
    al = alumno(cer) if alumno else Alumno(cer, ojos=ojos)
    e = escalera.Escalera(ref, carpeta=d / nombre, cerebro=cer, alumno=al, ojos=ojos)
    return e, e.correr(hasta=hasta)


def _img(p):
    return np.asarray(Image.open(p).convert("RGB"))


# ------------------------------------------------------------------------------------------------------------------ la escalera
@pytest.fixture(scope="module")
def corrida(datos):
    d, ref = datos
    return (d, ref) + _correr(d, ref["pixel_exploradora"], "base")


def test_escalera_entera_sale_identica_y_sin_la_referencia(corrida):
    d, ref, e, est = corrida
    assert est["estado"] == "aprobado", est.get("motivo")
    assert [h["nivel"] for h in est["historia"]] == [1, 2, 3, 4, 5, 6, 7, 8]
    assert np.array_equal(_img(e.carpeta / est["entrega"]), _img(ref["pixel_exploradora"]))
    assert est["sello"]["ok"] and len(set(est["sello"]["corridas"].values())) == 1
    a_ciegas = est["historia"][-1]
    assert a_ciegas["miradas"] == 0 and a_ciegas["registro"] == []
    assert est["historia"][0]["parecido_pct"] == 100.0
    assert est["cuaderno"]["ok"] and est["cuaderno"]["puntual"] < 0.08
    assert len(est["etapas"]) >= 3


def test_el_cuaderno_solo_alcanza_para_redibujar(corrida):
    _, ref, e, est = corrida
    cu = Cuaderno.de_dict(json.loads((e.carpeta / "cuaderno.json").read_text(encoding="utf-8")))
    assert np.array_equal(cu.dibujar(), _img(ref["pixel_exploradora"]))
    assert not {"pixels", "bitmap", "imagen", "data"} & set(json.dumps(cu.a_dict()).replace('"', " ").split())


def test_lo_aprendido_hace_mirar_menos_y_anotar_menos(datos):
    d, ref = datos
    _, sin = _correr(d, ref["pixel_guardia"], "guardia_nueva")
    cer = Cerebro(d / "entrenado.json")
    _correr(d, ref["pixel_exploradora"], "entrena", cerebro=cer)
    assert "partes" in cer.hipotesis_contorno() and ("sombra", -1, -1, 2) in cer.hipotesis_sombra()[:6]
    _, con = _correr(d, ref["pixel_guardia"], "guardia_aprendida", cerebro=cer)
    assert sin["estado"] == con["estado"] == "aprobado"
    miradas = lambda e: sum(h["miradas"] or 0 for h in e["historia"])                      # noqa: E731
    assert miradas(con) < miradas(sin), (miradas(con), miradas(sin))
    assert con["cuaderno"]["bytes"] < sin["cuaderno"]["bytes"]
    assert any(n.startswith(("sombra", "luz", "brillo")) for n in con["historia"][0]["hecho"]["reglas"])
    assert [c["estado"] for c in cer.repaso(2)] == ["igual", "igual"]


# ------------------------------------------------------------------------------------------------------------------ controles negativos
class Olvidadizo(Alumno):
    """Pierde las formas de sombreado justo después de aprender: tiene que fallar más arriba, reconocerlo y volver."""

    def rendir(self, cfg, v, cu):
        if cfg["n"] == 2 and not getattr(self, "ya", False):
            self.ya = True
            for nota in [n for n in cu.notas if n["etapa"] == "sombras"][::2]:
                cu.quitar(nota)
            return cu.dibujar(), {"olvido": True}
        return super().rendir(cfg, v, cu)


def test_si_olvida_falla_reconoce_vuelve_y_corrige(datos):
    d, ref = datos
    e, est = _correr(d, ref["pixel_exploradora"], "olvidadizo", alumno=lambda c: Olvidadizo(c, ojos=False))
    assert est["estado"] == "aprobado"
    fallo = next(h for h in est["historia"] if not h.get("verde", True))
    assert fallo["nivel"] == 2 and fallo["errores"]["pixeles"] > 0 and fallo["errores"]["sin_reconocer"] == 0
    assert fallo["errores"]["origen"] <= 2
    assert np.array_equal(_img(e.carpeta / est["entrega"]), _img(ref["pixel_exploradora"]))


class Miope(Olvidadizo):
    """Reconoce un solo error: el juez le dice que faltan (sin decirle dónde)."""

    def reconocer(self, ref, dibujo, modo):
        return super().reconocer(ref, dibujo, modo)[:1]


def test_no_puede_dejar_errores_sin_reconocer(datos):
    d, ref = datos
    _, est = _correr(d, ref["pixel_exploradora"], "miope", alumno=lambda c: Miope(c, ojos=False))
    fallo = next(h for h in est["historia"] if not h.get("verde", True))
    assert fallo["errores"]["sin_reconocer_al_principio"] > 0 and fallo["errores"]["sin_reconocer"] == 0
    assert est["estado"] == "aprobado"


class Tramposo(Alumno):
    def rendir(self, cfg, v, cu):
        with open(self.ref, "rb") as f:                        # abre la imagen por su cuenta
            f.read()
        return super().rendir(cfg, v, cu)


def test_el_tramposo_queda_anulado(datos):
    d, ref = datos

    def alumno(c):
        a = Tramposo(c, ojos=False)
        a.ref = ref["pixel_exploradora"]
        return a

    e, est = _correr(d, ref["pixel_exploradora"], "tramposo", alumno=alumno)
    assert est["estado"] == "trampa" and not (e.carpeta / "entrega").exists()


class Trabado(Alumno):
    """Siempre pierde lo mismo y no aprende a corregirlo: se informa que está trabado, sin entregar."""

    def rendir(self, cfg, v, cu):
        dib, hecho = super().rendir(cfg, v, cu)
        dib = dib.copy()
        dib[0, 0] = (dib[0, 0] + 40) % 255
        return dib, hecho


def test_trabado_no_entrega(datos):
    d, ref = datos
    e, est = _correr(d, ref["pixel_exploradora"], "trabado", alumno=lambda c: Trabado(c, ojos=False))
    assert est["estado"] == "atascado" and not (e.carpeta / "entrega").exists()


def test_el_visor_respeta_el_presupuesto(datos):
    _, ref = datos
    v = visor.abrir_local(ref["pixel_exploradora"], ojos=False)
    v.empezar(2)
    with pytest.raises(UserError, match="entera"):
        v.ver_todo()
    with pytest.raises(UserError, match="a lo sumo"):
        v.mirar([0, 0, v.w, v.h])
    v.empezar(5)
    for i in range(6):
        v.mirar([0, 0, 10, 10])
    with pytest.raises(UserError, match="terminaron"):
        v.mirar([0, 0, 10, 10])
    v.empezar(8)
    for pedido in (lambda: v.mirar([0, 0, 5, 5]), v.vistazo, v.posiciones, v.ver_todo, v.revelar):
        with pytest.raises(UserError):
            pedido()
    v.empezar(1)
    v.juzgar(v.ver_todo())
    with pytest.raises(UserError, match="pasó"):
        v.revelar()


def test_un_pixel_distinto_no_es_verde():
    im = originales.pixel_exploradora().px
    otra = im.copy()
    otra[10, 10] ^= 1
    v = juez.juzgar(im, otra, "pixel")
    assert not v["verde"] and v["cifras"]["pixeles_distintos"] == 1 and v["parecido_pct"] < 100


def test_copiar_de_a_un_punto_es_calcar():
    im = originales.pixel_exploradora().px[:40, :40]
    cu = Cuaderno((40, 40), "pixel")
    for y in range(40):
        for x in range(40):
            cu.anotar("detalle", ["detalle", [[[x, y], [x + 1, y], [x + 1, y + 1], [x, y + 1]]], cu.color(im[y, x])])
    assert np.array_equal(cu.dibujar(), im)
    r = cu.validar()
    assert not r["ok"] and r["puntual"] > 0.9 and "calcar" in r["problemas"][0]


@pytest.mark.parametrize("op", [["pegar", [1, 2, 3]], ["forma", 0, [[[0, 0], [1, 1]]], 0], ["detalle", "AAAA", 0], ["fondo", 99], ["forma", 0, [[[0, 0], [9999, 0], [0, 9]]], 0]])
def test_el_lienzo_no_acepta_cosas_raras(op):
    with pytest.raises(UserError):
        lienzo.validar([16, 16], [[0, 0, 0]], [op])


def test_el_lienzo_no_importa_nada_que_lea_imagenes(tmp_path):
    assert sello.revisar_lienzo() == []
    malo = tmp_path / "lienzo_malo.py"
    malo.write_text("from PIL import Image\nimport numpy\nimg = Image.open('ref.png')\n", encoding="utf-8")
    faltas = sello.revisar_lienzo(malo)
    assert any("PIL" in f for f in faltas) and any("open" in f for f in faltas)


def test_visor_en_otro_proceso_igual_que_local(datos):
    _, ref = datos
    a, b = visor.VisorProceso(ref["pixel_guardia"], ojos=False), visor.abrir_local(ref["pixel_guardia"], ojos=False)
    try:
        assert a.info() == b.info()
        for v in (a, b):
            v.empezar(3)
        assert np.array_equal(a.mirar([4, 4, 20, 20]), b.mirar([4, 4, 20, 20]))
        with pytest.raises(UserError, match="terminaron|a lo sumo|no"):
            a.ver_todo()
    finally:
        a.cerrar()


def test_origen_del_error_es_el_nivel_que_lo_pinto():
    cu = Cuaderno((8, 8), "pixel")
    cu.anotar("fondo", ["fondo", cu.color((0, 0, 0))], nivel=1)
    cu.anotar("detalle", ["detalle", [[[1, 1], [4, 1], [4, 4], [1, 4]]], cu.color((200, 0, 0))], nivel=3)
    mal = np.zeros((8, 8), bool)
    mal[2, 2] = True
    assert diagnostico.origen(cu, mal, 8) == 3
    mal[:] = False
    mal[7, 7] = True
    assert diagnostico.origen(cu, mal, 8) == 1
    assert diagnostico.cajas_de(mal) == [[6, 6, 8, 8]]


def test_arte_limpio_saca_el_ruido_del_jpeg(tmp_path):
    im = originales.pixel_exploradora().px
    p = tmp_path / "ruidoso.jpg"
    Image.fromarray(im).save(p, quality=92, subsampling=0)
    crudo = np.asarray(Image.open(p).convert("RGB"))
    limpio, info = juez.limpiar_arte(crudo)
    assert info["limpiado"] and info["colores_limpios"] < info["colores"]
    cerca = (np.abs(limpio.astype(int) - im.astype(int)).max(-1) <= 6).mean()
    crudo_cerca = (np.abs(crudo.astype(int) - im.astype(int)).max(-1) <= 6).mean()
    assert cerca > 0.95 and cerca > crudo_cerca + 0.08, (cerca, crudo_cerca)
    assert juez.limpiar_arte(im)[1]["limpiado"] is False          # sin ruido no se toca


def test_modulos_del_alumno_no_leen_archivos():
    """El alumno, lo que observa y cómo dibuja no tienen ninguna llamada que abra archivos (solo el visor lee la referencia)."""
    from kernel_ai.academia import alumno, observar, pintura, pixel
    for m in (alumno, observar, pixel, pintura):
        arbol = ast.parse(open(m.__file__, encoding="utf-8").read())
        llamadas = {getattr(n.func, "id", getattr(n.func, "attr", "")) for n in ast.walk(arbol) if isinstance(n, ast.Call)}
        assert not llamadas & {"open", "load_rgb", "load_rgba", "open_image", "imread", "read_bytes", "read_text"}, (m.__name__, llamadas)
