#!/usr/bin/env python3
"""Prepara una copia de trabajo de Seed-VC para correr en CPU, con los dos ajustes que hacen falta.

1. inference.py fuerza float16 en Whisper; en CPU eso es lento o falla. Se usa float32.
2. Seed-VC importa `dac.nn.quantize.VectorQuantize` de descript-audio-codec, pero ese paquete
   arrastra audiotools y un protobuf viejo que chocan con las versiones fijas de Seed-VC.
   Se copian solo los dos archivos que se usan (licencia MIT, se incluye su LICENSE).

Requiere: git clone --depth 1 https://github.com/Plachtaa/seed-vc <origen>
          pip download descript-audio-codec==1.0.0 --no-deps -d <carpeta_con_el_wheel>
Uso: python3 preparar_seedvc.py <origen> <destino> <carpeta_con_el_wheel>
"""
import glob
import shutil
import sys
import zipfile
from pathlib import Path

PARCHE_ANTES = "        whisper_model = WhisperModel.from_pretrained(whisper_name, torch_dtype=torch.float16).to(device)"
PARCHE_DESPUES = (
    "        whisper_model = WhisperModel.from_pretrained(\n"
    "            whisper_name, torch_dtype=torch.float16 if device.type != \"cpu\" else torch.float32).to(device)"
)


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    origen, destino, ruedas = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    if destino.exists():
        sys.exit(f"{destino} ya existe; borralo o elegí otro destino")
    shutil.copytree(origen, destino, ignore=shutil.ignore_patterns(".git"))

    inf = destino / "inference.py"
    texto = inf.read_text(encoding="utf-8")
    if PARCHE_ANTES not in texto:
        sys.exit("No encuentro la línea de Whisper en float16; ¿cambió la versión de Seed-VC?")
    inf.write_text(texto.replace(PARCHE_ANTES, PARCHE_DESPUES), encoding="utf-8")

    rueda = zipfile.ZipFile(glob.glob(str(ruedas / "descript_audio_codec-1.0.0-*.whl"))[0])
    (destino / "dac" / "nn").mkdir(parents=True)
    for n in ("dac/nn/layers.py", "dac/nn/quantize.py"):
        (destino / n).write_bytes(rueda.read(n))
    (destino / "dac" / "__init__.py").write_text(
        "# copia mínima: solo dac.nn.quantize y dac.nn.layers (MIT, descript-audio-codec 1.0.0)\n")
    (destino / "dac" / "nn" / "__init__.py").write_text("")
    (destino / "dac" / "LICENSE").write_bytes(rueda.read("descript_audio_codec-1.0.0.dist-info/LICENSE"))
    print(f"Seed-VC listo en {destino}")


if __name__ == "__main__":
    main()
