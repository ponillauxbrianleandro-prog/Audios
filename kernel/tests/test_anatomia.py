import json
from pathlib import Path

import numpy as np
import pytest

from kernel_ai.pro3d import anatomia as A
from kernel_ai.pro3d import blender, realista

ESCENA = Path(__file__).parent / "fixtures" / "refs_usuario" / "img2_realista.escena.json"


def _escena() -> dict:
    return json.loads(ESCENA.read_text(encoding="utf-8"))


def test_los_datos_cc0_traen_cuerpo_esqueleto_y_pesos():
    a = A.cargar()
    assert len(a["bones"]) == 163 and a["V"].shape[1] == 3
    assert np.allclose(a["bw"].sum(1), 1.0, atol=1e-5)
    reposo = A.deformar(a, A.matrices(a, {}))
    assert np.abs(reposo - a["V"]).max() < 1e-4                       # sin pose no se mueve nada


def test_el_ajuste_recupera_una_pose_conocida_y_falla_con_puntos_falsos():
    a = A.cargar()
    s = _escena()
    cam = realista.camara(a, s)
    pose = {"upperarm01.L": [0.0, 0.0, 0.5], "lowerarm01.L": [0.4, 0.0, 0.0], "head": [0.0, 0.3, 0.0]}
    M = A.matrices(a, pose, (0.0, -0.4, 0.0))
    refs = A.puntos_de_referencia(a)
    xy = A.proyectar(np.array([A.mundo(a, M, refs[n]) for n in refs]), cam)
    puntos = {n: (float(x), float(y), 1.0) for n, (x, y) in zip(refs, xy)}
    bien = A.ajustar(a, puntos, cam, yaw0=-0.6)
    assert bien["rms_px"] < 3.0
    azar = np.random.default_rng(1).uniform((0, 0), s["size"], (len(refs), 2))
    mal = A.ajustar(a, {n: (float(x), float(y), 1.0) for n, (x, y) in zip(refs, azar)}, cam, yaw0=-0.6)
    assert mal["rms_px"] > 10 * bien["rms_px"]                        # control negativo: puntos sin cuerpo no ajustan


def test_la_pose_observada_de_la_referencia_realista():
    a = A.cargar()
    s = _escena()
    r = A.ajustar(a, s["puntos"], realista.camara(a, s), yaw0=s["giro_inicial_rad"], inicial=s["pose_inicial"], manos_juntas=s["manos_juntas"])
    assert r["rms_px"] < 9.0                                          # medido 7,16 px; el peor es el hombro tapado


def test_los_rasgos_cambian_solo_la_cara():
    a = A.cargar()
    b = A.morfar(a, {"ojo_grande": 1.0, "cara_redonda": 0.5, "nariz_punta": -0.5})
    d = np.linalg.norm(b["V"] - a["V"], axis=1)[np.unique(a["f_body"])]
    cuello = a["head"][a["index"]["neck01"]][1]
    assert d.max() > 0.01 and d[a["V"][np.unique(a["f_body"]), 1] < cuello - 1.0].max() == 0.0
    assert np.array_equal(A.morfar(a, {})["V"], a["V"])
    with pytest.raises(KeyError):
        A.morfar(a, {"no_existe": 1.0})


@pytest.mark.slow
@pytest.mark.skipif(not blender.find(), reason="sin Blender")
def test_el_render_3d_sale_sin_la_imagen(tmp_path):
    from PIL import Image
    datos, s, _ = realista.preparar(_escena())
    s["muestras"], s["escala"] = 4, 0.5
    out = realista.renderizar(datos, s, tmp_path / "r.png")
    im = np.asarray(Image.open(out).convert("RGB"), float)
    assert im.shape[:2] == (204, 367) and im.std() > 20


def test_la_cara_se_ajusta_a_puntos_observados_y_un_control_cruzado_no():
    """Puntos generados con rasgos conocidos: el ajuste los recupera. Control negativo: con los puntos permutados el error queda mucho más alto."""
    import json
    from pathlib import Path

    import numpy as np

    from kernel_ai.pro3d import anatomia as A
    from kernel_ai.pro3d import realista as R

    escena = json.loads((Path(R.__file__).parent / "escenas" / "bano_realista.json").read_text(encoding="utf-8"))
    a = A.cargar()
    cam = R.camara(a, escena)
    aj = A.ajustar(a, escena["puntos"], cam, yaw0=escena["giro_inicial_rad"], inicial=escena["pose_inicial"], manos_juntas=True)
    b = A.morfar(a, {"cara_joven": 0.4, "cara_redonda": 0.3, "boca_ancha": 0.3, "nariz_larga": -0.3})
    refs = A.puntos_de_la_cara(a)
    P = A.proyectar(A.deformar(b, A.matrices(b, aj["pose"], aj["root"], aj["root_t"])), cam)
    puntos = {n: [float(P[i][0]), float(P[i][1]), 1.0] for n, i in refs.items()}
    r = A.ajustar_cara(a, puntos, cam, aj["pose"], aj["root"], aj["root_t"])
    assert r["rms_px"] < 1.0 and r["rms_px"] < r["rms_inicial_px"]
    nombres = list(puntos)
    permutados = dict(zip(nombres, [puntos[n] for n in np.random.default_rng(1).permutation(nombres)]))
    mal = A.ajustar_cara(a, permutados, cam, aj["pose"], aj["root"], aj["root_t"])
    assert mal["rms_px"] > 4 * r["rms_px"]
    assert len(A.bordes_de_parpado(a)["sup_L"]) >= 4
