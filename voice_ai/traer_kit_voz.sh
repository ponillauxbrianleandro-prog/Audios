#!/bin/bash
# Trae el kit de la voz V2-Y (scripts de medición/conversión + referencias + metas) desde la rama del otro chat, sin mezclar historias.
# Queda en voice_ai/kit_voz_v2y/ (no se versiona aquí). Licencias: ver voice_ai/kit_voz_v2y/voz-narrador-rioplatense/voz-final/referencias/ATRIBUCION.md
set -e
cd "$(dirname "$0")/.."
git fetch origin claude/voz-narradora-rioplatense-0c24k8
mkdir -p voice_ai/kit_voz_v2y
git archive FETCH_HEAD voz-narrador-rioplatense | tar -x -C voice_ai/kit_voz_v2y
