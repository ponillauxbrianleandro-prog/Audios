"""Biblioteca de personajes y escenarios en ~/.kernel/characters/<id>/:

  character.json   nombre, tipo, correcciones, lo aprendido y la lista de entrenamientos
  refs/            tus imágenes (el mismo almacén numerado de las referencias de siempre)
  cache/<n>/       análisis de cada imagen (recorte, esqueleto, títere); se puede volver a generar
  runs/<id>/       cada entrenamiento con sus resultados y su procedimiento

Nada se borra para siempre: lo que se borra se copia antes a backups/."""
from __future__ import annotations

import gc
import io
import json
import logging
import math
import os
import re
import secrets
import shutil
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image

from ..core import jsonio, paths
from ..core.errors import UserError
from ..dataset.store import Store
from ..vision.imageio import ImageError
from . import cutout as cutout_mod
from . import face as face_mod
from . import puppet as puppet_mod
from . import rig

SCHEMA_VERSION = 1
ENGINE = "0.3"                           # generación del motor de personajes que hace las corridas nuevas (Obra nueva con maniquí, Estudio, Escenario)
LEGACY_ENGINE = "0.2"                    # las corridas de antes (muñeco recortado de tu imagen): la migración 2 las marca y la interfaz las muestra como «versión anterior»
ANALYSIS_VERSION = 6                     # subir al cambiar recorte, esqueleto o títere: el análisis guardado se rehace solo
KINDS = ("auto", "character", "environment")
TYPES = ("auto", "2d", "3d2d", "3d")
VIEWS = ("auto", "front", "side", "back")
ID_RX = re.compile(r"^[a-z0-9_]{3,40}$")
MAX_REFS = 200


class CharacterError(UserError):
    """Pedido inválido sobre un personaje: se informa tal cual."""


def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


@dataclass
class Analysis:
    seq: int
    rgb: np.ndarray                      # tamaño de trabajo
    alpha: np.ndarray
    mask: np.ndarray
    cut: dict
    joints: dict                         # píxeles del tamaño de trabajo
    joints_source: dict
    puppet: object
    face: dict                           # rasgos para expresiones (coordenadas del recorte de la cabeza)
    view: str
    score: float
    warnings: list = field(default_factory=list)
    net_face: dict = field(default_factory=dict)     # puntos de la cara que dio la red (para rearmar las piezas si cambia el esqueleto)


def guess_view(face_feats: dict, det_face: dict) -> str:
    if "eye_L" in face_feats:
        return "front"
    eyes = [k for k in ("eye_L", "eye_R") if k in det_face]
    if len(eyes) == 2:
        return "front"
    if eyes or "nose" in det_face:
        return "side"
    return "back"


def classify(cut, mask: np.ndarray, net: float | None, joints: dict | None = None) -> str:
    """¿El protagonista es un personaje o el lugar? Es la MISMA decisión que usa `parsing.classify` al mirar una imagen (forma de la figura + red de poses):
    un fondo con mucho detalle nunca vuelve «escenario» a un personaje; una silueta parada es personaje aunque la red de poses no la reconozca (armaduras,
    pixel art). Una imagen recortada (con transparencia) siempre es un personaje."""
    if cut.method == "transparencia":
        return "character"
    if net is None or joints is None:                           # sin la red: lo que diga el recorte
        return cut.kind
    from . import parsing

    h, w = mask.shape
    if not (mask > 0.5).any():
        return "environment"
    return parsing.classify(mask, {"joints": joints, "net": net}, h, w)


def _score(cut, mask, joints, view) -> float:
    """Qué tan buena es una imagen como «principal»: cuerpo entero, de frente, bien recortado y grande."""
    ys, xs = np.nonzero(mask > 0.5)
    if not len(ys):
        return 0.0
    h, w = mask.shape
    height = ys.max() - ys.min() + 1
    touches = sum([(mask[0] > 0.5).mean() > 0.02, (mask[-1] > 0.5).mean() > 0.02, (mask[:, 0] > 0.5).mean() > 0.02,
                   (mask[:, -1] > 0.5).mean() > 0.02])
    full = 1.0 if touches == 0 else 0.45 ** touches
    size = min(1.0, height / 500.0)
    views = {"front": 1.0, "side": 0.6, "back": 0.4}[view]
    clean = 0.5 + 0.5 * float(cut.get("confidence", 0.5))
    return round(float(full * (0.5 + 0.5 * size) * views * clean), 4)


def _busy_files(folder: Path) -> list[str]:
    """(Windows) Los archivos que alguien tiene abiertos, para anotarlos en el registro. Se prueba abrirlos sin compartir: no se modifica nada."""
    if os.name != "nt":
        return []
    import ctypes
    from ctypes import wintypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.restype = wintypes.HANDLE
    k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    out = []
    for f in sorted(p for p in folder.rglob("*") if p.is_file()):
        handle = k32.CreateFileW(str(f), 0x80000000, 0, None, 3, 0x80, None)          # lectura, sin compartir, solo si existe
        if handle == wintypes.HANDLE(-1).value:
            out.append(f.relative_to(folder).as_posix())
        else:
            k32.CloseHandle(handle)
    return out[:12]


def _move_folder(src: Path, dst: Path, waits=(0.0, 0.1, 0.3, 0.7, 1.5)):
    """Mueve la carpeta de un personaje. En Windows no se puede mientras alguien tenga abierto uno de sus archivos (antivirus, indexador, el explorador):
    se reintenta y, si sigue, primero se copia entera y después se borra lo que se deje."""
    error: OSError | None = None
    for wait in waits:
        time.sleep(wait)
        try:
            os.rename(src, dst)
            return
        except OSError as e:
            error = e
            gc.collect()                                       # suelta lo que solo esperaba a que pase el recolector
    try:
        busy = ", ".join(_busy_files(src)) or "ningún archivo a la vista"
    except Exception as e:   # noqa: BLE001 — es solo para el aviso: nunca puede frenar el borrado
        busy = f"no se pudo averiguar: {e}"
    logging.getLogger("kernel").warning("plan B al borrar: no se pudo mover %s (%s; en uso: %s); se copia a las copias de seguridad", src.name, error, busy)
    shutil.copytree(src, dst)                                  # la copia entera ANTES de borrar nada
    (src / "character.json").unlink(missing_ok=True)           # sin su ficha ya no aparece en la lista
    shutil.rmtree(src, ignore_errors=True)


class Library:
    def __init__(self, root: Path | None = None):
        self.root = Path(root) if root else paths.sub("characters")
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._stores: dict[str, Store] = {}

    def close(self):
        with self._lock:
            for store in self._stores.values():
                store.close()
            self._stores.clear()

    # ---------------------------------------------------------------- fichas
    def dir(self, cid: str) -> Path:
        if not isinstance(cid, str) or not ID_RX.match(cid):
            raise CharacterError("identificador de personaje inválido")
        return self.root / cid

    def get(self, cid: str) -> dict:
        f = self.dir(cid) / "character.json"
        if not f.exists():
            raise CharacterError(f"no existe el personaje {cid}")
        return jsonio.read_json(f)

    def _write(self, meta: dict):
        meta["updated"] = _now()
        jsonio.write_json(self.dir(meta["id"]) / "character.json", meta)

    def modify(self, cid: str, fn):
        with self._lock:
            meta = self.get(cid)
            fn(meta)
            self._write(meta)
            return meta

    @staticmethod
    def _clean_name(name) -> str:
        name = " ".join(str(name or "").split())
        if not name or len(name) > 60:
            raise CharacterError("poné un nombre de hasta 60 caracteres")
        return name

    def create(self, name: str, kind: str = "auto", type_: str = "auto", brief: str = "", source: str = "") -> dict:
        name = self._clean_name(name)
        if kind not in KINDS:
            raise CharacterError("el tipo de ficha es auto, character (personaje) o environment (escenario)")
        if type_ not in TYPES:
            raise CharacterError("el tipo de dibujo es auto, 2d, 3d2d o 3d")
        cid = ("e_" if kind == "environment" else "c_") + secrets.token_hex(4)
        meta = {"schema_version": SCHEMA_VERSION, "id": cid, "name": name, "kind": kind, "type": type_, "brief": str(brief or "")[:4000],
                "source": str(source or "")[:200], "created": _now(), "main": None, "refs": {}, "learned": {}, "runs": []}
        self.dir(cid).mkdir(parents=True)
        with self._lock:
            self._write(meta)
        return meta

    def update(self, cid: str, **patch) -> dict:
        def apply(meta):
            for k, v in patch.items():
                if k == "name":
                    meta[k] = self._clean_name(v)
                elif k == "kind":
                    if v not in KINDS:
                        raise CharacterError("tipo de ficha desconocido")
                    meta[k] = v
                elif k == "type":
                    if v not in TYPES:
                        raise CharacterError("el tipo de dibujo es auto, 2d, 3d2d o 3d")
                    meta[k] = v
                elif k in ("brief", "source"):
                    meta[k] = str(v or "")[:4000]
                elif k == "main":
                    if v is not None:
                        self.refs(cid).get(int(v))
                    meta[k] = None if v is None else int(v)
                else:
                    raise CharacterError(f"campo desconocido: {k}")

        return self.modify(cid, apply)

    def headers(self) -> list[dict]:
        out = []
        for d in self.root.iterdir():
            f = d / "character.json"
            if not (d.is_dir() and ID_RX.match(d.name) and f.exists()):
                continue
            try:
                m = jsonio.read_json(f)
                out.append(self.header(m))
            except (ValueError, KeyError, OSError):
                out.append({"id": d.name, "name": d.name, "broken": True, "updated": "", "n_refs": 0, "n_runs": 0, "kind": "character",
                            "type": "auto", "cover": None})
        return sorted(out, key=lambda h: h.get("updated", ""), reverse=True)

    def header(self, meta: dict) -> dict:
        store = self.refs(meta["id"])
        items = [it for it in store.items() if it.has_pixels]
        cover = meta.get("main") or (items[0].seq if items else None)
        last = meta["runs"][-1] if meta.get("runs") else None
        return {"id": meta["id"], "name": meta["name"], "kind": meta["kind"], "type": meta["type"], "created": meta["created"],
                "updated": meta.get("updated", meta["created"]), "n_refs": len(items), "n_runs": len(meta.get("runs", [])),
                "cover": cover, "last_run": last, "trained_refs": len(meta.get("learned", {}).get("refs", []))}

    def delete(self, cid: str) -> bool:
        """Saca el personaje de la lista y deja la carpeta entera en las copias de seguridad."""
        d = self.dir(cid)
        with self._lock:
            if not d.exists():
                return False
            store = self._stores.pop(cid, None)
            if store is not None:          # ojo: un Store sin imágenes vale «falso» (tiene __len__) y hay que cerrarlo igual
                store.close()
            dst = paths.sub("backups") / "personajes-borrados"
            dst.mkdir(parents=True, exist_ok=True)
            _move_folder(d, dst / f"{cid}-{time.strftime('%Y%m%d-%H%M%S')}")
        return True

    # ---------------------------------------------------------------- imágenes
    def refs(self, cid: str) -> Store:
        d = self.dir(cid)
        with self._lock:                   # la comprobación va adentro: si no, un pedido simultáneo podía recrear la carpeta recién borrada
            if not d.exists():
                raise CharacterError(f"no existe el personaje {cid}")
            if cid not in self._stores:
                self._stores[cid] = Store("refs", root=d)
            return self._stores[cid]

    def add_image(self, cid: str, src, *, filename: str = "", origin: str = "user", license: str = "propia") -> dict:
        meta = self.get(cid)
        store = self.refs(cid)
        if len(store) >= MAX_REFS:
            raise CharacterError(f"este personaje ya tiene {MAX_REFS} imágenes")
        try:
            item, new = store.add(src, origin=origin, license=license, note=str(filename or "")[:200])
        except ImageError as e:
            raise CharacterError(str(e)) from None
        if new:
            with self._lock:
                self._write(self.get(cid))
        return {"seq": item.seq, "new": new, "width": item.width, "height": item.height, "count": len(store), "name": meta["name"]}

    def remove_image(self, cid: str, seq: int):
        store = self.refs(cid)
        try:
            path = store.path(seq)
        except (KeyError, ValueError):
            raise CharacterError("esa imagen no existe") from None
        dst = paths.sub("backups") / "personajes-borrados" / cid
        dst.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, dst / f"imagen-{int(seq):06d}-{time.strftime('%Y%m%d-%H%M%S')}.png")
        store.remove(seq)
        shutil.rmtree(self.dir(cid) / "cache" / str(int(seq)), ignore_errors=True)

        def apply(meta):
            meta["refs"].pop(str(int(seq)), None)
            if meta.get("main") == int(seq):
                meta["main"] = None
            poses = meta.get("learned", {}).get("poses", [])
            meta.get("learned", {})["poses"] = [p for p in poses if p.get("seq") != int(seq)]
            meta.get("learned", {})["refs"] = [r for r in meta.get("learned", {}).get("refs", []) if r != int(seq)]

        self.modify(cid, apply)

    def ref_path(self, cid: str, seq: int) -> Path:
        try:
            return self.refs(cid).path(seq)
        except (KeyError, ValueError):
            raise CharacterError("esa imagen no existe") from None

    def work_image(self, cid: str, seq: int, max_side: int):
        """(rgb float32, alpha float32) de la imagen a tamaño de trabajo."""
        rgb, a = self.refs(cid).load(int(seq))
        h, w = a.shape
        if max(h, w) > max_side:
            k = max_side / max(h, w)
            size = (max(1, round(w * k)), max(1, round(h * k)))
            im = Image.fromarray((np.dstack([rgb, a]) * 255 + 0.5).astype(np.uint8), "RGBA").resize(size, Image.LANCZOS)
            arr = np.asarray(im, np.float32) / 255.0
            rgb, a = arr[..., :3], arr[..., 3]
        return rgb.astype(np.float32), a.astype(np.float32)

    # ---------------------------------------------------------------- correcciones de la persona
    def set_overrides(self, cid: str, seq: int, *, view=None, joints=None, mask_add: bytes | None = None, mask_remove: bytes | None = None,
                      reset: bool = False) -> dict:
        self.ref_path(cid, seq)
        cdir = self.dir(cid) / "corrections"

        def apply(meta):
            o = meta["refs"].setdefault(str(int(seq)), {})
            if reset:
                o.clear()
                for kind in ("add", "remove"):
                    (cdir / f"{int(seq)}_{kind}.png").unlink(missing_ok=True)
            if view is not None:
                if view not in VIEWS:
                    raise CharacterError("la vista es auto, front, side o back")
                o["view"] = view
            if joints is not None:
                clean = {}
                for name, p in dict(joints).items():
                    if name not in rig.JOINTS or not (isinstance(p, (list, tuple)) and len(p) == 2):
                        raise CharacterError(f"punto desconocido: {name}")
                    x, y = float(p[0]), float(p[1])
                    if not (-0.1 <= x <= 1.1 and -0.1 <= y <= 1.1):
                        raise CharacterError("los puntos van en fracciones de la imagen (0 a 1)")
                    clean[name] = [round(x, 5), round(y, 5)]
                o.setdefault("joints", {}).update(clean)
            for kind, data in (("add", mask_add), ("remove", mask_remove)):
                if data:
                    cdir.mkdir(exist_ok=True)
                    new = _paint_mask(data)
                    path = cdir / f"{int(seq)}_{kind}.png"
                    if path.exists():
                        old = np.asarray(Image.open(path).convert("L").resize(new.size), np.uint8)
                        new = Image.fromarray(np.maximum(old, np.asarray(new)))
                    new.save(path)
                    other = cdir / f"{int(seq)}_{'remove' if kind == 'add' else 'add'}.png"
                    if other.exists():                               # lo último que se pinta manda
                        arr = np.asarray(Image.open(other).convert("L").resize(new.size), np.uint8).copy()
                        arr[np.asarray(new) > 127] = 0
                        Image.fromarray(arr).save(other)
            o["rev"] = o.get("rev", 0) + 1

        return self.modify(cid, apply)["refs"][str(int(seq))]

    def _mask_overrides(self, cid, seq, shape):
        out = []
        for kind in ("add", "remove"):
            f = self.dir(cid) / "corrections" / f"{int(seq)}_{kind}.png"
            out.append(np.asarray(Image.open(f).convert("L").resize((shape[1], shape[0]), Image.BILINEAR), np.float32) / 255.0 if f.exists() else None)
        return out

    # ---------------------------------------------------------------- análisis
    def analysis(self, cid: str, seq: int, max_side: int = 1024, *, check=None, force: bool = False) -> Analysis:
        meta = self.get(cid)
        o = meta["refs"].get(str(int(seq)), {})
        key = {"v": ANALYSIS_VERSION, "side": int(max_side), "rev": o.get("rev", 0)}
        folder = self.dir(cid) / "cache" / str(int(seq))
        rgb, alpha = self.work_image(cid, seq, max_side)
        info = folder / "analysis.json"
        if not force and info.exists():
            try:
                data = jsonio.read_json(info)
                if data["key"] == key:
                    mask = np.asarray(Image.open(folder / "mask.png"), np.float32) / 255.0
                    pup = puppet_mod.Puppet.load(folder / "puppet")
                    return Analysis(int(seq), rgb, alpha, mask, data["cut"], data["joints"], data["joints_source"], pup, data["face"],
                                    data["view"], data["score"], data["cut"].get("warnings", []), data.get("net_face", {}))
            except (ValueError, KeyError, OSError):
                pass                                    # análisis roto o de otra versión: se rehace
        has_alpha = float(alpha.min()) < 0.99
        cut = cutout_mod.cutout(rgb, alpha if has_alpha else None, check=check)
        mask = cut.mask
        add, rem = self._mask_overrides(cid, seq, mask.shape)
        if add is not None or rem is not None:
            mask = cutout_mod.apply_corrections(mask, add, rem)
        if (mask > 0.5).sum() < 200:
            raise CharacterError(f"en la imagen {seq} no encuentro un protagonista: corregí la silueta con el pincel o cambiá la ficha a escenario")
        det = rig.detect(rgb, mask, check=check)
        h, w = mask.shape
        joints = det["joints"]
        source = det["source"]
        for name, (x, y) in o.get("joints", {}).items():
            joints[name] = [round(x * w, 2), round(y * h, 2)]
            source[name] = "vos"
        pup = puppet_mod.build(rgb, mask, joints, det["face"])
        feats = face_mod.detect(pup)
        view = o.get("view") if o.get("view") not in (None, "auto") else guess_view(feats, det["face"])
        cut_info = {"method": cut.method, "confidence": round(float(cut.confidence), 3), "kind": classify(cut, mask, det.get("net"), joints),
                    "bg_uniformity": round(float(cut.bg_uniformity), 3), "net": det.get("net"), "warnings": list(cut.warnings)}
        score = _score(cut_info, mask, joints, view)
        folder.mkdir(parents=True, exist_ok=True)
        Image.fromarray((np.clip(mask, 0, 1) * 255 + 0.5).astype(np.uint8)).save(folder / "mask.png")
        shutil.rmtree(folder / "puppet", ignore_errors=True)
        pup.save(folder / "puppet")
        jsonio.write_json(info, {"key": key, "cut": cut_info, "joints": joints, "joints_source": source, "face": feats, "view": view,
                                 "score": score, "net_face": det["face"]})
        return Analysis(int(seq), rgb, alpha, mask, cut_info, joints, source, pup, feats, view, score, cut_info["warnings"], det["face"])

    # ---------------------------------------------------------------- entrenamientos
    def new_run(self, cid: str) -> tuple[str, Path]:
        self.get(cid)
        base = "r_" + time.strftime("%Y%m%d_%H%M%S") + "_"
        for _ in range(32):                                  # el sufijo son 16 bits al azar: dos corridas del mismo segundo chocan 1 de cada 65 536 veces
            rid = base + secrets.token_hex(2)
            folder = self.dir(cid) / "runs" / rid
            try:
                folder.mkdir(parents=True)
            except FileExistsError:
                continue
            return rid, folder
        raise CharacterError("no se pudo crear la carpeta del entrenamiento")

    def run_dir(self, cid: str, rid: str) -> Path:
        if not isinstance(rid, str) or not ID_RX.match(rid):
            raise CharacterError("identificador de entrenamiento inválido")
        d = self.dir(cid) / "runs" / rid
        if not (d / "run.json").exists():
            raise CharacterError("ese entrenamiento no existe")
        return d

    def run(self, cid: str, rid: str) -> dict:
        return jsonio.read_json(self.run_dir(cid, rid) / "run.json")

    def run_file(self, cid: str, rid: str, rel: str) -> Path:
        base = self.run_dir(cid, rid).resolve()
        p = (base / rel).resolve()
        if base not in p.parents or not p.is_file():
            raise CharacterError("archivo inexistente")
        return p


def _paint_mask(data: bytes) -> Image.Image:
    """PNG pintado por la persona (cualquier color sobre transparente, o blanco sobre negro) -> máscara L."""
    try:
        im = Image.open(io.BytesIO(data))
        im.load()
    except (OSError, ValueError, Image.DecompressionBombError) as e:
        raise CharacterError(f"la corrección no es una imagen válida: {e}") from None
    if im.width * im.height > 16_000_000:
        raise CharacterError("la corrección es demasiado grande")
    if "A" in im.getbands() and np.asarray(im.getchannel("A")).min() < 250:
        return im.getchannel("A").point(lambda v: 255 if v > 40 else 0)
    return im.convert("L").point(lambda v: 255 if v > 127 else 0)
