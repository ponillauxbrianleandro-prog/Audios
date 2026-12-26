"""Almacén de referencias de Kernel (SQLite + imágenes normalizadas) con:
 - numeración por ORDEN DE LLEGADA («imagen 1», «imagen 2»…) estable y sin huecos: es lo que usa el «modo compilación»;
 - procedencia y licencia de cada imagen (origen, URL, autor, licencia, nota);
 - duplicados exactos (sha256) y casi-duplicados (dHash 64 bits) agrupados en clusters;
 - particiones entrenamiento/validación/prueba SIN FUGA: un cluster entero cae en una sola partición;
 - anotaciones JSON libres por imagen;
 - ítems solo-rasgos (investigación en línea: no se guardan los píxeles, solo lo derivado + URL/licencia).
Los datos viven en ~/.kernel/datasets/<nombre> (ver core/paths.py); nunca dentro del código."""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image

from ..core import paths
from ..vision import imageio

SCHEMA_VERSION = 1
KINDS = ("reference", "research", "generated", "synthetic")
FREE_LICENSES = ("cc0", "pd", "public domain", "dominio público", "propia", "own", "user-owned", "mit", "apache", "cc-by", "cc by", "cc-by-sa", "cc by-sa")
RESTRICTED_HINT = ("all rights reserved", "todos los derechos", "copyright", "©", "no commercial", "nc")
ORD_ES = {"primera": 1, "primer": 1, "segunda": 2, "tercera": 3, "tercer": 3, "cuarta": 4, "quinta": 5, "sexta": 6, "séptima": 7, "septima": 7,
          "octava": 8, "novena": 9, "décima": 10, "decima": 10}
ORD_EN = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10}


@dataclass
class Item:
    seq: int
    kind: str
    sha256: str
    phash: str
    cluster: int
    width: int
    height: int
    origin: str
    url: str
    author: str
    license: str
    note: str
    tags: list
    has_pixels: bool
    path: str
    added: str
    split: str
    annotations: dict = field(default_factory=dict)
    features: dict | None = None

    def to_dict(self, with_features=False):
        d = dict(self.__dict__)
        if not with_features:
            d["features"] = None if self.features is None else "…"
        return d

    @property
    def label(self):
        return f"imagen {self.seq}"


def license_status(lic: str) -> str:
    """libre | atribucion | desconocida | restringida (orientativo: no es asesoramiento legal)."""
    s = (lic or "").strip().lower()
    if not s or s in ("desconocida", "unknown", "?"):
        return "desconocida"
    if any(h in s for h in RESTRICTED_HINT) and "cc" not in s:
        return "restringida"
    if s.startswith("cc0") or s in ("pd", "public domain", "dominio público", "propia", "own", "user-owned"):
        return "libre"
    if any(k in s for k in FREE_LICENSES):
        return "atribucion"
    return "desconocida"


def content_sha(rgb, alpha, has_alpha) -> str:
    """Identidad de una imagen = sha256 de sus píxeles decodificados (8 bits) y su alfa si lo tiene; no depende del formato del archivo."""
    raw = np.ascontiguousarray((rgb * 255 + .5).astype(np.uint8)).tobytes()
    if has_alpha:
        raw += np.ascontiguousarray((alpha * 255 + .5).astype(np.uint8)).tobytes()
    return hashlib.sha256(raw).hexdigest()


def dhash(rgb) -> str:
    g = Image.fromarray((np.clip(np.asarray(rgb, np.float32), 0, 1) * 255 + .5).astype(np.uint8)).convert("L").resize((9, 8), Image.LANCZOS)
    a = np.asarray(g, np.int16)
    bits = (a[:, 1:] > a[:, :-1]).flatten()
    return f"{int(''.join('1' if b else '0' for b in bits), 2):016x}"


def hamming(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


class Store:
    def __init__(self, name="default", root: Path | None = None):
        self.name = paths.safe_name(name)
        self.dir = (Path(root) if root else paths.sub("datasets")) / self.name
        (self.dir / "images").mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.db = sqlite3.connect(str(self.dir / "dataset.sqlite"), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self._init()

    def close(self):
        with self._lock:
            self.db.close()

    # ---------------------------------------------------------------- esquema
    def _init(self):
        with self._lock, self.db:
            self.db.execute("CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT)")
            self.db.execute("""CREATE TABLE IF NOT EXISTS items(
                seq INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, sha256 TEXT NOT NULL, phash TEXT NOT NULL DEFAULT '', cluster INTEGER NOT NULL DEFAULT 0,
                width INTEGER, height INTEGER, origin TEXT, url TEXT, author TEXT, license TEXT, note TEXT, tags TEXT DEFAULT '[]',
                has_pixels INTEGER DEFAULT 1, path TEXT DEFAULT '', added TEXT, split TEXT DEFAULT '', annotations TEXT DEFAULT '{}', features TEXT)""")
            self.db.execute("CREATE INDEX IF NOT EXISTS ix_sha ON items(sha256)")
            row = self.db.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
            if row is None:
                self.db.execute("INSERT INTO meta VALUES('schema_version', ?)", (str(SCHEMA_VERSION),))
            elif int(row["value"]) > SCHEMA_VERSION:
                raise RuntimeError(f"El dataset «{self.name}» es de una versión más nueva ({row['value']}). Actualizá Kernel.")

    @staticmethod
    def _item(r) -> Item:
        return Item(seq=r["seq"], kind=r["kind"], sha256=r["sha256"], phash=r["phash"], cluster=r["cluster"], width=r["width"] or 0, height=r["height"] or 0,
                    origin=r["origin"] or "", url=r["url"] or "", author=r["author"] or "", license=r["license"] or "", note=r["note"] or "",
                    tags=json.loads(r["tags"] or "[]"), has_pixels=bool(r["has_pixels"]), path=r["path"] or "", added=r["added"] or "",
                    split=r["split"] or "", annotations=json.loads(r["annotations"] or "{}"),
                    features=json.loads(r["features"]) if r["features"] else None)

    # ---------------------------------------------------------------- altas
    def add(self, src, *, kind="reference", origin="user", url="", author="", license="desconocida", note="", tags=(), features=None) -> tuple[Item, bool]:
        """Agrega una imagen. -> (item, es_nueva). Si ya estaba (mismo contenido) devuelve la existente y False: conserva su número."""
        if kind not in KINDS:
            raise ValueError(f"tipo desconocido: {kind}")
        rgb, alpha, info = imageio.load_rgba(src, max_side=4096)
        sha = content_sha(rgb, alpha, info["has_alpha"])
        with self._lock:
            ex = self.db.execute("SELECT * FROM items WHERE sha256=? AND has_pixels=1 AND kind=?", (sha, kind)).fetchone()
            if ex:
                return self._item(ex), False
            ph = dhash(rgb * alpha[..., None] + (1 - alpha[..., None]))
            with self.db:
                cur = self.db.execute(
                    "INSERT INTO items(kind,sha256,phash,width,height,origin,url,author,license,note,tags,has_pixels,added,features) VALUES(?,?,?,?,?,?,?,?,?,?,?,1,?,?)",
                    (kind, sha, ph, rgb.shape[1], rgb.shape[0], origin, url, author, license, note, json.dumps(list(tags)),
                     time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), json.dumps(features) if features else None))
                seq = int(cur.lastrowid)
                rel = f"images/{seq:06d}.png"
                imageio.save_rgb(self.dir / rel, rgb, alpha if info["has_alpha"] else None)
                self.db.execute("UPDATE items SET path=? WHERE seq=?", (rel, seq))
            self._recluster()
            return self.get(seq), True

    def add_features_only(self, features: dict, *, url="", author="", license="desconocida", origin="research", note="", tags=(), sha256=None) -> Item:
        """Investigación en línea: no se guardan píxeles, solo los rasgos derivados + procedencia."""
        sha = sha256 or hashlib.sha256(json.dumps(features, sort_keys=True, default=str).encode()).hexdigest()
        with self._lock, self.db:
            cur = self.db.execute(
                "INSERT INTO items(kind,sha256,phash,width,height,origin,url,author,license,note,tags,has_pixels,added,features) VALUES('research',?,?,?,?,?,?,?,?,?,?,0,?,?)",
                (sha, "", 0, 0, origin, url, author, license, note, json.dumps(list(tags)), time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), json.dumps(features, default=str)))
            return self.get(int(cur.lastrowid))

    # ---------------------------------------------------------------- consultas
    def get(self, seq: int) -> Item:
        with self._lock:
            r = self.db.execute("SELECT * FROM items WHERE seq=?", (int(seq),)).fetchone()
        if r is None:
            raise KeyError(f"no existe la imagen {seq} en el dataset «{self.name}»")
        return self._item(r)

    def items(self, kind=None, tag=None, split=None) -> list[Item]:
        with self._lock:
            rows = self.db.execute("SELECT * FROM items ORDER BY seq").fetchall()
        out = [self._item(r) for r in rows]
        return [i for i in out if (kind is None or i.kind == kind) and (tag is None or tag in i.tags) and (split is None or i.split == split)]

    def __len__(self):
        with self._lock:
            return int(self.db.execute("SELECT COUNT(*) FROM items").fetchone()[0])

    def path(self, seq: int) -> Path:
        it = self.get(seq)
        if not it.has_pixels:
            raise ValueError(f"la {it.label} es solo de rasgos (no se guardaron píxeles)")
        p = (self.dir / it.path).resolve()
        if self.dir.resolve() not in p.parents:
            raise ValueError("ruta fuera del dataset")
        return p

    def load(self, seq: int):
        """-> (rgb, alpha)"""
        rgb, a, _ = imageio.load_rgba(self.path(seq))
        return rgb, a

    # ---------------------------------------------------------------- edición
    def annotate(self, seq: int, **kv) -> Item:
        with self._lock, self.db:
            it = self.get(seq)
            ann = {**it.annotations, **kv}
            self.db.execute("UPDATE items SET annotations=? WHERE seq=?", (json.dumps(ann, ensure_ascii=False, default=str), int(seq)))
        return self.get(seq)

    META_FIELDS = ("note", "license", "author", "url")

    def update_meta(self, seq: int, **kv) -> Item:
        """Corrige nota, licencia, autor o URL de una referencia. La identidad (número, contenido) no cambia."""
        bad = sorted(set(kv) - set(self.META_FIELDS))
        if bad:
            raise ValueError(f"campos que no se pueden editar: {', '.join(bad)}")
        with self._lock, self.db:
            self.get(seq)
            for k, v in kv.items():
                self.db.execute(f"UPDATE items SET {k}=? WHERE seq=?", (str(v), int(seq)))   # el nombre de columna sale de META_FIELDS (validado arriba)
        return self.get(seq)

    def set_tags(self, seq: int, tags) -> Item:
        with self._lock, self.db:
            self.db.execute("UPDATE items SET tags=? WHERE seq=?", (json.dumps(sorted(set(tags))), int(seq)))
        return self.get(seq)

    def set_features(self, seq: int, features: dict) -> Item:
        with self._lock, self.db:
            self.db.execute("UPDATE items SET features=? WHERE seq=?", (json.dumps(features, default=str), int(seq)))
        return self.get(seq)

    def remove(self, seq: int):
        """Borra la imagen y sus datos. Los números de las demás NO cambian (la numeración es por llegada y no se reutiliza)."""
        with self._lock, self.db:
            it = self.get(seq)
            if it.has_pixels:
                try:
                    (self.dir / it.path).unlink()
                except FileNotFoundError:
                    pass
            self.db.execute("DELETE FROM items WHERE seq=?", (int(seq),))
        self._recluster()

    def verify(self) -> dict:
        """Integridad del dataset: cada imagen guardada se vuelve a decodificar y su identidad (sha256 de contenido) debe coincidir
        con la registrada. -> {ok, checked, missing[seq], corrupt[seq]}"""
        missing, corrupt, n = [], [], 0
        for it in self.items():
            if not it.has_pixels:
                continue
            n += 1
            p = self.dir / it.path
            if not p.exists():
                missing.append(it.seq)
                continue
            try:
                rgb, alpha, info = imageio.load_rgba(p, max_side=4096)
            except Exception:
                corrupt.append(it.seq)
                continue
            if content_sha(rgb, alpha, info["has_alpha"]) != it.sha256:
                corrupt.append(it.seq)
        return {"ok": not missing and not corrupt, "checked": n, "missing": missing, "corrupt": corrupt}

    # ---------------------------------------------------------------- duplicados y particiones
    def _recluster(self, max_dist=6):
        """Agrupa por dHash (distancia de Hamming ≤ max_dist) con unión-búsqueda; el cluster = menor seq del grupo."""
        with self._lock:
            rows = self.db.execute("SELECT seq, phash FROM items WHERE has_pixels=1 AND phash!='' ORDER BY seq").fetchall()
            parent = {r["seq"]: r["seq"] for r in rows}

            def find(x):
                while parent[x] != x:
                    parent[x] = parent[parent[x]]
                    x = parent[x]
                return x
            hs = [(r["seq"], r["phash"]) for r in rows]
            for i in range(len(hs)):
                for j in range(i + 1, len(hs)):
                    if hamming(hs[i][1], hs[j][1]) <= max_dist:
                        a, b = find(hs[i][0]), find(hs[j][0])
                        if a != b:
                            parent[max(a, b)] = min(a, b)
            with self.db:
                for s in parent:
                    self.db.execute("UPDATE items SET cluster=? WHERE seq=?", (find(s), s))
                self.db.execute("UPDATE items SET cluster=seq WHERE has_pixels=0")

    def duplicates(self) -> list[list[int]]:
        groups = {}
        for it in self.items():
            if it.has_pixels:
                groups.setdefault(it.cluster, []).append(it.seq)
        return [g for g in groups.values() if len(g) > 1]

    def split(self, seed=0, fractions=(0.7, 0.15, 0.15), names=("train", "val", "test")) -> dict:
        """Partición determinista y SIN FUGA: todos los ítems de un cluster quedan en la misma partición."""
        from ..core.rng import rng
        items = self.items()
        clusters = sorted({i.cluster for i in items})
        r = rng(seed, "split", self.name)
        order = list(r.permutation(len(clusters)))
        n = len(clusters)
        cuts = np.cumsum(np.asarray(fractions, float) / sum(fractions)) * n
        assign = {}
        for rank, ci in enumerate(order):
            k = int(np.searchsorted(cuts, rank + 0.5))
            assign[clusters[ci]] = names[min(k, len(names) - 1)]
        with self._lock, self.db:
            for it in items:
                self.db.execute("UPDATE items SET split=? WHERE seq=?", (assign[it.cluster], it.seq))
        counts = {nm: 0 for nm in names}
        for it in items:
            counts[assign[it.cluster]] += 1
        return {"seed": seed, "clusters": n, "counts": counts}

    # ---------------------------------------------------------------- resolución de «imagen N» en lenguaje natural
    def resolve(self, text: str) -> int | None:
        """«imagen 3», «#3», «la tercera», «image 3», «the third one», «la última» -> seq (o None). Solo mira números existentes."""
        t = text.lower().strip()
        have = {i.seq for i in self.items()}
        if not have:
            return None
        if re.search(r"\b(última|ultima|last|latest|ultimo|último)\b", t):
            return max(have)
        m = re.search(r"(?:imagen|image|img|foto|referencia|ref|#)\s*(?:n[º°o]?\s*)?#?\s*(\d+)", t) or re.search(r"#\s*(\d+)", t) or re.search(r"\b(\d+)\b", t)
        if m and int(m.group(1)) in have:
            return int(m.group(1))
        for w, n in {**ORD_ES, **ORD_EN}.items():
            if re.search(rf"\b{w}\b", t):
                order = sorted(have)
                return order[n - 1] if n - 1 < len(order) else None
        return None

    # ---------------------------------------------------------------- manifiesto de procedencia (sin píxeles)
    def manifest(self) -> dict:
        its = self.items()
        return {"dataset": self.name, "n_items": len(its), "schema_version": SCHEMA_VERSION,
                "licenses": {s: sum(1 for i in its if license_status(i.license) == s) for s in ("libre", "atribucion", "desconocida", "restringida")},
                "items": [{"seq": i.seq, "label": i.label, "kind": i.kind, "sha256": i.sha256[:16], "size": [i.width, i.height], "origin": i.origin, "url": i.url,
                           "author": i.author, "license": i.license, "license_status": license_status(i.license), "added": i.added, "split": i.split,
                           "cluster": i.cluster, "has_pixels": i.has_pixels, "tags": i.tags} for i in its]}
