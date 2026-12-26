"""Lo que se hace con una réplica ya hecha: otras poses y animación (`pose`) y el personaje sólido en capas (`solid`). Lee el modelo o la imagen y escribe la evidencia; los repintadores no abren archivos."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import numpy as np
from PIL import Image

from . import model as M
from . import paint, pose


def _cargar(model_path) -> dict:
    p = Path(model_path)
    txt = gzip.open(p, "rt", encoding="utf-8").read() if p.suffix == ".gz" else p.read_text(encoding="utf-8")
    return M.expand(json.loads(txt))


def poses(model_path, salida, *, cuadros: int = 8, amplitud: float = 18.0, progreso=None) -> dict:
    """Hoja de poses de una réplica: pose cero + un ciclo de balanceo. Pixel art: todos los cuadros; pintada (≈ 45 s por cuadro): 3 cuadros. Devuelve las medidas de la pose más movida."""
    salida = Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    m = _cargar(model_path)
    pintada = m.get("mode") == "painted"
    rig = pose.auto_rig(m)
    ciclo = pose.ciclo(rig, cuadros, amplitud)
    elegidos = [0, cuadros // 4, (3 * cuadros) // 4] if pintada else list(range(cuadros))
    base = paint.repaint(m)
    imgs, medidas, por_cuadro = [base], None, []
    fondo = pose.fondo_pintada(m) if pintada else None          # lo tapado se completa una vez por modelo (≈ 15 s)
    for n, i in enumerate(elegidos):
        if progreso:
            progreso(n / len(elegidos), f"pose {n + 1}/{len(elegidos)}")
        if i == 0:
            continue
        p = pose.posar(m, ciclo[i], rig=rig, fondo=fondo)
        im = paint.repaint(p)
        imgs.append(im)
        if medidas is None or i == cuadros // 4:
            medidas = pose.medir_pose(m, p, base, im)
        if pintada:                                                                    # medidas que PUEDEN fallar (las de paleta y largo de trazo son tautologías en una rotación rígida)
            pl = pose.planos_pintada(p)
            fan = pose.fantasmas_pintada(m, p, base, im)
            area = base.shape[0] * base.shape[1]
            res = pose.residuo_pintada(m, p, base, im)
            ok_c = bool(pl["pct"] <= 1.0 and fan <= 0.001 * area and res["pct"] <= 10.0)
            por_cuadro.append({"cuadro": i, "planos_px": pl["planos_px"], "planos_pct_de_la_silueta": pl["pct"], "fantasmas_px": fan, "residuo_en_el_lugar_original_px": res["residuo_px"], "residuo_pct_de_lo_desocupado": res["pct"], "ok": ok_c})
    forzada = pose.posar(m, {k: 1e-6 for k in rig}, rig=rig)                          # pose cero FORZADA: recorre todo el camino (1e-6° en cada parte); con ángulos 0 `posar` devuelve el modelo sin tocarlo y eso no mide nada
    cero = bool(np.array_equal(paint.repaint(forzada), base))
    H, W = base.shape[:2]
    k = 1 if max(H, W) > 300 else 3
    fila = [np.kron(x, np.ones((k, k, 1), np.uint8)) if k > 1 else x for x in imgs]
    Image.fromarray(np.concatenate(fila, 1)).save(salida / "replica_poses.png")
    doc = {"tipo": "painted" if pintada else "pixel", "cuadros": len(imgs), "partes": list(rig), "pose_cero_identica": cero, "medidas": medidas, "angulos_del_ciclo": ciclo,
           "completa_lo_tapado": bool(pintada), "cuadros_medidos": por_cuadro, "umbrales": {"planos_pct_de_la_silueta": 1.0, "fantasmas_pct_de_la_imagen": 0.1, "residuo_pct_de_lo_desocupado": 10.0}, "pose_ok": bool(por_cuadro and all(c["ok"] for c in por_cuadro)) if pintada else None, "nota": ("Pintada: lo tapado se completa continuando el color/textura de la capa de abajo (inventado, no observado); con brazos que cruzan el cuerpo quedan salpicaduras y fantasmas: a 18° ≈ 565 px fuera de las partes que se mueven (img2_realista)." if pintada else "")}
    (salida / "replica_poses.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return doc


def solido(ref, salida, trabajo=None, *, blender: bool = False, progreso=None) -> dict:
    """Cuerpo → ropa → pincel de un personaje pixel: vistas (frente, ¾, costado, espalda), poses con el empuje de la tela, choques medidos y GLB. Con `blender`, también el render de Cycles."""
    from ..solid import capas
    from .. import gltf, mesh3d
    from . import seer
    salida = Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    a = seer.see(np.asarray(Image.open(ref).convert("RGB")))
    if a.parts is None or any(n not in a.part_names for n in ("head", "torso", "arm_l", "arm_r", "leg_l", "leg_r")):
        return {"hecho": False, "motivo": "no pude separar las partes del cuerpo de esta imagen (cabeza, torso, brazos y piernas)"}
    obs_prendas, obs_info = {}, {}
    try:                                                                                                   # prendas OBSERVADAS en la imagen original (regiones de paleta + filas del cuerpo); si no se separa ninguna, queda el cuerpo solo
        from ..solid import observadas
        obs = observadas.observar(a)
        obs_prendas = {k: v for k, v in obs["prendas"].items() if k in observadas.PRENDAS_3D and k in capas.ROPA}
        obs_info = {"celdas": {k: int(v.sum()) for k, v in obs_prendas.items()}, "notas": obs["notas"], "contorno": obs["contorno"]}
    except Exception as e:                                                                                 # noqa: BLE001  (se dice, no se esconde)
        obs_info = {"error": f"{type(e).__name__}: {e}"}
    m, ex = capas.construir(a, prendas=obs_prendas or None)
    L = next(l for l in a.layers if l.name == "personaje")
    ref_mask = L.idx >= 0
    H, W = ref_mask.shape
    bg = np.array([70, 72, 92], np.uint8)
    marcos, res = [], {}
    T0 = capas.matrices(m, capas.pose_relativa(m, {}), ex)
    rgb0, al0 = mesh3d.render(m, T0, size=(W, H), offset=(0, 0), yaw=0.0, mode="3d2d", supersample=2)
    iou = float(((al0 > .5) & ref_mask).sum() / max(1, ((al0 > .5) | ref_mask).sum()))
    poses_ = {"reposo": {}, "paso": {"thigh_L": 20, "shin_L": -15, "thigh_R": -20, "upperarm_L": 25, "forearm_L": 15}, "inclinado": {"torso": 12, "head": -8}}
    for i, (nom, yaw) in enumerate((("frente", 0.0), ("tres_cuartos", 35.0), ("costado", 90.0), ("espalda", 180.0))):
        if progreso:
            progreso(0.1 + 0.4 * i / 4, nom)
        r, al = mesh3d.render(m, T0, size=(W, H), offset=(0, 0), yaw=yaw, mode="3d2d", supersample=2)
        marcos.append((r * 255 * al[..., None] + bg * (1 - al[..., None])).astype(np.uint8))
    for nom, d in poses_.items():
        T = capas.matrices(m, capas.pose_relativa(m, d), ex)
        T2, inf = capas.resolver(m, T, ex)
        pen = capas.penetraciones(m, T2, ex)
        res[nom] = {"atraviesa": capas.penetraciones(m, T, ex)["atraviesa"], "invade_antes": capas.penetraciones(m, T, ex)["invade"], "restante_tras_empuje": pen["total"], "sin_resolver": inf["sin_resolver"]}
        if nom != "reposo":
            r, al = mesh3d.render(m, T2, size=(W, H), offset=(0, 0), yaw=25.0, mode="3d2d", supersample=2)
            marcos.append((r * 255 * al[..., None] + bg * (1 - al[..., None])).astype(np.uint8))
    Image.fromarray(np.concatenate(marcos, 1)).save(salida / "solido_vistas.png")
    info = gltf.export(m, salida / "solido.glb", unlit=True, frames=8, actions=("natural", "caminar"))
    info_pbr = gltf.export(m, salida / "solido_pbr.glb", unlit=False, frames=8, actions=("natural",))          # con luz propia del visor: color base + mapa de normales + rugosidad/metal por material
    rep = capas.informe(m, ex)
    malas = capas.texturas_incompletas(rep)
    origen = capas.origen_de_texturas(m, ex)
    prendas = sorted({v["prenda"] for v in ex["piezas"].values() if v.get("tipo") == "ropa"})
    doc = {"hecho": True, "iou_frente_vs_2d": iou, "piezas": {k: {kk: vv for kk, vv in v.items() if kk != "cubre"} for k, v in ex["piezas"].items()}, "inferidas_bajo_ropa": ex["inferidas_bajo_ropa"], "choques": res,
           "texturas_incompletas": malas, "barrido_de_poses": {k: v for k, v in capas.barrido_de_poses(m, ex, 30).items() if k != "malas"}, "origen_de_texturas": {k: v for k, v in origen.items() if k != "piezas"}, "piezas_de_textura": origen["piezas"],
           "prendas": prendas, "prendas_observadas": obs_info, "nota_prendas": ("Prendas observadas por regiones de paleta y filas del cuerpo (solid/observadas.py); solo el soldado se midió contra una anotación a mano, ver las notas" if prendas else "Esta imagen no deja separar prendas (no hay una silueta propia de ropa que Kernel pueda observar): solo hay cuerpo, no «cuerpo → ropa → pincel»"), "glb": info, "glb_pbr": info_pbr, "blender": None}
    if blender:
        from ...pro3d import blender as B
        exe = B.find()
        if exe:
            out = salida / "blender"
            B.execute(exe, dict(B.QUALITY["rapida"], glb=str(salida / "solido.glb"), out=str(out), action="natural", fraction=0.0), progress=(lambda f, msg: progreso(0.5 + 0.5 * f, msg)) if progreso else None)
            doc["blender"] = {"ejecutable": exe, "imagenes": sorted(p.name for p in out.glob("*.png"))[:8]}
        else:
            doc["blender"] = {"motivo": B.MISSING}
    (salida / "solido_medidas.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return doc
