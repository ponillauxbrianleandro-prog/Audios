"""StyleNet: red convolucional chica (CPU) que estima, a partir de un recorte pintado, el ADN de pincelada que lo produjo
(radio máx./mín., largo, curvatura, jitter, alfa, umbral) + el pincel + el modo de pintura, y entrega un vector de estilo de 128 dim.
Entrenamiento con PyTorch (opcional: extra [ml]); INFERENCIA en NumPy puro desde un .npz (corre en PC y Android/Termux sin torch).

No es un modelo generativo: no produce imágenes, solo números que describen cómo se pintó."""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np

from ..vision.imageio import fit_side
from . import synth, tracker

CROP = 96
SIDE = 128
FEAT = 128
N_REG, N_BRUSH, N_MODE = len(synth.TARGETS), len(synth.BRUSHES), len(synth.MODES)


# ------------------------------------------------------------------------------------------ datos
def load_shards(paths_):
    imgs, labs = [], []
    for p in paths_:
        z = np.load(p, allow_pickle=False)
        imgs.append(z["imgs"])
        labs += [json.loads(s) for s in z["labels"]]
    return np.concatenate(imgs), labs


def targets_from_labels(labs):
    """-> reg (N,7) en [0,1], brush (N,) índice o -1, mode (N,)"""
    reg = np.array([[synth.norm_target(n, l["dna"][n]) for n, *_ in synth.TARGETS] for l in labs], np.float32)
    return reg, np.array([l["brush"] for l in labs], np.int64), np.array([l["mode"] for l in labs], np.int64)


# ------------------------------------------------------------------------------------------ modelo (torch)
def build_torch():
    import torch.nn as nn

    class Net(nn.Module):
        def __init__(self):
            super().__init__()
            self.c1, self.c2 = nn.Conv2d(3, 32, 3, 2, 1), nn.Conv2d(32, 64, 3, 2, 1)
            self.c3, self.c4 = nn.Conv2d(64, 128, 3, 2, 1), nn.Conv2d(128, FEAT, 3, 2, 1)
            self.reg, self.brush, self.mode = nn.Linear(FEAT, N_REG), nn.Linear(FEAT, N_BRUSH), nn.Linear(FEAT, N_MODE)
            self.act = nn.ReLU()

        def features(self, x):
            x = (x - 0.5) / 0.25
            for c in (self.c1, self.c2, self.c3, self.c4):
                x = self.act(c(x))
            return x.mean((2, 3))

        def forward(self, x):
            f = self.features(x)
            return self.reg(f), self.brush(f), self.mode(f), f
    return Net()


def to_npz_arrays(net) -> dict:
    sd = {k: v.detach().cpu().numpy().astype(np.float32) for k, v in net.state_dict().items()}
    return sd


def save_model(path, arrays: dict, meta: dict):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, meta=np.array(json.dumps(meta)), **arrays)
    return path


def train(train_paths, *, out_dir=None, steps=1500, batch=128, lr=2e-3, seed=0, val_frac=0.1, run_name="stylenet", log_every=50, ckpt_every=250,
          resume: tracker.Run | None = None, progress=None):
    """Entrena StyleNet con fragmentos sintéticos. Reanuda desde el último punto de control si se pasa `resume`. -> (arrays, meta, run)"""
    import torch
    import torch.nn.functional as F
    torch.manual_seed(seed)
    rs = np.random.default_rng(seed)
    imgs, labs = load_shards(train_paths)
    reg, brush, mode = targets_from_labels(labs)
    n = len(imgs)
    perm = rs.permutation(n)
    nv = max(1, int(n * val_frac))
    vi, ti = perm[:nv], perm[nv:]
    net = build_torch()
    opt = torch.optim.Adam(net.parameters(), lr=lr)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=lr, total_steps=steps, pct_start=0.15)
    cfg = {"steps": steps, "batch": batch, "lr": lr, "seed": seed, "n_train": int(len(ti)), "n_val": int(nv), "crop": CROP, "side": SIDE, "feat": FEAT}
    step0 = 0
    if resume is not None:
        run = resume
        ck = run.latest_checkpoint()
        if ck:
            step0, arrs, extra = ck
            net.load_state_dict({k[4:]: torch.from_numpy(v) for k, v in arrs.items() if k.startswith("net.")})
            opt.load_state_dict(torch.load(run.dir / "checkpoints" / "opt.pt", weights_only=True)) if (run.dir / "checkpoints" / "opt.pt").exists() else None
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")                 # avanzar el planificador sin pasos del optimizador es intencional al reanudar
                for _ in range(step0):
                    sched.step()
    else:
        run = tracker.Run.start(run_name, cfg, seed=seed)
    rs = np.random.default_rng([seed, step0])                    # tras reanudar no se repite el mismo orden de lotes (el corte train/val ya quedó fijo arriba)
    wts = torch.tensor([1.0] * N_REG)
    X = torch.from_numpy(imgs).permute(0, 3, 1, 2)                           # uint8 NCHW

    def batch_of(idx, train_mode):
        x = X[idx].float() / 255.0
        if train_mode:
            ox, oy = rs.integers(0, SIDE - CROP + 1, 2)
            x = x[:, :, oy:oy + CROP, ox:ox + CROP]
            if rs.random() < 0.5:
                x = x.flip(3)
        else:
            o = (SIDE - CROP) // 2
            x = x[:, :, o:o + CROP, o:o + CROP]
        return x

    t0 = time.time()
    net.train()
    for step in range(step0, steps):
        idx = rs.choice(ti, batch, replace=False)
        x = batch_of(idx, True)
        r_, b_, m_, _ = net(x)
        loss_r = ((r_.sigmoid() - torch.from_numpy(reg[idx])) ** 2 * wts).mean()
        bt = torch.from_numpy(brush[idx])
        ok = bt >= 0
        loss_b = F.cross_entropy(b_[ok], bt[ok]) if ok.any() else b_.sum() * 0
        loss_m = F.cross_entropy(m_, torch.from_numpy(mode[idx]))
        loss = 8.0 * loss_r + 0.5 * loss_b + 0.5 * loss_m
        opt.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), 2.0)
        opt.step()
        sched.step()
        if (step + 1) % log_every == 0 or step == steps - 1:
            with torch.no_grad():
                net.eval()
                xv = batch_of(vi[:256], False)
                rv, bv, mv, _ = net(xv)
                vmae = float((rv.sigmoid() - torch.from_numpy(reg[vi[:256]])).abs().mean())
                vb = torch.from_numpy(brush[vi[:256]])
                okv = vb >= 0
                bacc = float((bv.argmax(1)[okv] == vb[okv]).float().mean()) if okv.any() else float("nan")
                macc = float((mv.argmax(1) == torch.from_numpy(mode[vi[:256]])).float().mean())
                net.train()
            run.log(step + 1, loss=float(loss.detach()), loss_reg=float(loss_r.detach()), loss_brush=float(loss_b.detach()), loss_mode=float(loss_m.detach()), val_mae_norm=vmae,
                    val_brush_acc=bacc, val_mode_acc=macc, lr=float(sched.get_last_lr()[0]), seconds=round(time.time() - t0, 1))
            if progress:
                progress(step + 1, steps, vmae)
        if (step + 1) % ckpt_every == 0:
            run.checkpoint(step + 1, {f"net.{k}": v for k, v in to_npz_arrays(net).items()})
            torch.save(opt.state_dict(), run.dir / "checkpoints" / "opt.pt")
    net.eval()
    arrays = to_npz_arrays(net)
    meta = {"name": "stylenet", "version": 1, "crop": CROP, "side": SIDE, "targets": [t[0] for t in synth.TARGETS], "brushes": synth.BRUSHES, "modes": synth.MODES,
            "train_config": cfg, "run": run.id, "trained_on": "estilos sintéticos pintados por el pintor de Kernel (sin imágenes de terceros)"}
    run.checkpoint(steps, {f"net.{k}": v for k, v in arrays.items()}, {"final": True})
    if out_dir:
        save_model(Path(out_dir) / "stylenet_v1.npz", arrays, meta)
    return arrays, meta, run


# ------------------------------------------------------------------------------------------ inferencia (NumPy puro)
def _conv_s2(x, w, b):
    """x (N,C,H,W), w (O,C,3,3), stride 2, pad 1 -> (N,O,H/2,W/2). Igual a torch.nn.Conv2d(…, 3, 2, 1)."""
    xp = np.pad(x, ((0, 0), (0, 0), (1, 1), (1, 1)))
    win = np.lib.stride_tricks.sliding_window_view(xp, (3, 3), axis=(2, 3))[:, :, ::2, ::2]          # N,C,H',W',3,3
    y = np.tensordot(win, w, axes=([1, 4, 5], [1, 2, 3]))                                            # N,H',W',O
    return np.maximum(y.transpose(0, 3, 1, 2) + b[None, :, None, None], 0.0)


class StyleNetNP:
    def __init__(self, path):
        z = np.load(path, allow_pickle=False)
        self.meta = json.loads(str(z["meta"]))
        self.w = {k: z[k] for k in z.files if k != "meta"}
        self.crop, self.side = int(self.meta["crop"]), int(self.meta["side"])

    def _feat(self, x):
        x = (x - 0.5) / 0.25
        for i in (1, 2, 3, 4):
            x = _conv_s2(x, self.w[f"c{i}.weight"], self.w[f"c{i}.bias"])
        return x.mean((2, 3))

    def forward(self, batch):
        """batch (N,crop,crop,3) float [0,1] -> dict(reg (N,7) en [0,1], brush_logits, mode_logits, feat)"""
        x = np.ascontiguousarray(np.asarray(batch, np.float32).transpose(0, 3, 1, 2))
        f = self._feat(x)
        sig = lambda z: 1.0 / (1.0 + np.exp(-z))
        return {"reg": sig(f @ self.w["reg.weight"].T + self.w["reg.bias"]), "brush_logits": f @ self.w["brush.weight"].T + self.w["brush.bias"],
                "mode_logits": f @ self.w["mode.weight"].T + self.w["mode.bias"], "feat": f}

    def crops(self, rgb):
        """5 recortes (centro y esquinas) de la imagen llevada a side×side."""
        img = fit_side(np.asarray(rgb, np.float32), self.side)
        h, w = img.shape[:2]
        if min(h, w) < self.side:                                   # imagen más chica: se reescala
            from ..vision.imageio import resize
            img = resize(img, (max(self.side, w), max(self.side, h)))
            h, w = img.shape[:2]
        c = self.crop
        pos = [((h - c) // 2, (w - c) // 2), (0, 0), (0, w - c), (h - c, 0), (h - c, w - c)]
        return np.stack([img[y:y + c, x:x + c] for y, x in pos])

    def predict(self, rgb):
        """Estima el ADN de una imagen. -> dict(dna={…}, brush, brush_probs, mode, mode_probs, feat)"""
        o = self.forward(self.crops(rgb))
        reg = o["reg"].mean(0)
        sm = lambda z: np.exp(z - z.max(-1, keepdims=True)) / np.exp(z - z.max(-1, keepdims=True)).sum(-1, keepdims=True)
        bp, mp = sm(o["brush_logits"]).mean(0), sm(o["mode_logits"]).mean(0)
        dna = {n: synth.denorm_target(n, float(reg[i])) for i, (n, *_) in enumerate(synth.TARGETS)}
        return {"dna": dna, "brush": self.meta["brushes"][int(bp.argmax())], "brush_probs": {b: float(p) for b, p in zip(self.meta["brushes"], bp)},
                "mode": self.meta["modes"][int(mp.argmax())], "mode_probs": {m: float(p) for m, p in zip(self.meta["modes"], mp)}, "feat": o["feat"].mean(0)}
