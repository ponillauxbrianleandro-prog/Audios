"""Comprobaciones de lo que Kernel (kernel/) usa del motor: PyTorch (CPU) y el propio Kernel (suite rápida, rueda instalada, juego de Godot con el motor real).

`pytorch` es rápida (segundos). Las de `kernel` son largas (minutos): corren solo con `engine verify` completo (quick=False), nunca con `--quick`.
Cada una guarda lo que midió en engine/QA/evidence/<herramienta>/ y devuelve (ok, nota, archivos de evidencia)."""
from __future__ import annotations

import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

from . import env
from .registry import check, ev

KERNEL = env.REPO / "kernel"
PY = str(env.VENV / "bin" / "python") if (env.VENV / "bin" / "python").exists() else sys.executable
TAIL = 4000


def _tail(text: str, n: int = TAIL) -> str:
    return env.clean(text)[-n:]


# ----------------------------------------------------------------------------------------------------- PyTorch (CPU)
@check("pytorch", "versión fijada +cpu y sin CUDA; una red chica aprende (pérdida −90 %), es reproducible con la misma semilla y con lr=0 NO aprende (control negativo); bf16 en CPU cercano a fp32")
def _pytorch():
    import torch
    want = re.search(r"^torch==(\S+)", (env.ENGINE / "requirements.torch.txt").read_text(encoding="utf-8"), re.M).group(1)
    torch.set_num_threads(1)                                   # un solo hilo: la suma en paralelo puede cambiar los últimos bits y la prueba de reproducibilidad pide igualdad exacta

    def train(seed: int, lr: float, steps: int = 400):
        torch.manual_seed(seed)
        x = torch.linspace(-1, 1, 256).unsqueeze(1)
        y = torch.sin(3 * x)
        net = torch.nn.Sequential(torch.nn.Linear(1, 32), torch.nn.Tanh(), torch.nn.Linear(32, 32), torch.nn.Tanh(), torch.nn.Linear(32, 1))
        opt = torch.optim.Adam(net.parameters(), lr=lr)
        first = None
        for _ in range(steps):
            opt.zero_grad()
            loss = torch.nn.functional.mse_loss(net(x), y)
            first = float(loss.detach()) if first is None else first
            loss.backward()
            opt.step()
        with torch.no_grad():
            last = float(torch.nn.functional.mse_loss(net(x), y))
        return first, last, [p.detach().clone() for p in net.parameters()]

    f1, l1, p1 = train(0, 0.02)
    f2, l2, p2 = train(0, 0.02)
    f3, l3, _ = train(1, 0.02)
    f0, l0, _ = train(0, 0.0)                                  # control negativo: sin paso de aprendizaje la pérdida no puede bajar
    a = torch.randn(256, 256, generator=torch.Generator().manual_seed(3))
    b = torch.randn(256, 256, generator=torch.Generator().manual_seed(4))
    ref = a @ b
    with torch.autocast("cpu", dtype=torch.bfloat16):
        low = (a @ b).float()
    bf16_err = float((low - ref).norm() / ref.norm())
    res = {"torch": torch.__version__, "pinned": want, "cuda_build": torch.version.cuda, "cuda_available": torch.cuda.is_available(), "threads_used_in_check": 1,
           "loss_first": round(f1, 5), "loss_last": round(l1, 6), "drop": round(1 - l1 / f1, 4), "same_seed_identical": all(torch.equal(u, v) for u, v in zip(p1, p2)),
           "other_seed_differs": abs(l3 - l1) > 1e-9 or abs(f3 - f1) > 1e-9, "lr0_loss_first": round(f0, 5), "lr0_loss_last": round(l0, 5), "bf16_matmul_rel_error": round(bf16_err, 5),
           "mkldnn": bool(torch.backends.mkldnn.is_available())}
    e = ev("pytorch") / "torch_check.json"
    e.write_text(json.dumps(res, indent=1) + "\n")
    checks = {
        "versión igual a la fijada": torch.__version__ == want and want.endswith("+cpu"),
        "sin CUDA": torch.version.cuda is None and not torch.cuda.is_available(),
        "aprende (pérdida −90 %)": l1 < 0.1 * f1,
        "reproducible con la misma semilla (parámetros idénticos)": res["same_seed_identical"],
        "otra semilla da otro resultado": res["other_seed_differs"],
        "control negativo: con lr=0 NO aprende": abs(l0 - f0) < 1e-6 and l0 > 0.9 * f0,
        "bf16 cerca de fp32 (error relativo < 3 %)": bf16_err < 0.03,
    }
    bad = [k for k, v in checks.items() if not v]
    return (not bad), (f"torch {torch.__version__}; pérdida {f1:.3f}→{l1:.4f} (−{100 * (1 - l1 / f1):.1f} %); lr=0: {f0:.3f}→{l0:.3f}; bf16 error {100 * bf16_err:.2f} %" + (f"; FALLAN: {bad}" if bad else "")), [e]


# ----------------------------------------------------------------------------------------------------- Kernel (kernel/)
@check("kernel", "suite rápida de pytest (todo salvo las pruebas lentas con motor real) en el Python del motor: sin fallas", quick=False)
def _kernel_fast():
    r = env.run([PY, "-m", "pytest", "-m", "not slow", "-p", "no:cacheprovider"], cwd=KERNEL, timeout=2400)
    out = env.clean(r.stdout + r.stderr)
    last = [ln for ln in out.splitlines() if re.search(r"\b(passed|failed|error)", ln)][-1:] or ["(sin línea de resumen)"]
    m = re.search(r"(\d+) passed", last[0])
    n_passed = int(m.group(1)) if m else 0
    e = ev("kernel") / "pytest_fast.txt"
    e.write_text(f"comando: pytest -m 'not slow' (cwd=kernel/)\nresumen: {last[0]}\n\n{_tail(out, 3000)}\n")
    ok = r.returncode == 0 and n_passed >= 350 and "failed" not in last[0]
    return ok, f"{last[0].strip()} (código {r.returncode})", [e]


@check("kernel", "rueda de Python: se arma, se instala en un entorno limpio y pasa smoke.py comparada con el código fuente (necesita red para pip)", quick=False)
def _kernel_wheel():
    r = env.run(["bash", "packaging/wheel_check.sh", PY, "--compare-source", PY], cwd=KERNEL, timeout=1800)
    out = env.clean(r.stdout + r.stderr)
    m = re.search(r"(\d+)/(\d+) comprobaciones bien", out)
    good, total = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
    e = ev("kernel") / "wheel_smoke.txt"
    keep = [ln for ln in out.splitlines() if ln.startswith(("OK ", "MAL")) or "comprobaciones bien" in ln]
    e.write_text("comando: packaging/wheel_check.sh PY --compare-source PY (cwd=kernel/)\n\n" + "\n".join(keep) + "\n")
    shutil.rmtree(KERNEL / "build" / "venv-wheel-clean", ignore_errors=True)
    shutil.rmtree(KERNEL / "build" / "venv-wheel-build", ignore_errors=True)
    return (r.returncode == 0 and total >= 26 and good == total), (f"{good}/{total} comprobaciones (código {r.returncode})" if m else f"sin resumen de smoke.py: {_tail(out, 300)}"), [e]


@check("kernel", "juego de Godot 2D de punta a punta con el motor real: importa, 20 pruebas unitarias, el robot gana 4/4 niveles y los controles negativos pierden; el ejecutable exportado corre y la versión web arranca en Chromium", quick=False)
def _kernel_godot():
    if not env.GODOT.exists():
        return None, "no hay Godot instalado (engine ensure)", []
    out = Path(tempfile.mkdtemp(prefix="kverify_kgodot_"))
    try:
        r = env.run([PY, "tools/godot_evidence.py", str(out), "--quick", "--only", "cma-2d"], cwd=KERNEL, timeout=2400)
        f = out / "evidence.json"
        if not f.is_file():
            return False, f"no generó evidence.json (código {r.returncode}): {_tail(r.stdout + r.stderr, 400)}", []
        doc = json.loads(f.read_text(encoding="utf-8"))
        s = doc["samples"]["cma-2d"]
        v, st = s["verify"], s["verify"]["steps"]
        sj = st.get("selftest", {})
        web = s["builds"].get("web", {}).get("browser", {})
        run = s["builds"].get("linux", {}).get("run", {})
        controls = {k: c.get("won") for k, c in (sj.get("controls") or {}).items()}
        checks = {
            "verificación del motor OK": v.get("ok") is True,
            "pruebas unitarias sin fallas": st.get("unittest", {}).get("failed") == 0 and (st.get("unittest", {}).get("checks") or 0) >= 20,
            "robot gana todos los niveles": sj.get("levels") == sj.get("levels_won") == 4,
            "controles negativos pierden (inactivo y sin saltar)": controls.get("idle") is False and controls.get("no_jump") is False,
            "ejecutable de Linux corre y gana el nivel 1": run.get("status") == "pasó" and run.get("levels_won") == 1,
            "exportaciones Windows y web existen": s["builds"].get("windows", {}).get("status") == "pasó" and s["builds"].get("web", {}).get("status") == "pasó",
        }
        bad = [k for k, ok in checks.items() if not ok]
        evid = ev("kernel")
        for name in ("cma-2d_menu.png", "cma-2d_nivel1.png", "cma-2d_web_despues.png"):
            if (out / name).is_file():
                shutil.copy(out / name, evid / f"godot-2d-{name.replace('cma-2d_', '')}")
        slim = {"generado": "kernel/tools/godot_evidence.py --quick --only cma-2d", "godot": doc.get("godot"), "muestra": {k: s[k] for k in ("dimension", "mode", "quick", "levels", "files", "verify", "builds")}}
        e = evid / "godot_2d_quick.json"
        e.write_text(json.dumps(slim, indent=1, ensure_ascii=False) + "\n")
        files = [e] + sorted(evid.glob("godot-2d-*.png"))
        if bad:
            return False, f"FALLAN: {bad}", files
        if web.get("status") == "omitido":
            return None, f"todo pasó salvo la web en Chromium (omitida: {web.get('why', '')[:120]})", files
        if web.get("status") != "pasó":
            return False, f"la compilación web no arrancó en Chromium: {web.get('why', web)}", files
        return True, (f"verificado con {doc.get('godot', '')[:12]}: 20 pruebas, 4/4 niveles, controles {controls}, ejecutable corrió, web en Chromium listo en {web.get('ready_ms')} ms y nivel en {web.get('level_ms')} ms"), files
    finally:
        shutil.rmtree(out, ignore_errors=True)
