"""Calibración de las métricas del hijo: ¿qué puntaje sacan copias «casi iguales» pero NO idénticas del original? (si un JPEG recomprimido ya da 0,98, el 0,98 no prueba nada)"""
import io, sys, json
import numpy as np
from scipy import ndimage as ndi
from PIL import Image
sys.path.insert(0, "/home/user/Audios/kernel")
from kernel_ai.character.replica import pintado, seer
REPO = "/home/user/Audios"; SP = "/tmp/claude-0/s/066029360061/scratchpad/audit"
ref = np.asarray(Image.open(f"{REPO}/kernel/tests/fixtures/refs_usuario/img2_realista_revolver.jpg").convert("RGB"))
mask = np.load(f"{SP}/mask_g3.npy"); rep = np.load(f"{SP}/img_g3.npy")
H, W = mask.shape
inner = ndi.binary_erosion(mask, iterations=3)
ga0 = pintado._gray(ref)
def row(name, img):
    ga = pintado._gray(img)
    de = np.linalg.norm(seer.to_lab100(img) - seer.to_lab100(ref), axis=2)
    mse = ((img.astype(float) - ref) ** 2).mean()
    tex = pintado._texture(ga, inner) / pintado._texture(ga0, inner)
    print(f"{name:38s} SSIM pers.(erosión 3) {pintado._ssim(ga, ga0, inner):.4f} | entero {pintado._ssim(ga, ga0, mask):.4f} | toda {pintado._ssim(ga, ga0, np.ones_like(mask)):.4f} | ΔE pers. {de[inner].mean():.3f} | PSNR {10*np.log10(255**2/max(mse,1e-9)):5.1f} dB | textura {tex:.3f}")
row("RÉPLICA de Kernel (199 mil pinceladas)", rep)
def jpeg(q):
    b = io.BytesIO(); Image.fromarray(ref).save(b, "JPEG", quality=q); return np.asarray(Image.open(io.BytesIO(b.getvalue())).convert("RGB")), len(b.getvalue())
for q in (95, 85, 75, 60, 40):
    im, n = jpeg(q); row(f"JPEG re-guardado calidad {q} ({n/1024:.0f} KB)", im)
for s in (0.4, 0.6, 0.8, 1.0, 1.5):
    im = np.stack([ndi.gaussian_filter(ref[..., c].astype(float), s) for c in range(3)], -1); row(f"desenfoque gaussiano σ={s}", np.clip(np.rint(im), 0, 255).astype(np.uint8))
for f in (0.75, 0.5):
    small = Image.fromarray(ref).resize((int(W * f), int(H * f)), Image.LANCZOS).resize((W, H), Image.LANCZOS); row(f"achicar a {int(f*100)} % y volver a agrandar", np.asarray(small))
# la misma réplica pero con un corrimiento de 1 px (¿distingue la métrica un desalineo mínimo?)
row("réplica corrida 1 px a la derecha", np.roll(rep, 1, axis=1))
# réplica a la que le falta TODO el detalle fino (solo partes+volumen)
