"""Movimiento del maniquí: la secuencia de disparo (subir el arma, apuntar, dos disparos con retroceso y fogonazo, bajar), la vuelta completa y el pelo que se mueve con resorte.

Cada garantía trae su control negativo: una comprobación que no puede fallar no prueba nada."""
import json
import math

import numpy as np
import pytest

from kernel_ai.character import mannequin as M
from kernel_ai.character.mannequin import audit, card as C, secondary, skeleton

CARD = {"name": "Pistolera", "body": {"height": 1.0}, "hair": {"style": "wavy_long", "color": "#b08a3a", "length": 1.0},
        "hat": {"kind": "none"}, "top": {"kind": "shirt", "color": "#d8d8d0", "sleeve": "short"}, "bottom": {"kind": "pants", "color": "#33363c"},
        "feet": {"kind": "boots", "color": "#6b4a32"}, "gear": [{"kind": "revolver", "slot": "hand_r"}]}
N = 16


def _rigs(poses, card=CARD):
    c = C.normalize(card)
    return [skeleton.solve(c, p) for p in poses]


def _grupos(idx):
    out, cur = [], []
    for i in idx:
        if cur and i != cur[-1] + 1:
            out.append(cur)
            cur = []
        cur.append(i)
    if cur:
        out.append(cur)
    return out


def _render(pose, yaw=-60.0, px=160, card=CARD, faces=False):
    return M.render(card, pose, yaw=yaw, px=px, faces=faces, ground_shadow=False, cam={"ppu": px / 1.4, "cx": -0.15, "cy": 0.52})


# ───────────────────────────────────────────────────────────── mezcla de poses
def test_mezclar_poses_interpola_numeros_y_listas_y_se_pasa_de_largo_si_se_pide():
    a = {"root": [0.0, 0.0, 0.0], "spine": {"pitch": 0.0}, "grip": "uno"}
    b = {"root": [1.0, 2.0, 4.0], "spine": {"pitch": 10.0}, "arm": {"d": [1.0, 0.0, 0.0]}, "grip": "dos"}
    assert M.poses.blend_pose(a, b, 0.0)["root"] == [0.0, 0.0, 0.0]
    assert M.poses.blend_pose(a, b, 1.0)["root"] == [1.0, 2.0, 4.0]
    m = M.poses.blend_pose(a, b, 0.25)
    assert m["root"] == pytest.approx([0.25, 0.5, 1.0]) and m["spine"]["pitch"] == pytest.approx(2.5)
    assert m["arm"]["d"] == pytest.approx([0.25, 0.0, 0.0]), "una clave que solo está en una pose parte de cero"
    assert m["grip"] == "uno" and M.poses.blend_pose(a, b, 0.75)["grip"] == "dos"
    assert M.poses.blend_pose(a, b, 1.2)["spine"]["pitch"] == pytest.approx(12.0), "con w > 1 el sobreimpulso se pasa de la pose final"


# ───────────────────────────────────────────────────────────── disparo
def test_el_disparo_tiene_dos_disparos_con_fogonazo_solo_en_esos_cuadros():
    cl = M.poses.clip("shoot", N, CARD)
    flash = [p.get("fx", {}).get("muzzle", 0.0) for p in cl]
    on = [i for i, v in enumerate(flash) if v > 0]
    gr = _grupos(on)
    assert len(gr) == 2, f"tiene que haber dos disparos separados: {flash}"
    assert on[0] >= 4, "antes del primer disparo hay que subir el arma y apuntar (anticipación), no disparar de entrada"
    for g in gr:
        assert flash[g[0]] == pytest.approx(1.0), "el fogonazo empieza con toda su fuerza"
        assert all(flash[a] > flash[b] for a, b in zip(g, g[1:])), "y se apaga de a poco"
    assert all(v == 0.0 for i, v in enumerate(flash) if i not in on)
    # controles: sin disparos no hay fogonazo; el resto de las acciones no tienen
    assert not any("fx" in p for p in M.poses.clip("shoot", N, CARD, shots=()))
    for other in ("aim", "walk", "idle", "ready", "turn"):
        assert not any("fx" in p for p in M.poses.clip(other, N, CARD)), other


def test_sin_arma_de_fuego_en_la_mano_no_hay_fogonazo():
    sin = dict(CARD, gear=[])
    cuchillo = dict(CARD, gear=[{"kind": "knife", "slot": "hand_r"}])
    for c in (sin, cuchillo):
        assert not any("fx" in p for p in M.poses.clip("shoot", N, c))
    assert any("fx" in p for p in M.poses.clip("shoot", N, dict(CARD, gear=[{"kind": "rifle", "slot": "hand_r"}])))


def test_el_fogonazo_se_dibuja_con_luz_propia_y_no_cuenta_como_pieza_suelta():
    cl = M.poses.clip("shoot", N, CARD)
    i = next(i for i, p in enumerate(cl) if p.get("fx"))
    con, sin = _render(cl[i]), _render({k: v for k, v in cl[i].items() if k != "fx"})
    ids = list(con["roles"])
    assert "flash" in ids and "flash" not in sin["roles"], "sin `fx` el fogonazo no existe (control)"
    px = (con["role"] == ids.index("flash")) & (con["mask"] > 0.5)
    assert px.sum() >= 6, f"el fogonazo casi no se ve: {int(px.sum())} px"
    assert np.allclose(con["light"][px], 1.12), "el fogonazo no recibe sombra: tiene luz propia"
    body = audit.body_mask(con)
    assert body.sum() == (con["mask"] > 0.5).sum() - px.sum(), "la máscara del cuerpo no tiene que llevar el fogonazo"
    assert audit.components(body) == 1
    # el arma sigue en la mano y el cuerpo es el mismo con o sin fogonazo
    assert np.allclose(con["rig"].J["wr_r"], sin["rig"].J["wr_r"])


def test_el_fogonazo_sale_de_la_boca_del_arma():
    """Centro del fogonazo (en pantalla) a unos centímetros del extremo del cañón, delante de él, y más lejos si se apunta el revolver para otro lado."""
    cl = M.poses.clip("shoot", N, CARD)
    i = next(i for i, p in enumerate(cl) if p.get("fx"))
    r = _render(cl[i], px=320)
    ids = list(r["roles"])
    m = r["mask"] > 0.5
    fl = np.argwhere((r["role"] == ids.index("flash")) & m)
    gun = np.argwhere(np.isin(r["role"], [k for k, name in enumerate(ids) if name.startswith("g")]) & m)
    assert len(fl) and len(gun)
    # vista de costado (yaw -60°): el arma apunta hacia la izquierda de la pantalla, el fogonazo queda a su izquierda
    assert fl[:, 1].mean() < gun[:, 1].mean(), "el fogonazo tiene que estar delante del arma, no detrás"
    assert np.abs(fl[:, 0].mean() - gun[:, 0].mean()) < 0.06 * r["mask"].shape[0], "y a la altura de la boca"


def test_el_retroceso_es_un_impulso_que_se_apaga_y_sin_disparos_no_hay():
    cl = M.poses.clip("shoot", N, CARD)
    disparos = [g[0] for g in _grupos([i for i, p in enumerate(cl) if p.get("fx")])]
    assert len(disparos) == 2
    rg, rq = _rigs(cl), _rigs(M.poses.clip("shoot", N, CARD, shots=()))

    def atras(rigs, i, ref):
        """Cuánto está la mano de atrás (z del pecho = eje de apuntado, en unidades de altura) respecto del cuadro `ref` anterior al disparo."""
        return float(rigs[i].J["wr_r"][2] - rigs[ref].J["wr_r"][2])
    d1 = [atras(rg, disparos[0] + k, disparos[0] - 1) for k in range(3)]
    assert d1[0] < -0.012, f"en el cuadro del disparo la mano tiene que irse hacia atrás: {d1}"
    assert abs(d1[1]) < abs(d1[0]) * 0.5 and abs(d1[2]) < abs(d1[1]), f"y el retroceso se apaga cuadro a cuadro: {d1}"
    d2 = atras(rg, disparos[1], disparos[1] - 1)
    assert d2 < -0.012 and abs(d2 - d1[0]) < 0.35 * abs(d1[0]), f"el segundo disparo da otro golpe parecido: {d2} vs {d1[0]}"
    for i, ref in ((disparos[0], disparos[0] - 1), (disparos[1], disparos[1] - 1)):
        assert abs(atras(rq, i, ref)) < 0.006, "sin disparos no hay retroceso (control)"


def test_el_disparo_empalma_el_ultimo_cuadro_con_el_primero_y_la_auditoria_ve_un_salto():
    def paso(a, b):
        return max(float(np.linalg.norm(a.J[k] - b.J[k])) for k in ("wr_l", "wr_r", "head", "hand_r", "sh_r"))
    cl = M.poses.clip("shoot", N, CARD)
    rg = _rigs(cl)
    pasos = [paso(rg[i], rg[(i + 1) % N]) for i in range(N)]
    assert pasos[-1] <= max(pasos[:-1]) * 1.05, f"el cierre del ciclo salta más que cualquier otro paso: {pasos}"
    roto = _rigs(cl[:-1] + [M.poses.aim(0.0, C.normalize(CARD))])                     # el último cuadro ya está apuntando: el ciclo da un salto
    p2 = [paso(roto[i], roto[(i + 1) % N]) for i in range(N)]
    assert p2[-1] > max(p2[:-1]) * 1.5, "el control tendría que mostrar un salto al cerrar el ciclo"


def test_el_movimiento_es_determinista_y_los_huesos_no_cambian_de_largo():
    for name in ("shoot", "turn", "walk"):
        a, b = M.poses.clip(name, N, CARD), M.poses.clip(name, N, CARD)
        assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True), name
        assert audit.bone_deviation(_rigs(a)) < 0.5, name
    assert audit.reach_ok(_rigs(M.poses.clip("shoot", N, CARD)))


def test_la_auditoria_de_un_clip_de_disparo_y_de_giro_pasa_midiendo_los_cuadros_dibujados():
    for name in ("shoot", "turn"):
        cl = M.poses.clip(name, 8, CARD)
        rs = [_render(p, yaw=float(p.get("_yaw", -60.0)), px=120) for p in cl]
        rep = audit.clip_report(name, [r["rig"] for r in rs], [audit.body_mask(r) for r in rs], CARD)
        ok, bad = audit.passes(rep)
        assert ok, (name, bad, rep)


# ───────────────────────────────────────────────────────────── vuelta completa
def test_la_vuelta_completa_gira_de_a_pasos_iguales_y_cierra_el_ciclo():
    cl = M.poses.clip("turn", N, CARD)
    yaw = [p["_yaw"] for p in cl]
    assert yaw[0] == 0.0 and yaw[-1] == pytest.approx(360.0 * (N - 1) / N)
    assert all(b - a == pytest.approx(360.0 / N) for a, b in zip(yaw, yaw[1:]))
    assert "turn" in M.poses.ACTIONS and M.poses.ALIASES["vuelta"] == "turn" and M.poses.label("turn") == "vuelta completa"


def test_de_espaldas_se_ve_el_pelo_y_no_la_cara_control_negativo():
    cl = M.poses.clip("turn", N, CARD)
    frente = M.render(CARD, cl[0], yaw=cl[0]["_yaw"], px=200, faces=True, ground_shadow=False)
    espalda = M.render(CARD, cl[N // 2], yaw=cl[N // 2]["_yaw"], px=200, faces=True, ground_shadow=False)
    assert cl[N // 2]["_yaw"] == pytest.approx(180.0)
    assert "eye_l" in frente["face"] and "eye_r" in frente["face"]
    assert "eye_l" not in espalda["face"] and "eye_r" not in espalda["face"], "de espaldas no se ve la cara"
    assert not np.array_equal(frente["albedo"], espalda["albedo"]), "las dos vistas tienen que ser distintas (si no, el giro no gira)"
    ids = list(espalda["roles"])
    hair = ((espalda["role"] == ids.index("hair")) & (espalda["mask"] > 0.5)).sum() if "hair" in ids else 0
    assert hair > 0.05 * (espalda["mask"] > 0.5).sum(), "de espaldas lo que más se ve es el pelo"


# ───────────────────────────────────────────────────────────── pelo con resorte
def test_el_pelo_largo_se_mueve_con_la_cabeza_y_cierra_el_ciclo():
    cl = M.poses.clip("walk", N, CARD)
    sw = np.array([p["hair_swing"] for p in cl])
    sd = np.array([p["hair_side"] for p in cl])
    assert np.ptp(sw) > 2.0, f"el pelo largo tiene que balancearse al caminar: {sw.round(2)}"
    assert np.abs(sw).max() <= secondary.MAX_DEG and np.abs(sd).max() <= secondary.MAX_DEG
    paso = np.abs(np.diff(np.append(sw, sw[0]))).max()
    assert abs(sw[0] - sw[-1]) <= paso * 1.05, "el último cuadro empalma con el primero"
    # solo cuelgan los peinados largos: el corto, el rapado y el rodete no se balancean
    for st in ("short", "buzz", "bald", "bun", "spiky"):
        c = dict(CARD, hair={"style": st, "color": "#222222"})
        assert not any("hair_swing" in p for p in M.poses.clip("walk", N, c)), st


def test_el_balanceo_nace_de_la_aceleracion_de_la_cabeza_control_negativo():
    c = C.normalize(CARD)
    quieto = [M.poses.pose("idle", 0.0, c) for _ in range(12)]                        # la misma pose doce veces: la cabeza no acelera
    secondary.add_hair_swing(c, quieto, loop=True)
    assert max(abs(p["hair_swing"]) for p in quieto) < 1e-6 and max(abs(p["hair_side"]) for p in quieto) < 1e-6

    def saltitos(amp):
        ps = [{"root": [0.0, amp * math.sin(2 * math.pi * k / 12), 0.0]} for k in range(12)]
        secondary.add_hair_swing(c, ps, loop=True)
        return np.ptp([p["hair_swing"] for p in ps])
    a1, a2 = saltitos(0.004), saltitos(0.008)
    assert a1 > 0.5 and a2 == pytest.approx(2 * a1, rel=0.1), f"el resorte responde en proporción a lo que acelera la cabeza (lineal): {a1} / {a2}"


def test_el_resorte_sigue_al_objetivo_con_rebote_y_se_asienta():
    paso = np.concatenate([np.zeros(6), np.full(60, 10.0)])
    x = secondary._spring(paso, loop=False, fps=24.0)
    assert x[:6].max() == pytest.approx(0.0, abs=1e-9) and x.max() > 10.5, "un resorte flojo se pasa un poco del objetivo (rebote)"
    assert abs(x[-1] - 10.0) < 0.2, "y se asienta en él"
    lento = secondary._spring(paso, loop=False, fps=6.0)
    assert not np.allclose(x[:30], lento[:30]), "los cuadros por segundo cambian cuánto tiempo pasa entre cuadros (control)"


def test_el_pelo_que_cuelga_gira_y_lo_demas_queda_igual():
    """Con el balanceo en 25° cambia el dibujo del pelo; el cuerpo de la mitad de abajo es idéntico (el resorte no mueve el esqueleto)."""
    base = M.poses.pose("idle", 0.0, C.normalize(CARD))
    a = _render(dict(base, hair_swing=0.0, hair_side=0.0), yaw=-30.0)
    b = _render(dict(base, hair_swing=25.0, hair_side=0.0), yaw=-30.0)
    assert not np.array_equal(a["mask"], b["mask"]), "el balanceo tiene que verse"
    h = a["mask"].shape[0]
    assert np.array_equal(a["albedo"][int(h * 0.62):], b["albedo"][int(h * 0.62):]), "de la cintura para abajo no cambia nada"
    assert np.allclose(a["rig"].J["head"], b["rig"].J["head"])


def test_cada_accion_tiene_su_nombre_en_espanol():
    for n in M.poses.ACTIONS:
        assert isinstance(M.poses.label(n), str) and M.poses.label(n) and M.poses.label(n) != n, n
    assert {M.poses.label(n) for n in M.poses.ACTIONS} >= {"caminar", "correr", "disparar", "vuelta completa"}
    assert M.poses.label("caminar") == "caminar" and M.poses.label("inexistente") == "inexistente"


# ───────────────────────────────────────────────────────────── alcance de brazos y piernas
def _gap(rig, *keys):
    return max(rig.reach_gap[k] for k in keys)


def test_un_brazo_que_agarra_algo_tiene_que_llegar_y_uno_libre_puede_estirarse_al_maximo():
    c = C.normalize(CARD)
    libre = skeleton.solve(c, {"arm_r": {"d": [0.0, 0.9, 0.0]}})                       # puño al cielo: más lejos de lo que llega
    assert libre.reach_gap["arm_r"] > 0.1 and libre.reach_ok["arm_r"], "estirado al máximo hacia su objetivo es un gesto válido"
    agarra = skeleton.solve(c, {"arm_r": {"world": [0.6, 1.2, 0.9]}})                  # tiene que sostener algo que está fuera de su alcance
    assert agarra.reach_gap["arm_r"] > 0.1 and not agarra.reach_ok["arm_r"], "el control tiene que fallar: no llega a lo que agarra"
    cerca = skeleton.solve(c, {"arm_r": {"world": [-0.12, 0.62, 0.15]}})
    assert cerca.reach_ok["arm_r"] and cerca.reach_gap["arm_r"] == 0.0


def test_el_pie_que_pisa_el_suelo_siempre_llega_porque_la_cadera_baja():
    c = C.normalize(CARD)
    pose = {"leg_l": {"d": [0.0, 0.0, 0.40]}, "leg_r": {"d": [0.0, 0.0, -0.40]}}       # zancada exagerada, los dos pies en el suelo
    rig = skeleton.solve(c, pose)
    assert all(rig.reach_ok.values()) and _gap(rig, "leg_l", "leg_r") < 0.008
    reposo = skeleton.solve(c, {}).J["pelvis"][1]
    en_el_aire = skeleton.solve(c, {"leg_r": {"d": [0.0, 0.25, 0.70]}})                # un pie en el aire que no llega a donde se lo pide no obliga a bajar la cadera
    assert en_el_aire.J["pelvis"][1] == pytest.approx(reposo) and en_el_aire.reach_gap["leg_r"] > 0.05 and en_el_aire.reach_ok["leg_r"]
    assert rig.J["pelvis"][1] < reposo - 0.02, "la cadera tuvo que bajar para que los pies lleguen al suelo"
    # los huesos no se estiran para llegar
    assert audit.bone_deviation([rig, skeleton.solve(c, {})]) < 0.5


@pytest.mark.parametrize("kind", ["rifle", "shotgun"])
@pytest.mark.parametrize("name", M.poses.ACTIONS)
def test_la_mano_de_apoyo_llega_al_arma_de_dos_manos_en_cualquier_accion(kind, name):
    c = C.normalize(dict(CARD, gear=[{"kind": kind, "slot": "hand_r"}]))
    for p in M.poses.clip(name, 6, c):
        sc, rig, info = M.build_scene(c, p, yaw=0.0)
        assert rig.reach_gap["arm_l"] <= 0.004 + 1e-6 and all(rig.reach_ok.values()), (name, kind, rig.reach_gap)


def test_sin_acercar_el_arma_la_mano_de_apoyo_no_llegaba_control_negativo():
    """El problema que había: con el fusil en guardia baja el agarre del guardamanos queda a más de un brazo del hombro. `build_scene` acerca el arma; la versión ingenua no."""
    from kernel_ai.character.mannequin import props
    c = C.normalize(dict(CARD, gear=[{"kind": "rifle", "slot": "hand_r"}]))
    p = M.poses.pose("idle", 0.0, c)
    rig0 = skeleton.solve(c, p)
    side, target = props.support_target(rig0, c)
    ingenuo = skeleton.solve(c, skeleton.merge_pose(p, {"arm_" + side: {"world": target.tolist()}}))
    assert ingenuo.reach_gap["arm_" + side] > 0.08 and not ingenuo.reach_ok["arm_" + side]
    sc, rig, info = M.build_scene(c, p, yaw=0.0)
    assert rig.reach_gap["arm_" + side] <= 0.004
    assert np.linalg.norm(rig.J["wr_r"] - rig0.J["wr_r"]) > 0.05, "para llegar, el arma se acercó al cuerpo"


def test_la_duracion_de_cada_gesto_manda_los_cuadros_por_segundo():
    assert M.poses.cycle_seconds("run") < M.poses.cycle_seconds("walk") < M.poses.cycle_seconds("turn")
    assert M.poses.clip_fps("run", 16) > M.poses.clip_fps("walk", 16) > M.poses.clip_fps("turn", 16)
    assert all(6 <= M.poses.clip_fps(n, f) <= 24 for n in M.poses.ACTIONS for f in (8, 12, 16, 24))
    assert M.poses.cycle_seconds("caminar") == M.poses.cycle_seconds("walk"), "los alias valen igual"


# ───────────────────────────────────────────────────────────── cara viva: parpadeo y expresión de la pose
def _cara(pose, px=480):
    return M.render(CARD, pose, yaw=15.0, px=px, faces=True, ground_shadow=False, cam={"ppu": px * 1.55, "cx": 0.0, "cy": 0.93})


def test_el_parpadeo_es_un_cuadro_cerrado_y_otro_a_medias_y_se_ve_en_la_cara():
    cl = M.poses.clip("idle", N, CARD)
    b = [p.get("blink", 0.0) for p in cl]
    i = b.index(1.0)
    assert b.count(1.0) == 1 and b[(i + 1) % N] == pytest.approx(0.55) and sum(1 for v in b if v) == 2, b
    assert M.poses.clip("idle", N, CARD)[i]["blink"] == 1.0, "siempre cae en el mismo cuadro (nada al azar)"
    assert not any("blink" in p for p in M.poses.clip("hit", N, CARD) + M.poses.clip("jump", N, CARD)), "al recibir un golpe o saltar no se parpadea"
    base = {k: v for k, v in cl[i - 1].items() if k != "blink"}
    abierto, cerrado = _cara(base), _cara({**base, "blink": 1.0})
    mitad = _cara({**base, "blink": 0.55})
    dif = lambda a, b: int((np.abs(a["albedo"] - b["albedo"]).sum(-1) > 0.05).sum())          # noqa: E731
    assert dif(abierto, cerrado) > 60, "el ojo cerrado se ve distinto del abierto"
    assert dif(abierto, mitad) > 10 and dif(abierto, mitad) < dif(abierto, cerrado), "a medias, se nota menos que cerrado"
    assert dif(abierto, _cara({**base, "blink": 0.0})) == 0, "sin parpadeo el dibujo es idéntico (control)"
    # lo que cambia es la cara: el cuerpo del cuadro queda igual
    head = list(abierto["parts"]).index("head")
    cambia = (np.abs(abierto["albedo"] - cerrado["albedo"]).sum(-1) > 0.05)
    assert cambia.sum() > 0 and (abierto["part"][cambia] == head).mean() > 0.95


def test_la_pose_puede_pedir_una_expresion_y_si_no_manda_la_ficha():
    base = M.poses.pose("idle", 0.0, C.normalize(CARD))
    neutra = _cara(base)
    asustada = _cara({**base, "expr": "scared"})
    assert int((np.abs(neutra["albedo"] - asustada["albedo"]).sum(-1) > 0.05).sum()) > 80, "con «scared» la cara cambia (boca abierta, cejas)"
    ficha = dict(CARD, face={"expr": "smile"})
    sonriendo = M.render(ficha, base, yaw=15.0, px=480, faces=True, ground_shadow=False, cam={"ppu": 480 * 1.55, "cx": 0.0, "cy": 0.93})
    assert not np.array_equal(sonriendo["albedo"], neutra["albedo"]), "la expresión de la ficha sigue valiendo cuando la pose no pide ninguna"
    golpe = M.poses.clip("hit", N, CARD)
    assert golpe[N // 4]["expr"] == "scared"
