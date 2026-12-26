"""El maniquí (generador de «Obra nueva»): determinista, esqueleto de huesos constantes, ficha cerrada y chica, aislamiento del generador (nada de leer imágenes),
auditorías con sus controles negativos y pinceladas de píxel que suman exactamente el dibujo.

Cada garantía tiene su control: una comprobación que no puede fallar no prueba nada."""
import builtins
import json

import numpy as np
import pytest
from PIL import Image

from kernel_ai.artistic import pixelart as PX
from kernel_ai.character import mannequin as M
from kernel_ai.character.mannequin import audit, card as C, guard, paint as P, style as ST

CARD = {"name": "Prueba", "body": {"height": 1.0}, "hair": {"style": "bob", "color": "#a07a3c"}, "hat": {"kind": "cowboy", "color": "#d8d8d0"},
        "top": {"kind": "shirt", "color": "#8a8f98", "sleeve": "short"}, "bottom": {"kind": "pants", "color": "#33363c"}, "feet": {"kind": "boots", "color": "#6b4a32"},
        "gear": [{"kind": "revolver", "slot": "hand_r"}]}


def render(name="idle", t=0.0, yaw=30.0, px=200, card=None, **kw):
    c = card or CARD
    return M.render(c, M.poses.pose(name, t, c), yaw=yaw, px=px, faces=kw.pop("faces", False), ground_shadow=False, **kw)


# ───────────────────────────────────────────────────────────── determinismo y esqueleto
def test_el_dibujo_sale_igual_las_dos_veces_con_la_misma_ficha_y_pose():
    a, b = render("walk", 0.3), render("walk", 0.3)
    for k in ("albedo", "light", "mask", "part", "role", "depth", "normal"):
        assert np.array_equal(a[k], b[k]), k
    assert a["rgb"].tobytes() == b["rgb"].tobytes()


def test_otra_pose_o_otra_ficha_cambian_el_dibujo_control_negativo():
    base = render("walk", 0.3)
    assert not np.array_equal(base["mask"], render("walk", 0.55)["mask"]), "otra fase del paso tiene que verse distinta"
    azul = dict(CARD, top={"kind": "shirt", "color": "#2255cc", "sleeve": "short"})
    assert not np.array_equal(base["albedo"], render("walk", 0.3, card=azul)["albedo"]), "otro color de ropa tiene que verse distinto"


@pytest.mark.parametrize("name", M.poses.ACTIONS)
def test_los_huesos_miden_siempre_lo_mismo_en_cada_pose(name):
    """El largo de los 8 huesos largos no cambia entre fases ni entre poses (es lo que separa un esqueleto de un recorte que se deforma)."""
    rigs = [render(name, t, yaw=0.0, px=64)["rig"] for t in (0.0, 0.2, 0.4, 0.6, 0.8)]
    assert audit.bone_deviation(rigs) < 0.5, audit.bone_deviation(rigs)
    d = rigs[0].dims
    got = rigs[0].bone_lengths()
    assert abs(got["thigh_l"] - d.thigh) < 0.004 and abs(got["shin_l"] - d.shin) < 0.004 and abs(got["upper_l"] - d.upper) < 0.004


def test_un_hueso_estirado_se_detecta_control_negativo():
    rigs = [render("walk", t, yaw=0.0, px=64)["rig"] for t in (0.0, 0.25, 0.5, 0.75)]
    assert audit.bone_deviation(rigs) < 0.5
    rigs[2].J["kn_l"] = rigs[2].J["kn_l"] + np.array([0.0, -0.03, 0.0], np.float32)        # el pie izquierdo se estira 3 cm
    assert audit.bone_deviation(rigs) > 3.0, "la auditoría tendría que haber visto el hueso estirado"


def test_el_pie_de_apoyo_no_patina_en_el_ciclo_de_caminar_y_la_auditoria_ve_un_patinaje():
    rigs = [r["rig"] for r in (render("walk", t / 12, yaw=72.0, px=64) for t in range(12))]
    assert audit.foot_slide(rigs) < 2.5, audit.foot_slide(rigs)
    patinando = [r["rig"] for r in (render("walk", t / 12, yaw=72.0, px=64) for t in range(12))]
    for i, rg in enumerate(patinando):                                                    # el cuerpo flota: el pie de apoyo se arrastra con un vaivén
        for k in ("an_l", "toe_l", "an_r", "toe_r"):
            rg.J[k] = rg.J[k] + np.array([0.05 * (-1) ** i, 0.0, 0.0], np.float32)             # zigzag: una recta no lo puede absorber
    assert audit.foot_slide(patinando) > 2.5


def test_una_pieza_flotando_se_cuenta_como_pieza_suelta_control_negativo():
    m = render("idle", yaw=0.0)["mask"]
    assert audit.components(m) == 1
    roto = m.copy()
    roto[2:10, 2:10] = 1.0                                                                 # una mancha lejos del cuerpo
    assert audit.components(roto) == 2


# ───────────────────────────────────────────────────────────── la ficha
def test_la_ficha_se_normaliza_y_pesa_poco_aunque_la_ensucien():
    sucia = {"name": "x" * 500, "hair": {"style": "no existe", "color": "rojo", "length": 99}, "top": {"kind": "capa"}, "gear": [{"kind": "bazuca"}] * 40,
             "imagen": "A" * 100000, "notes": ["n" * 300] * 20, "pixels": [[0, 1]] * 5000}
    c = C.normalize(sucia)
    blob = json.dumps(c, ensure_ascii=False)
    assert len(blob.encode()) <= C.MAX_BYTES
    assert "imagen" not in c and "pixels" not in c, "claves ajenas al esquema no pasan"
    assert c["hair"]["style"] in C.HAIRS and C.HEX.match(c["hair"]["color"]) and c["top"]["kind"] in C.TOPS
    assert len(c["gear"]) == 0 and len(c["notes"]) <= 6 and len(c["name"]) <= 60
    assert C.normalize(C.normalize(sucia)) == c, "normalizar dos veces da lo mismo"


def test_una_ficha_que_intenta_llevar_una_imagen_no_pasa(monkeypatch):
    monkeypatch.setattr(C, "MAX_BYTES", 300)
    with pytest.raises(ValueError, match="8 KB"):
        C.normalize(CARD)


def test_el_resumen_de_la_ficha_cambia_si_cambia_cualquier_dato():
    a = C.digest(CARD)
    assert a == C.digest(json.loads(json.dumps(CARD)))
    assert a != C.digest(dict(CARD, hair={"style": "bob", "color": "#a07a3d"}))


# ───────────────────────────────────────────────────────────── aislamiento del generador
def test_el_generador_no_importa_nada_que_lea_imagenes():
    res = guard.scan_generator()
    assert res["files"] >= 14, res
    assert res["violations"] == {}, res["violations"]


@pytest.mark.parametrize("src", [
    "from ..seeing import see\n",
    "from . import fit\n",
    "import kernel_ai.character.library\n",
    "from PIL import Image\nim = Image.open('yo.png')\n",
    "import numpy as np\nx = np.load('mapa.npz')\n",
    "datos = open('foto.jpg', 'rb').read()\n",
])
def test_un_generador_tramposo_es_marcado_control_negativo(src):
    assert guard.scan_source(src, "tramposo.py"), f"la revisión no vio la trampa: {src!r}"


def test_un_generador_limpio_no_es_marcado():
    assert guard.scan_source("import numpy as np\nfrom PIL import Image\nim = Image.fromarray(np.zeros((4, 4, 3), np.uint8))\n") == []


def _bloquear_lecturas(monkeypatch):
    def prohibido(*a, **k):
        raise AssertionError("el generador intentó leer un archivo")
    real_open = builtins.open

    def open_solo_escritura(file, mode="r", *a, **k):
        if "r" in str(mode) and "+" not in str(mode):
            raise AssertionError(f"el generador intentó abrir {file!r} para leer")
        return real_open(file, mode, *a, **k)
    monkeypatch.setattr(Image, "open", prohibido)
    monkeypatch.setattr(np, "load", prohibido)
    monkeypatch.setattr(builtins, "open", open_solo_escritura)


def test_dibujar_no_abre_ningun_archivo_para_leer(monkeypatch):
    _bloquear_lecturas(monkeypatch)
    r = M.render(CARD, M.poses.pose("aim", 0.3, CARD), yaw=35.0, px=160, faces=True, ground_shadow=True)
    rgb, m = P.smooth_render(r)
    cel, _ = P.cel_render(r)
    art = ST.pixelize_render(M.render(CARD, M.poses.pose("aim", 0.3, CARD), yaw=35.0, px=240, faces=False, ground_shadow=False), grid_h=80)
    assert rgb.shape[:2] == m.shape and cel.shape == rgb.shape and art.index.shape[0] > 40


def test_el_control_del_bloqueo_si_alguien_lee_un_archivo_falla(monkeypatch, tmp_path):
    f = tmp_path / "foto.png"
    Image.new("RGB", (4, 4), (255, 0, 0)).save(f)
    _bloquear_lecturas(monkeypatch)
    with pytest.raises(AssertionError, match="leer"):
        Image.open(f)
    with pytest.raises(AssertionError, match="leer"):
        open(f, "rb")


# ───────────────────────────────────────────────────────────── pixel art y pinceladas
def _pixel_art(grid_h=84):
    r = M.render(CARD, M.poses.pose("ready", 0.3, CARD), yaw=30.0, px=grid_h * 3, faces=False, ground_shadow=False)
    return ST.pixelize_render(r, grid_h=grid_h, spec_over={"n_colors": 24}), r


def test_las_pinceladas_de_pixel_suman_exactamente_el_dibujo_final():
    art, _ = _pixel_art()
    bg = (0.4, 0.45, 0.55)
    strokes, stages = P.pixel_strokes(art, bg=bg)
    H, W = art.index.shape
    rgb, cover = P.replay_pixel_strokes(strokes, W, H, bg=bg)
    final, _alpha = art.rgba(1, bg)                                                       # el dibujo terminado sobre el mismo fondo
    assert final.shape == rgb.shape == (H, W, 3)
    assert np.array_equal(np.round(rgb * 255), np.round(final * 255)), "las pinceladas no suman el dibujo"
    assert [s["stage"] for s in stages] == [1, 3, 4, 5] and all(s["strokes"] > 0 for s in stages)
    assert bool(cover[art.index >= 0].all()), "todo píxel del personaje lo pintó alguna pincelada de las etapas 3 a 5"


def test_si_falta_una_pincelada_ya_no_suma_el_dibujo_control_negativo():
    art, _ = _pixel_art()
    bg = (0.4, 0.45, 0.55)
    strokes, _ = P.pixel_strokes(art, bg=bg)
    H, W = art.index.shape
    final, _a = art.rgba(1, bg)
    # No toda pincelada se nota (una mancha de color base puede quedar tapada por el sombreado que viene después): se busca, de atrás para adelante, alguna cuya falta
    # SÍ cambie el dibujo. Si el «reproductor» ignorara las pinceladas, ninguna cambiaría nada y esto fallaría.
    cambia = []
    for i in range(len(strokes) - 1, max(-1, len(strokes) - 400), -1):
        rgb, _c = P.replay_pixel_strokes(strokes[:i] + strokes[i + 1:], W, H, bg=bg)
        if not np.array_equal(np.round(rgb * 255), np.round(final * 255)):
            cambia.append(i)
            if len(cambia) >= 3:
                break
    assert len(cambia) >= 3, "sacar una pincelada de las últimas tiene que cambiar el resultado (alguna de cada tres como mínimo)"


def test_los_colores_base_conservan_los_rasgos_chicos_y_sin_peso_se_pierden():
    """Ward + peso extra: un ojo diminuto de otro color sobrevive entre manchas enormes de colores parecidos (y sin el peso se funde: control)."""
    a = np.zeros((60, 60, 3), np.float32)
    a[:, :30] = (0.62, 0.45, 0.33)                 # piel
    a[:, 30:] = (0.58, 0.42, 0.30)                 # pelo muy parecido
    a[10:12, 10:12] = (0.15, 0.30, 0.80)           # un ojo azul de 4 píxeles
    mask = np.ones((60, 60), np.float32)
    boost = np.ones((60, 60), np.float32)
    boost[10:12, 10:12] = 40.0
    con = PX.dominant_bases(a, mask, 2, boost=boost)
    sin = PX.dominant_bases(a, mask, 2)
    azul = lambda cols: bool(np.any((cols[:, 2] > cols[:, 0] + 0.3)))                  # noqa: E731
    assert azul(con), "con peso, el ojo azul tiene que quedar entre los colores base"
    assert not azul(sin), "sin peso, el ojo se funde con el resto (si esto falla, el control no controla nada)"
