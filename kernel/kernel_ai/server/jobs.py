"""Cola de trabajos persistente (SQLite) con hilos trabajadores.

Lo pesado (aprender un estilo, pintar, investigar en línea, exportar un juego) corre acá, fuera de las peticiones HTTP, y deja su avance en la
base de datos: si la aplicación se cierra a mitad de un trabajo, al volver ese trabajo figura como «interrumpido» (no se pierde ni queda «corriendo» para
siempre) y los que estaban en espera siguen en espera. Cancelar es cooperativo: el trabajo mira `ctx.check()` entre pasos.

Cada runner es `fn(ctx, params) -> dict` (resultado chico y serializable; los archivos grandes van a disco y se devuelven por nombre)."""
from __future__ import annotations

import json
import logging
import queue
import secrets
import sqlite3
import threading
import time
import traceback

from ..core import paths
from ..core.errors import UserError

STATUSES = ("queued", "running", "done", "failed", "cancelled", "interrupted")
MAX_QUEUE = 200
LOG_LINES = 60
HEARTBEAT_SEC = 2.0     # un trabajo en marcha avisa que sigue vivo cada tanto…
STALE_SEC = 15.0        # …y si pasa este tiempo sin avisar, su proceso se cayó: queda «interrumpido» (así dos procesos —la app y el MCP— comparten la cola sin pisarse)


class Cancelled(Exception):
    """El usuario canceló el trabajo."""


class JobError(UserError):
    """Pedido de trabajo inválido (tipo desconocido, parámetros mal formados): se le informa tal cual."""


def _iso(t: float | None) -> str | None:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t)) if t else None


class JobContext:
    def __init__(self, jobs: Jobs, job_id: str, ws):
        self.jobs, self.id, self.ws = jobs, job_id, ws
        self._last_push = 0.0
        self._log: list[str] = []

    def check(self):
        if self.jobs._cancel_requested(self.id):
            raise Cancelled()

    def progress(self, frac: float | None = None, message: str | None = None):
        """Avance (0–1) y mensaje. Mira si hay cancelación; no escribe en disco más de ~4 veces por segundo."""
        self.check()
        now = time.monotonic()
        if message:
            self._log.append(message)
            del self._log[:-LOG_LINES]
        if now - self._last_push < 0.25 and frac is not None and frac < 1.0:
            return
        self._last_push = now
        self.jobs._update(self.id, progress=None if frac is None else max(0.0, min(1.0, float(frac))), message=message, log=self._log)


class Jobs:
    def __init__(self, ws, runners: dict, workers: int = 1, db_path=None):
        self.ws, self.runners, self.n_workers = ws, dict(runners), max(1, workers)
        self._db = sqlite3.connect(str(db_path or paths.db_path()), check_same_thread=False, timeout=30)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA journal_mode=WAL")
        self._lock = threading.RLock()
        self._wake = threading.Condition(self._lock)
        self._threads: list[threading.Thread] = []
        self._stop = False
        self._subs: list[queue.Queue] = []
        self._running: set[str] = set()
        self._closed = False
        self._beat_stop = threading.Event()
        self._beat_thread: threading.Thread | None = None
        with self._lock, self._db:
            self._db.execute("""CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, kind TEXT NOT NULL, title TEXT, params TEXT, status TEXT NOT NULL, progress REAL DEFAULT 0,
                message TEXT DEFAULT '', result TEXT, error TEXT, created REAL, started REAL, finished REAL, cancel INTEGER DEFAULT 0, log TEXT DEFAULT '[]', heartbeat REAL)""")
            if "heartbeat" not in {r["name"] for r in self._db.execute("PRAGMA table_info(jobs)")}:     # bases creadas antes de esta columna
                self._db.execute("ALTER TABLE jobs ADD COLUMN heartbeat REAL")
        self._recover_stale()

    def _recover_stale(self) -> int:
        """Pasa a «interrumpido» lo que figura corriendo pero ya no late (su proceso se cerró o se cayó). Lo que late —de este u otro proceso— no se toca."""
        now = time.time()
        with self._lock, self._db:
            cur = self._db.execute("UPDATE jobs SET status='interrupted', message='La aplicación se cerró mientras este trabajo corría.', finished=? "
                                   "WHERE status='running' AND (heartbeat IS NULL OR heartbeat < ?)", (now, now - STALE_SEC))
        return cur.rowcount

    def _beat(self):
        while not self._beat_stop.wait(HEARTBEAT_SEC):
            try:
                with self._lock:
                    if self._closed:
                        return
                    now = time.time()
                    with self._db:
                        for jid in list(self._running):
                            self._db.execute("UPDATE jobs SET heartbeat=? WHERE id=? AND status='running'", (now, jid))
                changed = self._recover_stale()
            except sqlite3.ProgrammingError:      # la base se cerró mientras tanto (cierre de la aplicación)
                return
            if changed:
                logging.getLogger("kernel").warning("%d trabajo(s) de otro proceso dejaron de latir y quedaron interrumpidos", changed)

    # ------------------------------------------------------------------ ciclo de vida
    def start(self):
        with self._lock:
            if self._threads:
                return
            self._stop = False
            self._beat_stop.clear()
            for i in range(self.n_workers):
                t = threading.Thread(target=self._loop, name=f"kernel-job-{i}", daemon=True)
                t.start()
                self._threads.append(t)
            self._beat_thread = threading.Thread(target=self._beat, name="kernel-job-beat", daemon=True)
            self._beat_thread.start()

    def stop(self, timeout: float = 5.0):
        with self._wake:
            self._stop = True
            self._wake.notify_all()
        self._beat_stop.set()
        for t in self._threads:
            t.join(timeout)
        self._threads.clear()
        if self._beat_thread is not None:
            self._beat_thread.join(timeout)
            self._beat_thread = None

    def close(self):
        """Cierra con orden. Un trabajo que no alcance a terminar en unos segundos sigue en su hilo (daemon) y NO escribe en una base cerrada:
        queda «corriendo» sin latido y el próximo arranque lo marca «interrumpido»."""
        self.stop()
        with self._lock:
            self._closed = True
            self._db.close()

    # ------------------------------------------------------------------ eventos (para SSE)
    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=500)
        with self._lock:
            self._subs.append(q)
        return q

    def unsubscribe(self, q: queue.Queue):
        with self._lock:
            if q in self._subs:
                self._subs.remove(q)

    def _publish(self, job: dict):
        with self._lock:
            subs = list(self._subs)
        for q in subs:
            try:
                q.put_nowait(job)
            except queue.Full:   # un cliente lento no frena a los demás: se le descarta el evento (puede consultar el estado)
                pass

    # ------------------------------------------------------------------ API
    @staticmethod
    def _row(r) -> dict:
        d = {"id": r["id"], "kind": r["kind"], "title": r["title"] or r["kind"], "status": r["status"], "progress": round(r["progress"] or 0.0, 3), "message": r["message"] or "",
             "created": _iso(r["created"]), "started": _iso(r["started"]), "finished": _iso(r["finished"]), "error": r["error"],
             "result": json.loads(r["result"]) if r["result"] else None, "params": json.loads(r["params"]) if r["params"] else {}, "log": json.loads(r["log"] or "[]")}
        if r["started"] and r["finished"]:
            d["seconds"] = round(r["finished"] - r["started"], 1)
        return d

    def submit(self, kind: str, params: dict | None = None, title: str = "") -> dict:
        if kind not in self.runners:
            raise JobError(f"tipo de trabajo desconocido: {kind} (existen: {', '.join(sorted(self.runners))})")
        params = params or {}
        if not isinstance(params, dict):
            raise JobError("los parámetros del trabajo tienen que ser un objeto")
        try:
            text = json.dumps(params, ensure_ascii=False)
        except (TypeError, ValueError) as e:
            raise JobError(f"parámetros no serializables: {e}") from e
        if len(text) > 200_000:
            raise JobError("parámetros demasiado grandes")
        with self._wake:
            waiting = self._db.execute("SELECT COUNT(*) FROM jobs WHERE status IN ('queued','running')").fetchone()[0]
            if waiting >= MAX_QUEUE:
                raise JobError(f"hay {waiting} trabajos en la cola: esperá a que termine alguno")
            jid = "j_" + secrets.token_hex(5)
            with self._db:
                self._db.execute("INSERT INTO jobs(id,kind,title,params,status,created) VALUES(?,?,?,?, 'queued', ?)", (jid, kind, title[:120], text, time.time()))
            self._wake.notify()
        job = self.get(jid)
        self._publish(job)
        return job

    def get(self, jid: str) -> dict:
        with self._lock:
            r = self._db.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone()
        if r is None:
            raise JobError(f"no existe el trabajo {jid}")
        return self._row(r)

    def list(self, limit: int = 50, status: str | None = None) -> list[dict]:
        limit = max(1, min(int(limit), 500))
        with self._lock:
            if status:
                rows = self._db.execute("SELECT * FROM jobs WHERE status=? ORDER BY created DESC LIMIT ?", (status, limit)).fetchall()
            else:
                rows = self._db.execute("SELECT * FROM jobs ORDER BY created DESC LIMIT ?", (limit,)).fetchall()
        out = []
        for r in rows:
            d = self._row(r)
            d.pop("log")
            out.append(d)
        return out

    def cancel(self, jid: str) -> dict:
        with self._wake:
            r = self._db.execute("SELECT status FROM jobs WHERE id=?", (jid,)).fetchone()
            if r is None:
                raise JobError(f"no existe el trabajo {jid}")
            if r["status"] == "queued":
                with self._db:
                    self._db.execute("UPDATE jobs SET status='cancelled', finished=?, message='Cancelado antes de empezar.' WHERE id=?", (time.time(), jid))
            elif r["status"] == "running":
                with self._db:
                    self._db.execute("UPDATE jobs SET cancel=1, message='Cancelando…' WHERE id=?", (jid,))
        job = self.get(jid)
        self._publish(job)
        return job

    def wait(self, jid: str, timeout: float = 60.0) -> dict:
        """Espera a que termine (para la línea de comandos y las pruebas)."""
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            job = self.get(jid)
            if job["status"] in ("done", "failed", "cancelled", "interrupted"):
                return job
            time.sleep(0.05)
        raise TimeoutError(f"el trabajo {jid} no terminó en {timeout} s")

    # ------------------------------------------------------------------ internos
    def _cancel_requested(self, jid: str) -> bool:
        with self._lock:
            r = self._db.execute("SELECT cancel FROM jobs WHERE id=?", (jid,)).fetchone()
        return bool(r and r["cancel"])

    def _update(self, jid: str, **kv):
        sets, vals = [], []
        for k, v in kv.items():
            if k == "message" and v is None:
                continue
            if k == "progress" and v is None:
                continue
            sets.append(f"{k}=?")
            vals.append(json.dumps(v, ensure_ascii=False) if k in ("result", "log") else v)
        if not sets:
            return
        with self._lock, self._db:
            # Solo mientras figura «corriendo»: si otro proceso ya lo dio por muerto (dejó de latir) y su hilo sigue vivo, su avance no pisa el aviso
            # «La aplicación se cerró…» ni el progreso con que quedó. El estado final (`_loop`) sí se escribe siempre: si el trabajo terminó, eso es lo cierto.
            self._db.execute(f"UPDATE jobs SET {', '.join(sets)} WHERE id=? AND status='running'", (*vals, jid))
        self._publish(self.get(jid))

    def _next(self):
        with self._wake:
            while not self._stop:
                r = self._db.execute("SELECT id FROM jobs WHERE status='queued' ORDER BY created LIMIT 1").fetchone()
                if r:
                    with self._db:
                        cur = self._db.execute("UPDATE jobs SET status='running', started=?, heartbeat=?, message='Empezando…' WHERE id=? AND status='queued'", (time.time(), time.time(), r["id"]))
                    if cur.rowcount:
                        self._running.add(r["id"])
                        return r["id"]
                self._wake.wait(timeout=1.0)
        return None

    def _loop(self):
        while True:
            jid = self._next()
            if jid is None:
                return
            job = self.get(jid)
            self._publish(job)
            ctx = JobContext(self, jid, self.ws)
            status, result, error = "done", None, None
            try:
                result = self.runners[job["kind"]](ctx, job["params"])
                if result is not None and not isinstance(result, dict):
                    raise TypeError("el runner tiene que devolver un diccionario")
                ctx.check()
            except Cancelled:
                status, error = "cancelled", None
            except Exception as e:   # noqa: BLE001 — cualquier falla de un trabajo se informa, no tira el servidor
                status, error = "failed", (str(e) if isinstance(e, UserError) else f"{type(e).__name__}: {e}")     # a la persona se le habla sin nombres de clase
                ctx._log.append(traceback.format_exc()[-1800:])
                del ctx._log[:-LOG_LINES]
            with self._lock:
                self._running.discard(jid)
                if self._closed:
                    return
                with self._db:
                    self._db.execute("UPDATE jobs SET status=?, finished=?, progress=?, result=?, error=?, log=?, message=? WHERE id=?",
                                     (status, time.time(), 1.0 if status == "done" else (self._progress_of(jid)), json.dumps(result, ensure_ascii=False) if result is not None else None, error,
                                      json.dumps(ctx._log, ensure_ascii=False), {"done": "Listo.", "cancelled": "Cancelado.", "failed": "Falló."}[status], jid))
            self._publish(self.get(jid))

    def _progress_of(self, jid: str) -> float:
        r = self._db.execute("SELECT progress FROM jobs WHERE id=?", (jid,)).fetchone()
        return float(r["progress"] or 0.0) if r else 0.0
