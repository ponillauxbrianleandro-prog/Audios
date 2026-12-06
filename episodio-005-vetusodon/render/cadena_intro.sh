#!/bin/bash
# Espera a los productores del opening, rellena huecos y renderiza los planos 0-30 con la criatura 3D y la paleta nueva del libro.
cd "$(dirname "$0")"
while pgrep -f producir_intro.sh >/dev/null; do sleep 20; done
echo "productores del opening terminados $(date +%H:%M)"
nice -n 10 timeout 3000 /home/user/Audios/.venv_bpy/bin/python criatura_3d_cola.py producir --desde 0 --hasta 30 --adelante 500 >> /tmp/producir_intro_relleno.log 2>&1
n=$(ls ../assets/criatura3d/spr/00[0-2][0-9].ok ../assets/criatura3d/spr/0030.ok 2>/dev/null | wc -l)
echo "planos del opening con sprites: $n  $(date +%H:%M)"
CRIATURA3D=1 nice -n 10 /home/user/Audios/.venv_render/bin/python render_planos.py --workers 4 --nice 10 --solo 0-30 > /tmp/render_intro.log 2>&1
tail -3 /tmp/render_intro.log
echo "RENDER DEL OPENING TERMINADO $(date +%H:%M)"
