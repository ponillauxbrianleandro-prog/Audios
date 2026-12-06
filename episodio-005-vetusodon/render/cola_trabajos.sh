#!/bin/bash
# Cola de trabajos pesados: espera a que termine la conversión de voz (no correr nada pesado en paralelo con ella) y sigue en orden.
# Reanudable (cada trabajo salta lo ya hecho). Registro: /tmp/cola_trabajos.log
#   nohup episodio-005-vetusodon/render/cola_trabajos.sh > /tmp/cola_trabajos.log 2>&1 &
RAIZ="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$RAIZ" || exit 1
# La voz (Seed-VC) corre en los núcleos 0-2 y se frena ~6× si algo más pesado le compite: esta cola va en el núcleo 3, detrás del atlas de científicos.
while pgrep -f "cientificos_3d.py atlas" >/dev/null; do sleep 30; done
echo "== atlas de científicos listo $(date +%H:%M)"
R=episodio-005-vetusodon/render
echo "== mascota 3D: gag + cameos $(date +%H:%M)"
taskset -c 3 nice -n 19 .venv_render/bin/python $R/personajes/mascota_secuencias.py
taskset -c 3 nice -n 19 .venv_bpy/bin/python $R/personajes/mascota_render_seq.py --px 640 --muestras 16 2>&1 | grep -E "^(gag|cameo)|hecho|Error|Traceback"
echo "== mascota lista $(date +%H:%M)"
