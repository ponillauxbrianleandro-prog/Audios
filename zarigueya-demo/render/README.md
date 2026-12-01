# Render de la zarigüeya (dibujo por código)
Requisitos: `pip install skia-python numpy pillow` + `ffmpeg` (en Linux headless: `apt-get install libegl1`).

    python3 main.py --out /ruta/frames          # 300 frames 1920x1080 (~9 min en 4 núcleos)
    python3 main.py --out /ruta/frames --only 165   # un frame suelto
    python3 main.py --encode /ruta/frames ../zarigueya_demo.mp4

Módulos: `fur.py` (motor de pelaje), `opossum.py` (rig + guion), `scene.py` (capas/vegetación),
`fauna.py` (búho, mapache), `fx.py` (viento, polvo, hojas, piedrita, insectos, post), `common.py`.
