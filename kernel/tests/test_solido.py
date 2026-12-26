"""G6: cuerpo → ropa → pincel. Cero choques en reposo y en poses (con control negativo), textura completa, GLB válido."""
from __future__ import annotations

import json
import struct
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from kernel_ai.character import gltf, mesh3d
from kernel_ai.character.replica import seer
from kernel_ai.character.solid import capas
from kernel_ai.style import vestir

REF = Path(__file__).parent / "fixtures" / "refs_usuario" / "img1_pixel_vaquera.jpg"
pytestmark = pytest.mark.skipif(not REF.exists(), reason="falta la imagen de referencia")

POSES = {"reposo": {}, "brazo_cruzado": {"upperarm_R": -35, "forearm_R": -70}, "paso": {"thigh_L": 20, "shin_L": -15, "thigh_R": -20, "upperarm_L": 25, "forearm_L": 15},
         "inclinado": {"torso": 12, "head": -8, "upperarm_R": 20}}


@pytest.fixture(scope="module")
def solido():
    a = seer.see(np.asarray(Image.open(REF).convert("RGB")))
    b, _ = vestir.vestir(a)
    m, ex = capas.construir(b)
    return b, m, ex


def test_capas_y_huesos(solido):
    _, m, ex = solido
    nombres = {p.name for p in m.parts}
    assert {"head", "torso", "upperarm_L", "forearm_L", "thigh_L", "shin_L", "upperarm_R", "forearm_R", "thigh_R", "shin_R"} <= nombres
    prendas = {n.split("@")[0] for n in nombres}
    assert {"casco", "chaleco", "mochila", "fusil", "bolsillo", "rodilleras"} <= prendas
    assert all(h in {p.name for p in m.parts} for h in set(m.attach.values()))      # cada prenda cuelga de un hueso que existe
    assert ex["inferidas_bajo_ropa"] > 0                                             # el cuerpo tapado se completa y se dice


def test_reposo_sin_choques(solido):
    _, m, ex = solido
    T = capas.matrices(m, capas.pose_relativa(m, {}), ex)
    r = capas.penetraciones(m, T, ex)
    assert r["atraviesa"] == 0, r                                                      # el cuerpo no asoma por la ropa
    assert r["invade"] <= 100                                                          # la mano apoyada en el casco, como en la imagen: roza unos vértices
    T2, inf = capas.resolver(m, T, ex)                                                 # y el empuje de la tela los saca
    assert inf["restante"] == 0 and not inf["sin_resolver"], inf


@pytest.mark.parametrize("pose", ["brazo_cruzado", "paso", "inclinado"])
def test_el_cuerpo_no_atraviesa_la_ropa_en_ninguna_pose(solido, pose):
    _, m, ex = solido
    T = capas.matrices(m, capas.pose_relativa(m, POSES[pose]), ex)
    assert capas.penetraciones(m, T, ex)["atraviesa"] == 0


def test_resolvedor_deja_sin_choques_el_brazo_cruzado(solido):
    _, m, ex = solido
    T = capas.matrices(m, capas.pose_relativa(m, POSES["brazo_cruzado"]), ex)
    T2, inf = capas.resolver(m, T, ex)
    assert inf["restante"] == 0 and not inf["sin_resolver"]


def test_control_negativo_ropa_hundida_choca(solido):
    b, _, _ = solido
    m2, ex2 = capas.construir(b, espacio=-3.0, grosor=0.0)
    r = capas.penetraciones(m2, capas.matrices(m2, capas.pose_relativa(m2, {}), ex2), ex2)
    assert r["atraviesa"] > 1000


def test_pincel_completo_sin_texels_vacios_ni_blancos(solido):
    _, m, ex = solido
    rep = capas.informe(m, ex)
    assert rep
    for k, v in rep.items():
        if v["texels"]:
            assert v["vacios"] <= 0.02, (k, v)
            assert v["blancos"] == 0.0, (k, v)


def test_render_de_frente_conserva_la_silueta_y_gira(solido):
    b, m, ex = solido
    T = capas.matrices(m, capas.pose_relativa(m, {}), ex)
    _, a0 = mesh3d.render(m, T, size=(109, 283), offset=(0, 0), yaw=0.0, mode="3d2d", supersample=1)
    L = next(l for l in b.layers if l.name == "personaje")
    ref = L.idx >= 0
    inter, union = ((a0 > 0.5) & ref).sum(), ((a0 > 0.5) | ref).sum()
    assert inter / union > 0.85                                                        # la vista de frente es la imagen (la malla se arrima a los bordes)
    _, a90 = mesh3d.render(m, T, size=(109, 283), offset=(0, 0), yaw=90.0, mode="3d2d", supersample=1)
    assert (a90 > 0.5).sum() < 0.6 * (a0 > 0.5).sum()                                  # de costado es más angosto: tiene volumen


def test_glb_valido_con_la_ropa_colgada_de_sus_huesos(solido, tmp_path):
    _, m, _ = solido
    info = gltf.export(m, tmp_path / "x.glb", unlit=True, frames=4, actions=("natural", "caminar"))
    raw = (tmp_path / "x.glb").read_bytes()
    magic, version, total = struct.unpack("<4sII", raw[:12])
    assert magic == b"glTF" and version == 2 and total == len(raw)
    n = struct.unpack("<I", raw[12:16])[0]
    doc = json.loads(raw[20:20 + n])
    nodos = {x["name"]: i for i, x in enumerate(doc["nodes"])}
    assert info["parts"] == len(m.parts) and "casco@head" in nodos
    hijos = doc["nodes"][nodos["head"]].get("children", [])
    assert nodos["casco@head"] in hijos                                                      # el casco es hijo del nodo de la cabeza


POSES_PITCH = {"paso_adelante": {"pitch": {"thigh_L": 30, "shin_L": -20, "upperarm_R": -30}}, "brazo_al_frente": {"pitch": {"upperarm_L": 55, "forearm_L": 30, "thigh_R": -20}}}


def _cobertura_relativa(m, ex, T, T0, c0):
    c = capas.cobertura(m, T, ex)
    return min(c[k] / c0[k] for k in c0 if c0[k] >= 0.1)


def test_cobertura_con_poses_planas_y_con_pitch_y_control_de_prendas_congeladas(solido):
    """La ropa SIGUE al cuerpo: la fracción de cada hueso bajo su prenda no baja del reposo (≥ 0,92 en las 6 poses; medido 0,93–1,0); el control «prendas congeladas en el reposo» queda a más de 0,03 por
    debajo de lo correcto en CADA pose. Las 2 poses con `pitch` mueven z (paso adelante, brazo al frente) y el cuerpo tampoco atraviesa la ropa en ellas."""
    _, m, ex = solido
    T0 = capas.matrices(m, capas.pose_relativa(m, {}), ex)
    c0 = capas.cobertura(m, T0, ex)
    for nombre, d in {**{k: v for k, v in POSES.items() if k != "reposo"}, **POSES_PITCH}.items():
        T = capas.matrices(m, capas.pose_relativa(m, d), ex)
        bien = _cobertura_relativa(m, ex, T, T0, c0)
        congelada = dict(T)
        for k in m.attach:
            congelada[k] = T0[k]
        mal = _cobertura_relativa(m, ex, congelada, T0, c0)
        assert bien >= 0.92, (nombre, bien)
        assert bien - mal > 0.03, (nombre, bien, mal)
        if nombre in POSES_PITCH:
            assert capas.penetraciones(m, T, ex)["atraviesa"] == 0, nombre
            zs = [float(np.ptp(np.array([T[p.name][0] @ v + T[p.name][1] for v in p.verts[::50].astype(float)])[:, 2])) for p in m.parts if p.name in d["pitch"]]
            assert max(zs) > 5.0                                                     # de verdad se movió en z


def test_cobertura_en_reposo_es_la_misma_que_ella_misma(solido):
    _, m, ex = solido
    T0 = capas.matrices(m, capas.pose_relativa(m, {}), ex)
    c = capas.cobertura(m, T0, ex)
    assert c["chaleco@torso"] > 0.7 and c["casco@head"] > 0.3


def test_origen_de_texturas_dice_cuanto_es_copia_y_cuanto_inferido(solido):
    """Pincel: cuánto sale de la imagen (frente), cuánto es espalda y cuánta de esa espalda es COPIA del frente; el cuerpo inferido bajo la ropa también. Control negativo: una espalda idéntica al frente se marca copia."""
    _, m, ex = solido
    o = capas.origen_de_texturas(m, ex)
    assert 0 < o["pct_observado_de_la_imagen"] < 100 and o["pct_espalda"] > 30 and 0 < o["pct_cuerpo_inferido_bajo_la_ropa"] < 60
    pieza = next(p for p in m.parts if p.name == "chaleco@torso")
    original = pieza.back.copy()
    pieza.back = pieza.front.copy()
    try:
        assert capas.origen_de_texturas(m, ex)["piezas"]["chaleco@torso"]["espalda_es_copia"] is True
    finally:
        pieza.back = original


def test_informe_atrapa_una_textura_blanca_o_vacia(solido):
    """Control negativo del `informe`: una cara blanca inyectada o una vacía hace que `texturas_incompletas` la nombre; con las texturas reales no hay ninguna."""
    _, m, ex = solido
    assert capas.texturas_incompletas(capas.informe(m, ex)) == []
    pieza = next(p for p in m.parts if p.name == "mochila")
    original = pieza.front.copy()
    pieza.front[..., :3] = 1.0
    try:
        assert capas.texturas_incompletas(capas.informe(m, ex)) == ["mochila:frente"]
    finally:
        pieza.front = original
    pieza.front[..., 3] = np.where(pieza.front[..., 3] > 0.5, 0.2, pieza.front[..., 3])
    try:
        assert "mochila:frente" in capas.texturas_incompletas(capas.informe(m, ex))
    finally:
        pieza.front = original


def test_espalda_por_procedencia_no_por_umbral(solido):
    """La espalda sale de `_back_texture` sin vista trasera: ≈ 87 % derivada del frente, el resto relleno de pelo, 0 % observada; no depende de un umbral de color."""
    _, m, ex = solido
    o = capas.origen_de_texturas(m, ex)
    assert o["pct_espalda_observada_de_una_vista_trasera"] == 0.0
    assert abs(o["pct_espalda_derivada_del_frente"] + o["pct_espalda_relleno_de_pelo"] - 100.0) < 1e-6
    assert o["pct_espalda_derivada_del_frente"] > 80


def test_pose_del_padre_con_pitch_se_resuelve_con_otra_mezcla(solido):
    """{pitch: thigh_R 40, shin_R −30, upperarm_L 40, forearm_L 20}: con la mezcla 0,5 el chaleco queda atravesado (73 en chaleco@thigh_R); `poner` prueba 0,75 y la deja en 0. Control negativo: sin probar mezclas queda con choques."""
    _, m, ex = solido
    d = {"pitch": {"thigh_R": 40, "shin_R": -30, "upperarm_L": 40, "forearm_L": 20}}
    T, inf = capas.poner(m, d, ex)
    assert inf["restante"] == 0 and inf["mezcla"] > 0.5
    _, solo = capas.poner(m, d, ex, mezclas=(0.5,))
    assert solo["restante"] > 0


def test_barrido_de_poses_dice_cuantas_quedan_limpias(solido):
    """El «0 choques» no vale solo en las poses que se prueban: 30 poses sembradas (con y sin pitch, hasta ±40°) → tasa de limpias medida (≥ 0,7; medido 23/30), y las malas quedan listadas."""
    _, m, ex = solido
    r = capas.barrido_de_poses(m, ex, 30)
    assert r["n"] == 30 and r["tasa"] >= 0.7 and len(r["malas"]) == r["n"] - r["limpias"]


def test_resolver_deja_sin_choques_tambien_en_inclinado(solido):
    """`invade` subió con el casco rígido (inclinado: ≈ 111 antes de empujar); `poner`/`resolver` lo deja en 0, y el control (sin resolver) tiene choques."""
    _, m, ex = solido
    d = POSES["inclinado"]
    T0 = capas.matrices(m, capas.pose_relativa(m, d), ex)
    antes = capas.penetraciones(m, T0, ex)
    assert antes["atraviesa"] + antes["invade"] > 0
    _, inf = capas.poner(m, d, ex)
    assert inf["restante"] == 0


def test_glb_pbr_lleva_mapa_de_normales_y_el_control_sin_relieve_no(solido, tmp_path):
    """GLB con luz (no «unlit»): cada material trae color base + mapa de normales (de la profundidad del cuerpo/prenda) + metal/rugosidad; control negativo: una pieza sin `relieve` no lo lleva."""
    _, m, ex = solido
    ruta = tmp_path / "a.glb"
    gltf.export(m, ruta, unlit=False, frames=2, actions=("natural",))
    raw = ruta.read_bytes()
    n = struct.unpack("<I", raw[12:16])[0]
    j = json.loads(raw[20:20 + n])
    con = [mt for mt in j["materials"] if "normalTexture" in mt]
    assert len(con) == len(j["materials"]) and all("baseColorTexture" in mt["pbrMetallicRoughness"] for mt in j["materials"])
    assert all("roughnessFactor" in mt["pbrMetallicRoughness"] for mt in j["materials"])
    m.parts[0].relieve = None
    gltf.export(m, tmp_path / "b.glb", unlit=False, frames=2, actions=("natural",))
    raw2 = (tmp_path / "b.glb").read_bytes()
    j2 = json.loads(raw2[20:20 + struct.unpack("<I", raw2[12:16])[0]])
    assert sum("normalTexture" in mt for mt in j2["materials"]) == len(j["materials"]) - 2


def test_perfil_antropometrico_respeta_el_techo_de_estatura_y_el_inflado_no():
    """`construir(perfil="antropometrico")`: la profundidad total de cada hueso, como fracción de la estatura del modelo, no pasa del techo de la tabla (cabeza 0,14; muslo 0,095; brazo 0,06; de memoria, sin
    verificar). Control: el perfil `inflado` SÍ pasa el del muslo y el del brazo en este personaje; un perfil que no existe se rechaza. OJO: prueba que implementa la tabla; NO que se parezca a un cuerpo real."""
    a = seer.see(np.asarray(Image.open(REF).convert("RGB")))
    b, _ = vestir.vestir(a)

    def frac(perfil):
        m, ex = capas.construir(b, perfil=perfil)
        H = float(np.ptp(np.concatenate([p.verts[:, 1] for p in m.parts])))
        return {p.name: float(np.ptp(p.verts[:, 2])) / H for p in m.parts if p.name in ex["huesos"]}

    ant, inf = frac("antropometrico"), frac("inflado")
    for hueso, techo in (("thigh_L", 0.095), ("upperarm_L", 0.06)):
        assert ant[hueso] <= techo * 1.05, (hueso, ant[hueso])
    assert ant["head"] <= max(0.14, 0.74 * 0.40) * 1.05                      # la cabeza: techo de la estatura, o 0,74 de su propia altura si es grande (aquí ≤ 0,40 de la estatura)
    assert inf["thigh_L"] > 0.095 * 1.05 and inf["upperarm_L"] > 0.06 * 1.05
    assert ant["shin_L"] > 0.15 and inf["shin_L"] < 0.13                   # el pie sale hacia adelante (≈ 0,15 de la estatura de largo) y el inflado lo deja de papel
    with pytest.raises(ValueError):
        capas.construir(b, perfil="globo")


def test_perfil_antropometrico_torso_no_es_de_papel_de_costado_y_el_inflado_si():
    """Profundidad del torso ÷ estatura del modelo (un adulto real ronda 0,12–0,14 en el pecho; de memoria, sin verificar): el perfil antropométrico (con piso de estatura y brazos al costado) la lleva a
    0,09–0,15; el inflado, de un personaje de torso angosto, da ≈ 0,05 (control: tiene que quedar FUERA del rango)."""
    a = seer.see(np.asarray(Image.open(REF).convert("RGB")))
    b, _ = vestir.vestir(a)
    r = {}
    for perfil in ("inflado", "antropometrico"):
        m, ex = capas.construir(b, perfil=perfil)
        ys = np.concatenate([p.verts[:, 1] for p in m.parts])
        t = next(p for p in m.parts if p.name == "torso")
        r[perfil] = float(np.ptp(t.verts[:, 2]) / np.ptp(ys))
    assert 0.08 <= r["antropometrico"] <= 0.15, r
    assert r["inflado"] < 0.07, r


def test_perfil_antropometrico_sube_el_iou_de_vista_no_usada_contra_la_malla_real():
    """Contra la malla humana real CC0 (`solid/verdad.py`): el cuerpo se arma SOLO con la silueta de frente y se compara con la silueta real a 30/45/60/90° (vistas no usadas). El perfil antropométrico
    sube el IoU medio de los 6 cuerpos en cada ángulo (inflado ≈ 0,79 / 0,72 / 0,69 / 0,70 → ≈ 0,81 / 0,77 / 0,77 / 0,74); control: el 3D aplanado da ≈ 0 (lo mide `verdad.evaluar`)."""
    from kernel_ai.character.solid import verdad as VD
    r = {}
    for pf in ("inflado", "antropometrico"):
        g = VD.evaluar(lambda s, pf=pf: capas.construir(s, perfil=pf), cuerpo="hombre_robusto")
        r[pf] = {a: v["iou_traslacion_0"] for a, v in g["vistas"].items()}
    for a in (30, 45, 60, 90):
        assert r["antropometrico"][a] > r["inflado"][a] + 0.01, (a, r)
    assert r["antropometrico"][45] > 0.75 and r["antropometrico"][60] > 0.75


def test_perfil_antropometrico_cabeza_grande_no_se_vuelve_una_lente():
    """Control del padre (`verdad.cabezona`: la MISMA malla real con la cabeza ×2,4, un cuerpo de dibujo del que sí se conoce el costado): con un techo de la cabeza fijo en la estatura (0,14) la cabeza se
    aplanaba (IoU a 90° 0,699 y grosor modelo/real 0,60); con el techo que crece con la altura de la propia pieza (profundidad ≤ 0,74 de su altura) el IoU a 90° y a 60° se queda en ≈ 0,80 y el grosor de la
    cabeza en ≈ 0,96 del real. El perfil inflado no pasa de ≈ 0,70 / 0,70."""
    from kernel_ai.character.solid import verdad as VD
    r = {}
    for pf in ("inflado", "antropometrico"):
        g = VD.evaluar(lambda s, pf=pf: capas.construir(s, perfil=pf), cuerpo="hombre_robusto", deformar=lambda m: VD.cabezona(m, 2.4))
        r[pf] = (g["vistas"][90]["iou_traslacion_0"], g["grosor_de_costado"]["cabeza"]["modelo_sobre_real"])
    assert r["antropometrico"][0] > r["inflado"][0] + 0.05, r
    assert r["antropometrico"][1] > 0.85 and r["inflado"][1] < 0.85, r
