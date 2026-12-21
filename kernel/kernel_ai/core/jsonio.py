"""JSON atómico, hashes canónicos y bloques de texto pegables (cápsulas de estilo por chat)."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import tempfile
import zlib
from pathlib import Path

import numpy as np


class _Enc(json.JSONEncoder):
    def default(self, o):  # numpy -> tipos nativos
        if isinstance(o, np.integer):
            return int(o)
        if isinstance(o, np.floating):
            return float(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
        if isinstance(o, (set, tuple)):
            return list(o)
        if isinstance(o, Path):
            return str(o)
        return super().default(o)


def dumps(obj, indent=None) -> str:
    return json.dumps(obj, cls=_Enc, ensure_ascii=False, indent=indent, sort_keys=True, allow_nan=False)


def canonical(obj) -> bytes:
    return json.dumps(obj, cls=_Enc, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(obj, n=16) -> str:
    return hashlib.sha256(canonical(obj)).hexdigest()[:n]


def write_json(path, obj, indent=1) -> Path:
    """Escritura atómica: archivo temporal + rename, para no dejar JSON a medias si se corta la luz."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(dumps(obj, indent=indent))
            fh.write("\n")
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
    return path


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


# ---------------------------------------------------------------- bloques de texto pegables
_WRAP = 76


def to_text_block(kind: str, obj, version: int = 1) -> str:
    """Empaqueta un objeto en un bloque de texto que se puede pegar en un chat o en la app.
    Formato: cabecera, líneas base64url (zlib), pie con SHA-256 corto del contenido para detectar cortes o ediciones."""
    raw = canonical(obj)
    body = base64.urlsafe_b64encode(zlib.compress(raw, 9)).decode()
    lines = [body[i:i + _WRAP] for i in range(0, len(body), _WRAP)]
    sha = hashlib.sha256(raw).hexdigest()[:12]
    return "\n".join([f"-----BEGIN KERNEL {kind.upper()} v{version}-----", *lines, f"-----END KERNEL {kind.upper()} sha256:{sha}-----"])


def from_text_block(text: str, kind: str | None = None, max_bytes: int = 64 * 1024 * 1024):
    """Lee un bloque pegado (tolera espacios, comillas de markdown y texto alrededor). Verifica el hash.
    La descompresión está acotada (max_bytes) para que un bloque malicioso no agote la memoria."""
    lines = [ln.strip().strip("`") for ln in text.splitlines()]
    try:
        i = next(k for k, ln in enumerate(lines) if ln.startswith("-----BEGIN KERNEL "))
        j = next(k for k in range(i + 1, len(lines)) if lines[k].startswith("-----END KERNEL "))
    except StopIteration:
        raise ValueError("no encuentro un bloque «-----BEGIN KERNEL …-----» completo (¿se cortó al pegar?)") from None
    head, tail = lines[i], lines[j]
    got_kind = head.split()[2]
    if kind and got_kind.lower() != kind.lower():
        raise ValueError(f"el bloque es de tipo {got_kind}, se esperaba {kind.upper()}")
    body = "".join(lines[i + 1:j])
    try:
        comp = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4))
        d = zlib.decompressobj()
        raw = d.decompress(comp, max_bytes)
        if d.unconsumed_tail or not d.eof:
            raise ValueError("bloque demasiado grande o truncado")
    except (ValueError, zlib.error) as e:
        raise ValueError(f"bloque dañado: {e}") from None
    want = tail.rsplit("sha256:", 1)[-1].strip("- ").strip()
    if hashlib.sha256(raw).hexdigest()[:len(want) or 12] != want:
        raise ValueError("el hash del bloque no coincide: el texto fue modificado o quedó incompleto")
    return json.loads(raw)
