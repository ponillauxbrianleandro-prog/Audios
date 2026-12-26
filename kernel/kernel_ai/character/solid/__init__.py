"""Personaje sólido en capas: CUERPO → ROPA → PINCEL. Reusa el modelo 3D de `mesh3d` (piezas con su malla delantera y trasera, huesos, renderizador y GLB para Blender)."""
from .capas import construir, matrices, penetraciones, resolver, pose_relativa, informe, cobertura, poner, barrido_de_poses  # noqa: F401
