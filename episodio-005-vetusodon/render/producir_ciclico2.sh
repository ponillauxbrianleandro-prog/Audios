#!/bin/bash
# Segundo productor de sprites 3D (núcleos 0,1) para el tramo medio de la película: trabaja desde el plano 300 en adelante, sin pasar de 70 planos con marca
# (la cuenta incluye las marcas del primer productor, así que nunca le quita turno). Reinicio cada 30 min para que Blender no acumule memoria.
# Reanudable: salta los planos con marca spr/<plano>.ok. Se detiene con `pkill -f producir_ciclico2`.
cd "$(dirname "$0")"
while true; do
  taskset -c 0,1 nice -n 19 timeout 1800 /home/user/Audios/.venv_bpy/bin/python criatura_3d_cola.py producir --desde 300 --adelante 70 --espera >> /tmp/producir_ciclico2.log 2>&1
  sleep 2
done
