#!/bin/bash
# Comprobaciones locales que conviene hacer ANTES de empujar, EN SERIE (nunca en paralelo: correr la interfaz y el Python 3.10 a la vez reinició el contenedor).
# Uso:  SP=/carpeta/de/trabajo nohup setsid bash traspaso/herramientas/correr_locales.sh >/dev/null 2>&1 &     (sigue aunque se corte la conexión; mirar $SP/loc_*.log)
#   SP        carpeta de trabajo con espacio (el scratchpad de la sesión). Obligatoria.
#   VENV310   Python 3.10 con las versiones del APK (por defecto $SP/venv-apk; receta en traspaso/PROCEDIMIENTOS.md §4). Si no existe, se saltea ese paso y se dice.
# Deja: $SP/loc_smoke310.log + loc_smoke310_codigo.txt, $SP/loc_ui.log + loc_ui_codigo.txt (0 = bien), $SP/loc_inicio.txt / loc_fin.txt y capturas en $SP/ui_shots3/.
SP=${SP:?definí SP con la carpeta de trabajo}
VENV310=${VENV310:-$SP/venv-apk}
PYMOTOR=/opt/kernel-engine/venv/bin/python
cd "$(git rev-parse --show-toplevel)/kernel" || exit 9
rm -f "$SP"/loc_*_codigo.txt "$SP"/loc_*_fin.txt; rm -rf "$SP/ui_shots3"; mkdir -p "$SP/ui_shots3"
date -u +%H:%M:%S > "$SP/loc_inicio.txt"
# 1) el paso de réplica del humo con Python 3.10 / NumPy 1.23 (lo que lleva el APK)
if [ -x "$VENV310/bin/python" ]; then
  "$VENV310/bin/python" -m pytest -q -p no:cacheprovider -o addopts="" --durations=3 tests/test_smoke_api.py -k paso_de_replica > "$SP/loc_smoke310.log" 2>&1
  echo $? > "$SP/loc_smoke310_codigo.txt"
else
  echo "sin $VENV310: se saltea el humo con Python 3.10" | tee "$SP/loc_smoke310.log"; echo "saltado" > "$SP/loc_smoke310_codigo.txt"
fi
date -u +%H:%M:%S > "$SP/loc_smoke310_fin.txt"
# 2) interfaz completa en Chromium con capturas
KERNEL_UI_SHOTS="$SP/ui_shots3" $PYMOTOR -m pytest -q -p no:cacheprovider -o addopts="" tests/test_ui.py -k completa_en_navegador > "$SP/loc_ui.log" 2>&1
echo $? > "$SP/loc_ui_codigo.txt"; date -u +%H:%M:%S > "$SP/loc_ui_fin.txt"
date -u +%H:%M:%S > "$SP/loc_fin.txt"
