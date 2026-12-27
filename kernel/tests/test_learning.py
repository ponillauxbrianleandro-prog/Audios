import json

import numpy as np
import pytest

from kernel_ai.learning import synth, tracker


def test_norm_denorm_roundtrip_and_bounds():
    for name, lo, hi, _ in synth.TARGETS:
        for v in (lo, (lo + hi) / 2, hi):
            assert synth.denorm_target(name, synth.norm_target(name, v)) == pytest.approx(v, rel=1e-6)
        assert 0 <= synth.norm_target(name, lo * 0.1) <= 1 and 0 <= synth.norm_target(name, hi * 10) <= 1     # fuera de rango se recorta


def test_synth_sample_is_deterministic_and_labelled():
    a, la = synth.render_sample(7, 64)
    b, lb = synth.render_sample(7, 64)
    c, lc = synth.render_sample(8, 64)
    assert a.shape == (64, 64, 3) and a.dtype == np.uint8 and np.array_equal(a, b) and la == lb
    assert not np.array_equal(a, c) and la["dna"] != lc["dna"]
    d = la["dna"]
    assert 0.0 <= d["jitter_color"] <= 0.031 and 0.02 <= d["radius_max"] <= 0.09 and d["radius_min"] < d["radius_max"]
    assert 0 <= la["mode"] < len(synth.MODES) and len(la["palette"]) >= 4


def test_tracker_lifecycle_checkpoints_and_index():
    run = tracker.Run.start("prueba", {"lr": 0.1}, seed=3)
    for i in range(1, 6):
        run.log(i, loss=1.0 / i)
    assert [m["step"] for m in run.metrics()] == [1, 2, 3, 4, 5] and run.metrics()[-1]["loss"] == pytest.approx(0.2)
    for s in (10, 20, 30, 40, 50):
        run.checkpoint(s, {"w": np.full(3, s, np.float32)}, {"note": f"s{s}"})
    assert len(list((run.dir / "checkpoints").glob("step-*.npz"))) == 3                 # solo los 3 más recientes
    step, arrs, extra = run.latest_checkpoint()
    assert step == 50 and arrs["w"].tolist() == [50, 50, 50] and extra["note"] == "s50"
    run.finish("done", {"best": 0.2})
    m = tracker.Run.open(run.id).meta()
    assert m["status"] == "done" and m["summary"] == {"best": 0.2} and m["config"] == {"lr": 0.1} and m["env"]["numpy"]
    runs = tracker.list_runs()
    assert runs[0]["id"] == run.id and runs[0]["status"] == "done"
    with pytest.raises(KeyError):
        tracker.Run.open("no-existe")


def _toy_shard(path, n=96, seed=0):
    """Tarea aprendible de juguete: el contraste de ruido determina radius_max; el modo depende del brillo medio."""
    r = np.random.default_rng(seed)
    imgs, labs = [], []
    for i in range(n):
        c = r.uniform(0.05, 0.5)
        base = r.uniform(0.3, 0.7)
        im = np.clip(base + c * r.standard_normal((128, 128, 3)), 0, 1)
        imgs.append((im * 255).astype(np.uint8))
        dna = {k: synth.denorm_target(k, 0.5) for k, *_ in synth.TARGETS}
        dna["radius_max"] = synth.denorm_target("radius_max", float(np.clip((c - 0.05) / 0.45, 0, 1)))
        labs.append({"mode": int(base > 0.5), "brush": int(c > 0.27), "dna": dna})
    np.savez_compressed(path, imgs=np.stack(imgs), labels=np.array([json.dumps(l) for l in labs]))


def test_stylenet_learns_toy_task_resumes_and_numpy_matches_torch(tmp_path):
    torch = pytest.importorskip("torch")
    from kernel_ai.learning import stylenet as SN
    p = tmp_path / "toy.npz"
    _toy_shard(p)
    arrays, meta, run = SN.train([p], out_dir=tmp_path, steps=60, batch=32, lr=3e-3, seed=1, log_every=20, ckpt_every=20)
    last = run.metrics()[-1]
    imgs, labs = SN.load_shards([p])
    reg, brush, mode = SN.targets_from_labels(labs)
    npnet = SN.StyleNetNP(tmp_path / "stylenet_v1.npz")
    o = npnet.forward(imgs[:64, 16:112, 16:112].astype(np.float32) / 255)
    mae_model = float(np.abs(o["reg"][:, 0] - reg[:64, 0]).mean())
    mae_mean = float(np.abs(reg[:64, 0].mean() - reg[:64, 0]).mean())              # línea base: predecir siempre el promedio
    assert mae_model < mae_mean * 0.8, (mae_model, mae_mean)
    assert last["val_mode_acc"] >= 0.5
    # NumPy == torch
    net = SN.build_torch()
    net.load_state_dict({k: torch.from_numpy(v) for k, v in arrays.items()})
    net.eval()
    with torch.no_grad():
        r_, _, _, f_ = net(torch.from_numpy(imgs[:4, 16:112, 16:112].astype(np.float32) / 255).permute(0, 3, 1, 2))
    assert np.abs(r_.sigmoid().numpy() - npnet.forward(imgs[:4, 16:112, 16:112].astype(np.float32) / 255)["reg"]).max() < 1e-4
    # reanudación: continúa desde el último punto de control
    n_before = len(run.metrics())
    SN.train([p], steps=80, batch=32, lr=3e-3, seed=1, log_every=20, ckpt_every=20, resume=run)
    steps = [m["step"] for m in run.metrics()]
    assert steps[n_before:] and steps[n_before] > 60 and steps[-1] == 80
    # predict() acepta una imagen cualquiera y devuelve un ADN dentro de rango
    pr = npnet.predict(imgs[0].astype(np.float32) / 255)
    assert set(pr["dna"]) == {t[0] for t in synth.TARGETS} and pr["brush"] in synth.BRUSHES and pr["mode"] in synth.MODES and pr["feat"].shape == (128,)
