#!/bin/bash
# Lanza la narración completa en tandas hasta que quede COMPLETA (reanudable; si el contenedor se reinicia, volver a ejecutar).
# Uso: nohup voice_ai/correr_narracion_v5.sh > /tmp/narracion_v5.log 2>&1 &
cd "$(dirname "$0")" || exit 1
while true; do
  .venv_vc/bin/python generar_narracion_v5.py --pasos 16 --ref mezcla2 --tanda 100 2>&1 | grep -v -i "warn\|weight_norm\|loaded"
  if ls narracion_v5/linea/*.wav 2>/dev/null | wc -l | grep -q "^176$"; then echo "== TODO LISTO"; break; fi
done
