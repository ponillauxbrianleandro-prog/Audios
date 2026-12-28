"""Los «ojos» de Kernel: modelos de visión (ONNX) que miran, miden y reconocen. Ninguno genera imágenes.

Cada archivo está fijado a una revisión y se verifica con su huella SHA-256 antes de usarse. Se descargan a ``~/.kernel/models/ojos``
(o ``$KERNEL_OJOS_DIR``) solo si la persona lo pide: ``kernel ojos descargar``. No van dentro de la aplicación ni del APK."""
from __future__ import annotations

import hashlib
import os
import time
import urllib.request
from pathlib import Path

from ..core import paths

HF = "https://huggingface.co/{repo}/resolve/{rev}/{path}"

_DW = ("yzd-v/DWPose", "1a7144101628d69ee7a3768d1ee3a094070dc388")
_SAM = ("onnx-community/sam2.1-hiera-tiny-ONNX", "b9034919d2d898944252ac8984061e0efa48ed21")
_DEPTH = ("onnx-community/depth-anything-v2-small", "4472b7362082ad9968fee890ca0f1e5aca36b93d")
_GDINO = ("onnx-community/grounding-dino-tiny-ONNX", "ff690b0a8050566c290287545bd059350f3e9096")
_BIREF = ("onnx-community/BiRefNet_lite-ONNX", "de15b22ba131738a16dff04aab8bdf8dc32e3ac1")
_ANIME = ("skytnt/anime-seg", "493cb60893f47441b26ec4fb9a306bce9e342982")
_DINO = ("onnx-community/dinov2-small", "8b1f705a3a7f6f062f6bdd21986c1583d3ef105d")
_OCR = ("SWHL/RapidOCR", "1cfba2e90fc938db55889873735088de210cc173")
_SQZ = ("onnxmodelzoo/squeezenet1_1_Opset17", "72660dfcd5bf0c29b5229d46ed93d92b9f01da24")


def _hf(repo_rev, path, sha, size, as_name=None):
    repo, rev = repo_rev
    return {"name": as_name or path.split("/")[-1], "url": HF.format(repo=repo, rev=rev, path=path), "sha256": sha, "size": size}


CATALOGO = {
    "persona": {
        "ram_mb": 900,                       # pico medido en CPU (Linux x86_64, 4 núcleos)
        "files": [_hf(_DW, "yolox_l.onnx", "7860ae79de6c89a3c1eb72ae9a2756c0ccfbe04b7791bb5880afabd97855a411", 216746733)],
        "code_license": "Apache-2.0 (YOLOX)", "weights_license": "Apache-2.0", "project": "https://github.com/Megvii-BaseDetection/YOLOX",
        "use": "encuentra al personaje antes de medirle los puntos"},
    "pose": {
        "ram_mb": 800,                       # pico medido en CPU (Linux x86_64, 4 núcleos)
        "files": [_hf(_DW, "dw-ll_ucoco_384.onnx", "724f4ff2439ed61afb86fb8a1951ec39c6220682803b4a8bd4f598cd913b1843", 134399116)],
        "code_license": "Apache-2.0 (DWPose)", "weights_license": "Apache-2.0", "project": "https://github.com/IDEA-Research/DWPose",
        "use": "133 puntos: cuerpo, cara, manos y pies"},
    "recorte": {
        "ram_mb": 1000,                       # pico medido en CPU (Linux x86_64, 4 núcleos)
        "files": [_hf(_SAM, "onnx/vision_encoder.onnx", "4f30aacd3aaefbca81a0b7fe4c1fc96345570ea0a6f80ced599493d1b3be2e8c", 354238),
                  _hf(_SAM, "onnx/vision_encoder.onnx_data", "e83df9866a5afe68ea7f0f721f18f65137fc3acbf0da1c74e946d363e09c69cc", 134084864),
                  _hf(_SAM, "onnx/prompt_encoder_mask_decoder.onnx", "874414704c5d686db7d206a35f6e15d26563d50c8c4468fccc6739bd7e491dcf", 213114),
                  _hf(_SAM, "onnx/prompt_encoder_mask_decoder.onnx_data", "e9874d900dd4134ed60eab1e97910327c2419e0b2954485d8fd6e7f1a1470f47", 20958208)],
        "code_license": "Apache-2.0 (SAM 2)", "weights_license": "Apache-2.0", "project": "https://github.com/facebookresearch/sam2",
        "use": "recorta cada parte (sombrero, cinturón, bota…) a partir de un punto o una caja"},
    "nombrar": {
        "ram_mb": 1800,                       # pico medido en CPU (Linux x86_64, 4 núcleos)
        "files": [_hf(_GDINO, "onnx/model_quantized.onnx", "70bf2d3310d1ae73769c96a71e00cbf2861eb33a1f4d97d84a108a7bf02c03c9", 203824675),
                  _hf(_GDINO, "tokenizer.json", "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66", 711396)],
        "code_license": "Apache-2.0 (Grounding DINO)", "weights_license": "Apache-2.0", "project": "https://github.com/IDEA-Research/GroundingDINO",
        "use": "encuentra objetos por su nombre (boina, revólver, cinturón, botas)"},
    "profundidad": {
        "ram_mb": 300,                       # pico medido en CPU (Linux x86_64, 4 núcleos)
        "files": [_hf(_DEPTH, "onnx/model.onnx", "afb6a5c28f3b6bf1618c6e43f02073ef9dfdc70e937502d51603e57b0a1df10c", 99060839, "depth_anything_v2_small.onnx")],
        "code_license": "Apache-2.0", "weights_license": "Apache-2.0 (solo el modelo Small)", "project": "https://github.com/DepthAnything/Depth-Anything-V2",
        "use": "qué está adelante y qué atrás"},
    "silueta_dibujo": {
        "ram_mb": 1100,                       # pico medido en CPU (Linux x86_64, 4 núcleos)
        "files": [_hf(_ANIME, "isnetis.onnx", "f15622d853e8260172812b657053460e20806f04b9e05147d49af7bed31a6e99", 176069933)],
        "code_license": "Apache-2.0", "weights_license": "Apache-2.0", "project": "https://github.com/SkyTNT/anime-segmentation",
        "use": "silueta fina de personajes dibujados"},
    "silueta_foto": {
        "ram_mb": 8500,                       # pico medido en CPU (Linux x86_64, 4 núcleos)
        "files": [_hf(_BIREF, "onnx/model_fp16.onnx", "d39b897ceb16ae654c1731f3dba0cf9b368d9cae74b5a57459b455cc8bfec402", 114538221, "birefnet_lite_fp16.onnx")],
        "code_license": "MIT", "weights_license": "MIT", "project": "https://github.com/ZhengPeng7/BiRefNet",
        "use": "silueta fina de fotos y renders"},
    "parecido": {
        "ram_mb": 300,                       # pico medido en CPU (Linux x86_64, 4 núcleos)
        "files": [_hf(_DINO, "onnx/model_quantized.onnx", "c179f8f7f592449c4c1bca4cd124a7538021428c5ffb89afde9503935b197efb", 24446700, "dinov2_small_q.onnx")],
        "code_license": "Apache-2.0", "weights_license": "Apache-2.0", "project": "https://github.com/facebookresearch/dinov2",
        "use": "parecido visual entre imágenes y entre partes"},
    "texto": {
        "ram_mb": 300,                       # pico medido en CPU (Linux x86_64, 4 núcleos)
        "files": [_hf(_OCR, "PP-OCRv4/ch_PP-OCRv4_det_infer.onnx", "d2a7720d45a54257208b1e13e36a8479894cb74155a5efe29462512d42f49da9", 4745517),
                  _hf(_OCR, "PP-OCRv3/en_PP-OCRv3_rec_infer.onnx", "ef7abd8bd3629ae57ea2c28b425c1bd258a871b93fd2fe7c433946ade9b5d9ea", 8967018)],
        "code_license": "Apache-2.0 (PaddleOCR/RapidOCR)", "weights_license": "Apache-2.0", "project": "https://github.com/RapidAI/RapidOCR",
        "use": "lee números, letras e interfaz dentro de la imagen"},
    "percepcion": {
        "ram_mb": 300,                       # pico medido en CPU (Linux x86_64, 4 núcleos)
        "files": [_hf(_SQZ, "squeezenet1_1_Opset17.onnx", "fbb553444cab298bcac72cf623694e277dfe11d78662108f91ff46b6acb2cc5f", 4958202, "squeezenet1_1.onnx"),
                  {"name": "lpips_squeeze.pth", "url": "https://raw.githubusercontent.com/richzhang/PerceptualSimilarity/3767a70e437c4020decf5888a83f438d2726a10f/lpips/weights/v0.1/squeeze.pth",
                   "sha256": "4a5350f23600cb79923ce65bb07cbf57dca461329894153e05a1346bd531cf76", "size": 10811}],
        "code_license": "BSD-2-Clause (LPIPS)", "weights_license": "BSD-2-Clause (LPIPS); base SqueezeNet de torchvision (BSD-3, entrenada con ImageNet)",
        "project": "https://github.com/richzhang/PerceptualSimilarity", "use": "diferencia perceptual del juez (LPIPS)"},
}


def carpeta() -> Path:
    """Dónde viven los modelos: ``$KERNEL_OJOS_DIR``, la del motor si existe, o la de datos de Kernel."""
    env = os.environ.get("KERNEL_OJOS_DIR", "").strip()
    if env:
        return Path(env)
    motor = Path(os.environ.get("ENGINE_HOME", "/opt/kernel-engine")) / "models" / "ojos"
    if motor.is_dir():
        return motor
    return paths.sub("models") / "ojos"


def ruta(herramienta: str, nombre: str | None = None) -> Path:
    f = CATALOGO[herramienta]["files"]
    return carpeta() / herramienta / (nombre or f[0]["name"])


def presente(herramienta: str) -> bool:
    return all(ruta(herramienta, f["name"]).is_file() for f in CATALOGO[herramienta]["files"])


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def verificar(herramienta: str) -> dict:
    """{archivo: 'ok' | 'falta' | 'huella distinta'} (los que no traen huella en el catálogo se informan como 'sin huella')."""
    out = {}
    for f in CATALOGO[herramienta]["files"]:
        p = ruta(herramienta, f["name"])
        if not p.is_file():
            out[f["name"]] = "falta"
        elif not f["sha256"]:
            out[f["name"]] = "sin huella" if p.stat().st_size == f["size"] else "tamaño distinto"
        else:
            out[f["name"]] = "ok" if _sha(p) == f["sha256"] else "huella distinta"
    return out


def _bajar(url: str, destino: Path, sha: str, size: int, intentos: int = 4, aviso=None) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_name(destino.name + ".parcial")
    ultimo = None
    for i in range(intentos):
        try:
            h = hashlib.sha256()
            n = 0
            req = urllib.request.Request(url, headers={"User-Agent": "kernel-ojos"})
            with urllib.request.urlopen(req, timeout=120) as r, open(parcial, "wb") as f:
                while True:
                    blk = r.read(1 << 20)
                    if not blk:
                        break
                    h.update(blk)
                    f.write(blk)
                    n += len(blk)
                    if aviso:
                        aviso(n, size)
            if n != size:
                raise OSError(f"llegaron {n} bytes de {size}")
            if sha and h.hexdigest() != sha:
                parcial.unlink(missing_ok=True)
                raise ValueError(f"huella distinta para {url}: no se usa")
            os.replace(parcial, destino)
            return
        except OSError as e:
            ultimo = e
            time.sleep(min(30, 2 ** (i + 1)))
    parcial.unlink(missing_ok=True)
    raise OSError(f"no pude bajar {url}: {ultimo}")


def descargar(herramientas=None, *, aviso=None) -> dict:
    """Trae lo que falte (o esté dañado) de las herramientas pedidas (todas por defecto)."""
    out = {}
    for h in herramientas or list(CATALOGO):
        for f in CATALOGO[h]["files"]:
            p = ruta(h, f["name"])
            if p.is_file() and (p.stat().st_size == f["size"]) and (not f["sha256"] or _sha(p) == f["sha256"]):
                continue
            _bajar(f["url"], p, f["sha256"], f["size"], aviso=(lambda n, t, q=f["name"]: aviso(h, q, n, t)) if aviso else None)
        out[h] = verificar(h)
    return out


def total_bytes(herramientas=None) -> int:
    return sum(f["size"] for h in (herramientas or CATALOGO) for f in CATALOGO[h]["files"])


def manifiesto() -> list:
    """Entradas TOOL_MANIFEST de los ojos (licencia de código y de pesos por separado)."""
    out = []
    for h, e in CATALOGO.items():
        out.append({"name": h, "url": e["project"], "version": e["files"][0]["url"].split("/resolve/")[-1].split("/")[0][:12] if "/resolve/" in e["files"][0]["url"] else "v0.1.4",
                    "code_license": e["code_license"], "weights_license": e["weights_license"], "purpose": e["use"],
                    "bytes": sum(f["size"] for f in e["files"]), "files": [f["name"] for f in e["files"]],
                    "install_status": "instalado" if presente(h) else "no instalado", "formats": "ONNX (onnxruntime, CPU)"})
    return out
