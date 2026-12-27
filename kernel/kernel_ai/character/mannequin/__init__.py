"""Maniquí: un cuerpo 3D articulado con ropa y equipo que se dibuja a partir de una FICHA DE DISEÑO y una pose, sin mirar nunca la imagen de nadie.

    from kernel_ai.character import mannequin as M
    r = M.render(card, pose=M.poses.pose("walk", 0.25, card), yaw=-35, px=640)

`render` devuelve los búferes que consumen los estilizadores (`style.py`): albedo, luz, máscara, partes, profundidad y normales."""
from __future__ import annotations

import numpy as np

from . import body, card as cardmod, face, poses, props, sdf3, skeleton, wardrobe
from .card import default_card, normalize

F = np.float32
CHAR_H = 1.0
SUPPORT_TOL = 0.004         # la mano de apoyo tiene que quedar a menos de 0,4 % de la altura del agarre del arma


def build_scene(card: dict, pose: dict | None = None, yaw: float = 0.0, pitch: float = 0.0, lod: int = 2):
    """Ficha + pose + vista -> (escena de primitivas, esqueleto ya girado, info del arma). Función pura: no lee archivos ni imágenes."""
    card = normalize(card)
    pose = dict(pose or {})
    rig = skeleton.solve(card, pose)
    # armas de dos manos: la mano de apoyo busca el agarre del arma; si el brazo no llega, el arma se acerca al cuerpo (la mano principal la trae hacia el hombro de apoyo)
    side, target = props.support_target(rig, card)
    if side is not None and (pose.get("two_hand") or props.held_item(card)[1]["kind"] in props.TWO_HAND):
        main = "r" if side == "l" else "l"
        base = pose
        for _ in range(5):
            pose = skeleton.merge_pose(base, {"arm_" + side: {"world": target.tolist()}})
            rig = skeleton.solve(card, pose)
            gap = rig.reach_gap["arm_" + side]
            if gap <= SUPPORT_TOL:
                break
            shift = skeleton.unit(rig.J["sh_" + side] - target) * (gap + 0.002)
            base = skeleton.merge_pose(base, {"arm_" + main: {"world": (rig.J["wr_" + main] + shift).tolist()}})
            rig0 = skeleton.solve(card, base)
            side2, target2 = props.support_target(rig0, card)
            if side2 is None or rig0.reach_gap["arm_" + main] > SUPPORT_TOL:
                break                                              # la mano principal ya no puede acercarse más: se deja lo mejor que llegó
            side, target = side2, target2
    skeleton.apply_view(rig, yaw, pitch)
    sc = sdf3.Scene3()
    body.add_body(sc, rig, card, wardrobe.coverage(card), lod)
    wardrobe.add_wardrobe(sc, rig, card, lod)
    info = props.add_props(sc, rig, card)
    return sc, rig, info


def render(card: dict, pose: dict | None = None, yaw: float = 0.0, pitch: float = 0.0, px: int = 640, lod: int = 2, light: dict | None = None,
           ground_shadow: bool = True, faces: bool = True, width: int | None = None, cam: dict | None = None, texture: bool = False) -> dict:
    """Dibuja el personaje: devuelve un dict con `albedo`, `light`, `rgb`, `mask`, `part` (ids), `roles`, `parts`, `depth`, `normal`, `cam`, `rig`."""
    card = normalize(card)
    sc, rig, info = build_scene(card, pose, yaw, pitch, lod)
    c = cam or {}
    cam = sdf3.Camera(int(width or px * 0.62), px, float(c.get('ppu', px / 1.08)), float(c.get('cx', 0.0)), float(c.get('cy', 0.5)))
    buf = sdf3.rasterize(sc, cam)
    sh = sdf3.shade(buf, cardmod.role_colors(card), cardmod.gloss_roles(card), light)
    found = face.draw_face(sh, buf, rig, card, lod) if faces else {}
    if texture and lod >= 2:
        face.hair_strands(sh, buf, rig, card)
    sh["rgb"] = np.clip(sh["albedo"] * sh["light"][..., None] + sh["spec"][..., None] * 0.85, 0, 1).astype(F) * sh["mask"][..., None]
    sh.update(part=buf.part, role=buf.role, roles=buf.roles, parts=buf.parts, depth=buf.depth, normal=buf.normal, cam=cam, rig=rig, held=info, face=found,
              seconds=buf.seconds, card=card)
    return sh
