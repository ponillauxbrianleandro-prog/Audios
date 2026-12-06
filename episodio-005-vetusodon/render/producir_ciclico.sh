#!/bin/bash
# Productor de sprites 3D con reinicio periódico: el proceso de Blender acumula memoria (≈ 7,7 GB tras 1 h) y compite con el render de planos.
# Reanudable: criatura_3d_cola.py salta los planos con marca spr/<plano>.ok. Se detiene con `pkill -f producir_ciclico`.
cd "$(dirname "$0")"
while true; do
  taskset -c 2,3 nice -n 19 timeout 5400 /home/user/Audios/.venv_bpy/bin/python criatura_3d_cola.py producir --adelante 100 --espera >> /tmp/producir_ciclico.log 2>&1
  sleep 2
done
