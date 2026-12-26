#!/usr/bin/env python3
"""Trae las dos redes de visión que usa Kernel, verifica sus huellas y las convierte al formato de `kernel_ai/nn/onnxlite.py`.

    python tools/fetch_models.py           (pide `pip install onnx numpy`; las redes quedan en kernel_ai/models/)

No se guardan en el repositorio: el empaquetado (CI) las trae con este script. Sin ellas Kernel funciona igual, con métodos más simples."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "kernel_ai" / "models"
SPECS = {
    "u2netp": {
        "url": "https://huggingface.co/BritishWerewolf/U-2-Netp/resolve/7112208dbac3a3642496c8d54e2f0f9bb3dc1dc8/onnx/model.onnx",
        "sha256": "309c8469258dda742793dce0ebea8e6dd393174f89934733ecc8b14c76f4ddd8",
        "license": "Apache-2.0", "project": "U-2-Net (Qin et al.), https://github.com/xuebinqin/U-2-Net",
        "use": "separa al protagonista del fondo"},
    "movenet_lightning": {
        "url": "https://huggingface.co/Xenova/movenet-singlepose-lightning/resolve/ed0f314bb7356fd1dbf1e4f52c2d40791bf6534f/onnx/model.onnx",
        "sha256": "1ad4f8d6c2f776a9967db3993c9ca740bc350104f9d37c151dc183fc29a464ad",
        "license": "Apache-2.0", "project": "MoveNet (Google), https://www.tensorflow.org/hub/tutorials/movenet",
        "use": "ayuda a ubicar ojos, codos y muñecas"},
}


def download(url: str, sha: str, dst: Path, tries: int = 4) -> None:
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "kernel-build"})
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read(64 * 1024 * 1024)
            got = hashlib.sha256(data).hexdigest()
            if got != sha:
                raise SystemExit(f"huella distinta para {url}: {got} (esperaba {sha}); no se usa")
            dst.write_bytes(data)
            return
        except OSError as e:                                 # red: se reintenta con espera creciente
            last = e
            time.sleep(2 ** (i + 1))
    raise SystemExit(f"no pude bajar {url}: {last}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="solo verificar que las redes ya están")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)
    manifest = {}
    missing = [n for n in SPECS if not (MODELS / f"{n}.npz").is_file()]
    if args.check:
        print("faltan: " + ", ".join(missing) if missing else "las redes están")
        return 1 if missing else 0
    from convert_onnx import convert

    MODELS.mkdir(parents=True, exist_ok=True)
    for name, spec in SPECS.items():
        out = MODELS / f"{name}.npz"
        if args.force or not out.is_file():
            with tempfile.TemporaryDirectory() as tmp:
                src = Path(tmp) / f"{name}.onnx"
                download(spec["url"], spec["sha256"], src)
                convert(src, out, spec["url"], spec["license"])
        manifest[name] = {k: spec[k] for k in ("url", "sha256", "license", "project", "use")}
    (MODELS / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    # la licencia Apache-2.0 pide que viaje junto con lo que se redistribuye: queda al lado de las redes y entra en todos los paquetes
    notice = "Redes de visión de terceros que usa Kernel (no generan imágenes), convertidas a otro formato sin cambiar sus pesos:\n" + "".join(
        f"- {name}: {m['project']} ({m['use']}), {m['license']}\n  origen: {m['url']}\n" for name, m in manifest.items())
    (MODELS / "LICENSES.txt").write_text(notice + "\n" + (Path(__file__).parent / "licenses" / "Apache-2.0.txt").read_text(encoding="utf-8"), encoding="utf-8")
    print(f"redes listas en {MODELS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
