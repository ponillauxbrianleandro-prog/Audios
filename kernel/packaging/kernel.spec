# -*- mode: python ; coding: utf-8 -*-
# Receta de PyInstaller para Kernel (carpeta con el ejecutable `kernel`). Se arma con `packaging/build.sh` (Linux/macOS) o `packaging/build.ps1` (Windows).
# Qué lleva: Python, NumPy, SciPy, Pillow, Starlette+Uvicorn, la interfaz web, las plantillas de juegos (Roblox y Godot), los modelos chicos y los datos.
# Qué NO lleva (a propósito): PyTorch (cientos de MB; solo hace falta para ENTRENAR StyleNet: pintar e inferir anda sin él con pesos .npz), OpenCV, scikit-image, trimesh.
import sys

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

HERE = SPECPATH                                                      # carpeta kernel/packaging
datas = collect_data_files("kernel_ai", excludes=["**/__pycache__/**", "bin/**"])
# llama-server (packaging/build_llama.sh) entra como programa, para que conserve el permiso de ejecución
import glob

binaries = [(f, "kernel_ai/bin") for f in glob.glob(f"{HERE}/../kernel_ai/bin/llama-server*")]
hidden = collect_submodules("kernel_ai") + collect_submodules("uvicorn") + collect_submodules("starlette") + collect_submodules("anyio")
excludes = ["torch", "torchvision", "torchaudio", "cv2", "skimage", "trimesh", "matplotlib", "IPython", "tkinter", "pytest", "setuptools", "pip"]

a = Analysis([f"{HERE}/kernel_launcher.py"], pathex=[f"{HERE}/.."], binaries=binaries, datas=datas, hiddenimports=hidden, hookspath=[], runtime_hooks=[], excludes=excludes, noarchive=False)
pyz = PYZ(a.pure)
icono = f"{HERE}/kernel.ico" if sys.platform == "win32" else None              # el ícono del .exe (Linux y macOS no lo usan en un ejecutable suelto)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="kernel", debug=False, strip=False, upx=False, console=True, icon=icono)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="kernel")
