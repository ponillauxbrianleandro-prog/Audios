"""Réplica (Kernel 0.4): el personaje como un MODELO de silueta → partes → volumen → detalle, sin ningún píxel de la imagen.

Qué hay acá y quién lee qué (esto es lo que hace verificable «idéntico sin ver la imagen»):
  · `seer`   — LA ÚNICA etapa que mira la imagen (cuadrícula, paleta, capas, silueta, partes). Devuelve números.
  · `build`  — de lo visto arma el modelo (JSON: capas, paleta, partes, trazos).
  · `train`  — entrena hasta igualar: cada ronda repinta DESDE EL MODELO, mide, y agrega los trazos que más corrigen.
  · `paint`  — el repintado: solo recibe el modelo. No importa lectores de imágenes ni de la biblioteca (lo revisa `verify` con el árbol de sintaxis).
  · `verify` — repite el dibujo con la imagen borrada y con basura en su lugar, byte a byte, y trae su control negativo (un repintador tramposo que lee la imagen tiene que fallar).
  · `report` — imágenes del procedimiento (etapas, original | réplica | diferencia, curva de aprendizaje)."""
