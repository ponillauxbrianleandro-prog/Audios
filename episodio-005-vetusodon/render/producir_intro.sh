#!/bin/bash
# Sprites 3D de los planos del opening (0-30), un productor de varios en paralelo (los bloqueos por plano evitan repetir trabajo).
# Se repite hasta que su registro diga «PRODUCCION: COMPLETA» (o se agoten 4 intentos por reinicios de memoria).
cd "$(dirname "$0")"
LOG=/tmp/producir_intro_$1.log
: > "$LOG"
for k in 1 2 3 4; do
  nice -n 10 timeout 3000 /home/user/Audios/.venv_bpy/bin/python criatura_3d_cola.py producir --desde 0 --hasta 30 --adelante 500 >> "$LOG" 2>&1
  grep -q "PRODUCCION: COMPLETA" "$LOG" && break
  sleep 2
done
