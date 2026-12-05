#!/bin/bash
# Cola de trabajos pesados: espera a que termine la conversión de voz (no correr nada pesado en paralelo con ella) y sigue en orden.
# Reanudable (cada trabajo salta lo ya hecho). Registro: /tmp/cola_trabajos.log
#   nohup episodio-005-vetusodon/render/cola_trabajos.sh > /tmp/cola_trabajos.log 2>&1 &
RAIZ="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$RAIZ" || exit 1
while [ "$(ls voice_ai/narracion_v5/linea/*.wav 2>/dev/null | wc -l)" -lt 176 ] || pgrep -f generar_narracion_v5 >/dev/null; do sleep 60; done
echo "== voz lista $(date +%H:%M)"
R=episodio-005-vetusodon/render
echo "== mascota 3D: gag + cameos $(date +%H:%M)"
.venv_render/bin/python $R/personajes/mascota_secuencias.py
.venv_bpy/bin/python $R/personajes/mascota_render_seq.py --px 640 --muestras 16 2>&1 | grep -E "^(gag|cameo)|hecho|Error|Traceback"
echo "== mascota lista $(date +%H:%M)"
