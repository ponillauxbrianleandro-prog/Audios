"""Seguimiento de corridas de entrenamiento: configuración, métricas (JSONL), puntos de control (npz atómicos), reanudación y un índice
SQLite para listar corridas. Todo bajo ~/.kernel/runs; no depende de servicios externos (exportable a MLflow si se quisiera)."""
from __future__ import annotations

import json
import os
import platform
import sqlite3
import sys
import time
from pathlib import Path

import numpy as np

from ..core import jsonio, paths


def _index() -> sqlite3.Connection:
    con = sqlite3.connect(str(paths.sub("runs") / "index.sqlite"))
    con.execute("CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, name TEXT, status TEXT, started TEXT, finished TEXT, summary TEXT)")
    return con


class Run:
    def __init__(self, run_id: str, root: Path):
        self.id, self.dir = run_id, root
        self.metrics_path = self.dir / "metrics.jsonl"

    # ---------------------------------------------------------------- ciclo de vida
    @classmethod
    def start(cls, name: str, config: dict, seed: int | None = None) -> "Run":
        rid = time.strftime("%Y%m%d-%H%M%S") + "-" + paths.safe_name(name)
        d = paths.sub("runs") / rid
        n = 1
        while d.exists():
            n += 1
            d = paths.sub("runs") / f"{rid}-{n}"
        (d / "checkpoints").mkdir(parents=True)
        run = cls(d.name, d)
        meta = {"id": run.id, "name": name, "status": "running", "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "seed": seed,
                "config": config, "env": {"python": sys.version.split()[0], "platform": platform.platform(), "numpy": np.__version__,
                                          "torch": _torch_version(), "cpu_count": os.cpu_count()}}
        jsonio.write_json(d / "run.json", meta)
        with _index() as con:
            con.execute("INSERT OR REPLACE INTO runs VALUES(?,?,?,?,?,?)", (run.id, name, "running", meta["started"], "", ""))
        return run

    @classmethod
    def open(cls, run_id: str) -> "Run":
        d = paths.sub("runs") / paths.safe_name(run_id)
        if not (d / "run.json").exists():
            raise KeyError(f"no existe la corrida {run_id}")
        return cls(d.name, d)

    def meta(self) -> dict:
        return jsonio.read_json(self.dir / "run.json")

    def log(self, step: int, **metrics) -> None:
        rec = {"step": int(step), "t": round(time.time(), 2), **{k: (float(v) if isinstance(v, (int, float, np.floating)) else v) for k, v in metrics.items()}}
        with open(self.metrics_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def metrics(self) -> list[dict]:
        if not self.metrics_path.exists():
            return []
        return [json.loads(ln) for ln in self.metrics_path.read_text(encoding="utf-8").splitlines() if ln.strip()]

    def checkpoint(self, step: int, arrays: dict, extra: dict | None = None) -> Path:
        """Guarda un punto de control atómico (npz + json). Conserva los 3 más recientes."""
        tmp = self.dir / "checkpoints" / f"tmp-{os.getpid()}.npz"
        np.savez(tmp, **arrays)
        final = self.dir / "checkpoints" / f"step-{int(step):08d}.npz"
        os.replace(tmp, final)
        jsonio.write_json(final.with_suffix(".json"), {"step": int(step), **(extra or {})})
        old = sorted((self.dir / "checkpoints").glob("step-*.npz"))[:-3]
        for p in old:
            p.unlink(missing_ok=True)
            p.with_suffix(".json").unlink(missing_ok=True)
        return final

    def latest_checkpoint(self):
        """-> (step, arrays dict, extra dict) o None."""
        cks = sorted((self.dir / "checkpoints").glob("step-*.npz"))
        if not cks:
            return None
        z = np.load(cks[-1], allow_pickle=False)
        return int(cks[-1].stem.split("-")[1]), {k: z[k] for k in z.files}, jsonio.read_json(cks[-1].with_suffix(".json"))

    def finish(self, status="done", summary: dict | None = None) -> None:
        meta = self.meta()
        meta.update(status=status, finished=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), summary=summary or {})
        jsonio.write_json(self.dir / "run.json", meta)
        with _index() as con:
            con.execute("UPDATE runs SET status=?, finished=?, summary=? WHERE id=?", (status, meta["finished"], json.dumps(summary or {}, default=str), self.id))


def list_runs(limit=50) -> list[dict]:
    with _index() as con:
        rows = con.execute("SELECT id,name,status,started,finished,summary FROM runs ORDER BY started DESC LIMIT ?", (limit,)).fetchall()
    return [{"id": r[0], "name": r[1], "status": r[2], "started": r[3], "finished": r[4], "summary": json.loads(r[5]) if r[5] else {}} for r in rows]


def _torch_version():
    try:
        import importlib.metadata as md
        return md.version("torch")
    except Exception:
        return None
