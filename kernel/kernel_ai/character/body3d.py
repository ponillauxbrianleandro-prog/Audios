"""El «cuerpo» 3D: tu personaje inflado desde su silueta, con su arte pintado encima (3D+2D) o con luz realista (3D). Hace lo mismo que el
cuerpo 2D (otra pose, otra cara, animaciones) y además vuelta de cámara, malla, texturas y exportación GLB para Blender."""
from __future__ import annotations

import dataclasses
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from . import animate, gltf, materials as materials_mod, mesh3d, poses, puppet as puppet_mod
from .rig import body_height
from .trainer import _save, skeleton_image

DEMO_YAW = 22.0                               # las imágenes nuevas se miran un poco de costado: se ve que es 3D
SWING = 16.0                                  # la cámara se hamaca en las animaciones


def _u8(a):
    return (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)


class Body3D:
    def __init__(self, analyses: dict, main_seq: int, order: dict, *, realistic: bool, art: np.ndarray | None = None, check=None, profile=None):
        a = analyses[main_seq]
        self.kind = "3d" if realistic else "3d2d"
        self.mode = self.kind
        self.analysis, self.order, self.face = a, order, a.face
        # 3D+2D: las piezas salen de TU arte vuelto a pintar desde cero; 3D: de la imagen original (conserva el detalle fotográfico)
        puppet = puppet_mod.build(art, a.mask, a.joints, a.face) if art is not None else a.puppet
        self.puppet = materials_mod.apply_softness(puppet, order.get("materials"))
        others = [x for k, x in analyses.items() if k != main_seq]
        self.side = next((x for x in others if x.view == "side"), None)
        self.profile = profile if self.side is None else None
        self.back = next((x for x in others if x.view == "back"), None)
        mats = order.get("materials") or {}
        self.metal_parts = tuple(n for n, uses in materials_mod.resolve(self.puppet, mats).items()
                                 if any(m in ("metal", "oro", "bronce") and sel is None for m, sel in uses))
        self.base = materials_mod.textures(self.puppet, materials=mats or None, states=order.get("states"), face=self.face)
        self.model = mesh3d.build(self.puppet, textures=self.base, side=self.side, back=self.back, metal_parts=self.metal_parts, profile=self.profile)
        self._cache: dict = {"neutral": self.model}
        if check:
            check()

    # ------------------------------------------------------------------------------------------ piezas y caras
    def textures(self, expr: str):
        if expr in (None, "neutral"):
            return self.base
        return materials_mod.textures(self.puppet, materials=self.order.get("materials"), states=self.order.get("states"), face=self.face,
                                      expr=expr)

    def _model(self, expr: str):
        expr = expr or "neutral"
        if expr not in self._cache:
            tex = self.textures(expr)
            parts = []
            for p in self.model.parts:
                if p.name == "head" and p.name in tex:
                    p = dataclasses.replace(p, front=mesh3d.prepare_texture(np.asarray(tex[p.name], np.float32) / 255.0))
                parts.append(p)
            self._cache[expr] = dataclasses.replace(self.model, parts=parts)
        return self._cache[expr]

    def box(self, pose_list=()):
        return animate.fit_box(self.puppet, pose_list)

    # ------------------------------------------------------------------------------------------ imágenes
    def front_view(self) -> tuple[np.ndarray, np.ndarray]:
        """El modelo visto de frente en TU pose, del mismo tamaño que la imagen: -> (rgb, alfa)."""
        a = self.analysis
        model = self._model("neutral")
        T = mesh3d.matrices(model, poses.pose_from_joints(a.joints))
        h, w = a.mask.shape
        return mesh3d.render(model, T, size=(w, h), mode=self.mode, yaw=0.0)

    def layer(self, pose_deg: dict, expr: str, *, yaw: float | None = None):
        """Solo el personaje (RGBA sin fondo ni sombra) y sus puntos, para ponerlo en otra escena."""
        yaw = DEMO_YAW if yaw is None else yaw
        x0, y0, x1, y1 = self.box([pose_deg])
        model = self._model(expr)
        T = mesh3d.matrices(model, pose_deg)
        rgb, alpha = mesh3d.render(model, T, size=(x1 - x0, y1 - y0), offset=(-x0, -y0), yaw=yaw, mode=self.mode)
        img = Image.fromarray(_u8(np.dstack([rgb, alpha])), "RGBA")
        posed = mesh3d.joints_posed(model, T)
        names = list(posed)
        ground_model = max(model.joints["ankle_L"][1], model.joints["ankle_R"][1])
        pts = mesh3d.project(model, np.stack([posed[n] for n in names]), mesh3d.view_matrix(yaw, 0.0), ground_model)
        return img, {n: (float(p[0] - x0), float(p[1] - y0)) for n, p in zip(names, pts)}

    def render(self, pose_deg: dict, expr: str, background, *, yaw: float | None = None, sway: float = 0.0, pitch: float = 0.0,
               zoom: float = 1.0, box=None):
        """-> (PIL RGB con sombra, máscara float del personaje, puntos en coordenadas de la salida). `box`: el lienzo (para que todos
        los cuadros de una animación midan lo mismo)."""
        yaw = DEMO_YAW if yaw is None else yaw
        x0, y0, x1, y1 = box or self.box([pose_deg])
        W, H = max(1, round((x1 - x0) * zoom)), max(1, round((y1 - y0) * zoom))
        model = self._model(expr)
        T = mesh3d.matrices(model, pose_deg)
        rgb, alpha = mesh3d.render(model, T, size=(W, H), offset=(-x0, -y0), yaw=yaw, pitch=pitch, mode=self.mode, sway=sway, zoom=zoom)
        if isinstance(background, Image.Image):
            bg = background.convert("RGBA").resize((W, H), Image.LANCZOS) if background.size != (W, H) else background.convert("RGBA")
        else:
            bg = Image.new("RGBA", (W, H), tuple(background or animate.CANVAS_BG) + (255,))
        bg = bg.copy()
        J = model.joints
        H_body = body_height(J)
        root = pose_deg.get("root", (0.0, 0.0))
        ground = max(J["ankle_L"][1], J["ankle_R"][1]) + H_body * 0.045 - y0
        cx = (J["ankle_L"][0] + J["ankle_R"][0]) / 2 + root[0] * H_body - x0
        width = abs(J["ankle_R"][0] - J["ankle_L"][0]) + H_body * 0.28
        bg.alpha_composite(animate._shadow((W, H), cx * zoom, ground * zoom, width * zoom, max(0.0, -root[1] * H_body) * zoom,
                                           H_body * zoom))
        base = np.asarray(bg.convert("RGB"), np.float32) / 255.0
        out = base * (1 - alpha[..., None]) + rgb * alpha[..., None]
        ground_model = max(J["ankle_L"][1], J["ankle_R"][1])
        V = mesh3d.view_matrix(yaw, pitch)
        posed = mesh3d.joints_posed(model, T)
        names = list(posed)
        pts = mesh3d.project(model, np.stack([posed[n] for n in names]), V, ground_model)
        joints = {n: (float((p[0] - x0) * zoom), float((p[1] - y0) * zoom)) for n, p in zip(names, pts)}
        return Image.fromarray(_u8(out)), alpha, joints

    def animation(self, action: str, background, *, frames: int = 24, check=None, progress=None, max_side: int = 640) -> list:
        sway = animate.sway_series(self.puppet, action, frames) if any(p.soft for p in self.puppet.parts) else [0.0] * frames
        loop = [poses.action_pose(action, i / frames) for i in range(frames)]
        box = self.box(loop)
        x0, y0, x1, y1 = box
        scale = min(1.0, max_side / max(x1 - x0, y1 - y0))
        out = []
        for i in range(frames):
            if check:
                check()
            expr = "cerrados" if action == "natural" and i in (frames // 2, frames // 2 + 1) else "neutral"
            yaw = SWING * math.sin(2 * math.pi * i / frames)
            im, _a, _j = self.render(loop[i], expr, background, yaw=yaw, sway=sway[i], zoom=scale, box=box)
            out.append(im)
            if progress:
                progress((i + 1) / frames)
        return out

    def turntable(self, *, frames: int = 24, check=None, max_side: int = 480) -> list:
        pose = dict(poses.pose_from_joints(self.analysis.joints), expr="neutral")
        box = self.box([pose])
        x0, y0, x1, y1 = box
        scale = min(1.0, max_side / max(x1 - x0, y1 - y0))
        out = []
        for i in range(frames):
            if check:
                check()
            im, _a, _j = self.render(pose, "neutral", None, yaw=360.0 * i / frames, zoom=scale, box=box)
            out.append(im)
        return out

    def skeleton(self, pose_deg: dict) -> Image.Image:
        x0, y0, x1, y1 = self.box([pose_deg])
        model = self.model
        T = mesh3d.matrices(model, pose_deg)
        V = mesh3d.view_matrix(DEMO_YAW)
        ground = max(model.joints["ankle_L"][1], model.joints["ankle_R"][1])
        posed = mesh3d.joints_posed(model, T)
        names = list(posed)
        pts = mesh3d.project(model, np.stack([posed[n] for n in names]), V, ground)
        J = {n: (float(p[0] - x0), float(p[1] - y0)) for n, p in zip(names, pts)}
        base = np.ones((y1 - y0, x1 - x0, 3), np.float32) * 0.96
        return skeleton_image(base, J, dim=1.0)

    # ------------------------------------------------------------------------------------------ procedimiento y archivo
    def texture_sheet(self) -> Image.Image:
        """Texturas de cada pieza: arriba las de adelante, abajo las de atrás."""
        parts = self.model.parts
        cell = max(max(p.front.shape[0], p.front.shape[1]) for p in parts)
        cell = min(cell, 260)
        cols = len(parts)
        sheet = Image.new("RGB", (cols * (cell + 10) + 10, 2 * (cell + 10) + 10), (232, 231, 227))
        for i, p in enumerate(parts):
            for row, tex in enumerate((p.front, p.back)):
                im = Image.fromarray(_u8(tex), "RGBA")
                im.thumbnail((cell, cell), Image.LANCZOS)
                x = 10 + i * (cell + 10) + (cell - im.width) // 2
                y = 10 + row * (cell + 10) + (cell - im.height) // 2
                sheet.paste(im, (x, y), im)
        return sheet

    def save_model(self, folder: Path, target: np.ndarray, progress=None, check=None) -> dict:
        """Guarda model.glb, la vuelta de cámara y las imágenes del procedimiento 3D. -> sección «model» del resultado."""
        from .reconstruct import similarity

        a = self.analysis
        box = self.box()
        size = (box[2] - box[0], box[3] - box[1])
        steps = []

        def step(title, detail, image, name, max_side=1400):
            steps.append({"title": title, "detail": detail, "image": _save(image, folder, f"steps/{name}", max_side), "strokes": 0})

        views = [k for k, x in (("costado", self.side), ("espalda", self.back)) if x is not None]
        step("Silueta", "La silueta exacta de tu personaje es el molde del modelo." + (f" También uso tu vista de {' y '.join(views)}." if views else
             " Con una foto de costado y otra de espalda el volumen mejora."), skeleton_image(target, a.joints), "m_silueta.jpg", 1024)
        if progress:
            progress(0.1, "malla")
        coarse = mesh3d.build(self.puppet, textures=self.base, side=self.side, back=self.back, profile=self.profile,
                              step=max(4, int(round(body_height(self.puppet.joints) / 34))))
        step("Malla 3D", "Cada pieza se infla según su ancho; los triángulos siguen el borde de la silueta (acá, simplificada).",
             mesh3d.wireframe(coarse, size, (-box[0], -box[1]), yaw=28.0), "m_malla.png", 1200)
        step("Texturas", "Cada pieza lleva su dibujo; la parte de atrás sale de tu vista de espalda o se estima a partir del frente.",
             self.texture_sheet(), "m_texturas.jpg", 1600)
        rgb, alpha = self.front_view()
        h, w = a.mask.shape
        bg = np.median(target[a.mask < 0.5], axis=0) if (a.mask < 0.5).mean() > 0.02 else np.array([0.96, 0.96, 0.95])
        front = rgb * alpha[..., None] + bg.astype(np.float32) * (1 - alpha[..., None])
        front_name = _save(Image.fromarray(_u8(front)), folder, "model_front.png")
        metrics = similarity(front.astype(np.float32), target, a.mask > 0.5)
        metrics["pct"] = round(float(max(0.0, min(1.0, metrics["ssim"]))) * 100, 2)
        step("De frente", f"El modelo visto como tu imagen: {metrics['pct']:.1f} % de parecido antes de cualquier retoque.",
             Image.fromarray(_u8(front)), "m_frente.jpg", 1024)
        if progress:
            progress(0.3, "vuelta de cámara")
        turn = self.turntable(check=check)
        cols = 6
        tw, th = turn[0].size
        sheet = Image.new("RGB", (tw * cols, th), animate.CANVAS_BG)
        for k in range(cols):
            sheet.paste(turn[(k * len(turn)) // cols], (k * tw, 0))
        step("Vuelta completa", "El mismo modelo girando: frente, costado y espalda.", sheet, "m_vuelta.jpg", 1800)
        info_turn = animate.save(turn, folder, "turntable")
        if progress:
            progress(0.7, "archivo 3D")
        exported = gltf.export(self.model, folder / "model.glb", unlit=self.kind == "3d2d", name="personaje", check=check)
        section = {"key": "model", "title": "Tu personaje en 3D" + (" con tu arte pintado encima" if self.kind == "3d2d" else ""),
                   "image": front_name, "compare": "original.png", "metrics": metrics, "model": "model.glb",
                   "turntable": info_turn.get("webp") or info_turn.get("gif"), "gif": info_turn.get("gif"),
                   "notes": self.model.notes, "triangles": exported["triangles"], "actions": exported["actions"], "steps": steps}
        return section
