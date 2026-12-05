#!/bin/bash
# Prueba rápida de una configuración de voz sobre los primeros 11,05 s del original (≈ 3,5 min en CPU de 4 núcleos).
# Así se compararon las variantes antes de gastar ~24 min en el render completo.
#
# uso: probar_fragmento.sh <nombre> <referencia.wav> <semitonos> <gamma> [pasos=25] [cfg=0.7]
# requiere: VOZ_TRABAJO (con fuente/original.wav y fuente/original.palabras.json), VOZ_SEEDVC, VOZ_MODELO_WHISPER
# salida:   $VOZ_TRABAJO/prueba/<nombre>/frase.wav y $VOZ_TRABAJO/prueba/eval_<nombre>.json (ver con resumen_candidatos.py)
set -e
n=$1; ref=$2; st=$3; gm=$4; pasos=${5:-25}; cfg=${6:-0.7}
R="$(cd "$(dirname "$0")" && pwd)"; T=${VOZ_TRABAJO:?definí VOZ_TRABAJO}
D=$T/prueba; mkdir -p $D/entrada
if [ ! -f $D/entrada/frase.wav ]; then   # se arma una sola vez: los primeros 11,05 s del original y su texto
  ffmpeg -v error -y -t 11.05 -i $T/fuente/original.wav $D/entrada/frase.wav
  cp $D/entrada/frase.wav $D/original.wav
  python3 - "$T/fuente/original.palabras.json" "$D/texto.txt" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
w = [p["palabra"].strip() for s in d["segmentos"] for p in s["palabras"] if p["fin"] <= 11.05]
open(sys.argv[2], "w", encoding="utf-8").write(" ".join(w))
PY
fi
echo "=== $n (ref $ref, semitonos $st, gamma $gm, pasos $pasos, cfg $cfg) $(date +%T)"
python $R/convertir.py --f0 --ref "$ref" --entrada $D/entrada --salida $D/$n --pasos $pasos --cfg $cfg \
   --semitonos $st --gamma $gm 2>&1 | grep -E "referencia|frase|Error|Traceback"
python -I $R/evaluar.py $D/$n/frase.wav --texto-ref $D/texto.txt --original $D/original.wav --ref "$ref" \
   --json $D/eval_$n.json > /dev/null 2>&1 && echo "evaluado $n (python $R/resumen_candidatos.py '$D/eval_*.json')"
