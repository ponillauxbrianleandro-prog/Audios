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


def build_scene(card: dict, pose: dict | None = None, yaw: float = 0.0, pitch: float = 0.0, lod: int = 2):
    """Ficha + pose + vista -> (escena de primitivas, esqueleto ya girado, info del arma). Función pura: no lee archivos ni imágenes."""
    card = normalize(card)
    pose = dict(pose or {})
    rig = skeleton.solve(card, pose)
    # armas de dos manos: la mano de apoyo busca el agarre del arma
    side, target = props.support_target(rig, card)
    if side is not None and (pose.get("two_hand") or props.held_item(card)[1]["kind"] in props.TWO_HAND):
        pose = skeleton.merge_pose(pose, {"arm_" + side: {"world": target.tolist()}})
        rig = skeleton.solve(card, pose)
    skeleton.apply_view(rig, yaw, pitch)
    sc = sdf3.Scene3()
    body.add_body(sc, rig, card, wardrobe.coverage(card), lod)
    wardrobe.add_wardrobe(sc, rig, card, lod)
    info = props.add_props(sc, rig, card)
    return sc, rig, info


def render(card: dict, pose: dict | None = None, yaw: float = 0.0, pitch: float = 0.0, px: int = 640, lod: int = 2, light: dict | None = None,
           ground_shadow: bool = True, faces: bool = True, width: int | None = None, cam: dict | None = None) -> dict:
    """Dibuja el personaje: devuelve un dict con `albedo`, `light`, `rgb`, `mask`, `part` (ids), `roles`, `parts`, `depth`, `normal`, `cam`, `rig`."""
    card = normalize(card)
    sc, rig, info = build_scene(card, pose, yaw, pitch, lod)
    c = cam or {}
    cam = sdf3.Camera(int(width or px * 0.62), px, float(c.get('ppu', px / 1.08)), float(c.get('cx', 0.0)), float(c.get('cy', 0.5)))
    buf = sdf3.rasterize(sc, cam)
    sh = sdf3.shade(buf, cardmod.role_colors(card), cardmod.gloss_roles(card), light)
    found = face.draw_face(sh, buf, rig, card, lod) if faces else {}
    sh["rgb"] = np.clip(sh["albedo"] * sh["light"][..., None] + sh["spec"][..., None] * 0.85, 0, 1).astype(F) * sh["mask"][..., None]
    sh.update(part=buf.part, role=buf.role, roles=buf.roles, parts=buf.parts, depth=buf.depth, normal=buf.normal, cam=cam, rig=rig, held=info, face=found,
              seconds=buf.seconds, card=card)
    return sh
