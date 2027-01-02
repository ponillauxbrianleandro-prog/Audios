#!/usr/bin/env bash
# Trae las redes de visión (con su huella verificada) a kernel_ai/models/ y arma el diccionario en kernel_ai/data/, antes de armar un paquete: ejecutable, rueda o APK. Usa un entorno aparte para que
# `onnx` no cambie las versiones que se están probando ni empaquetando.   packaging/fetch_models.sh [PYTHON]
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${1:-python3}"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
"$PY" -m venv "$TMP/v"
V="$TMP/v/bin/python"
[ -x "$V" ] || V="$TMP/v/Scripts/python.exe"      # Windows
"$V" -m pip install --quiet onnx numpy zstandard tflite flatbuffers
"$V" tools/fetch_models.py
"$V" tools/fetch_models.py --check
"$V" tools/fetch_dict.py          # el diccionario de fábrica (es/en), también fuera de git
