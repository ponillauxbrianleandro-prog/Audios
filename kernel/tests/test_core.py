import json

import numpy as np
import pytest

from kernel_ai import SCHEMA_VERSION
from kernel_ai.core import geom, jsonio, paths, schema
from kernel_ai.core.rng import rng


def test_rng_deterministic_and_independent():
    a, b = rng(7, "x").random(5), rng(7, "x").random(5)
    assert np.array_equal(a, b)
    assert not np.array_equal(a, rng(7, "y").random(5))      # nombres distintos -> flujos independientes
    assert not np.array_equal(a, rng(8, "x").random(5))


def test_text_block_roundtrip_and_tamper_detection():
    obj = {"name": "estilo ñandú", "vals": list(range(200)), "nested": {"a": [1.5, 2.5]}}
    txt = jsonio.to_text_block("style", obj)
    assert txt.startswith("-----BEGIN KERNEL STYLE v1-----") and "sha256:" in txt.splitlines()[-1]
    assert jsonio.from_text_block(txt, "style") == obj
    # tolera texto alrededor y comillas de markdown
    assert jsonio.from_text_block("Acá va:\n```\n" + txt + "\n```\ngracias", "style") == obj
    # corte al pegar
    cut = "\n".join(txt.splitlines()[:-1])
    with pytest.raises(ValueError):
        jsonio.from_text_block(cut)
    # edición de un carácter del cuerpo -> hash o descompresión fallan
    lines = txt.splitlines()
    lines[1] = lines[1][:10] + ("A" if lines[1][10] != "A" else "B") + lines[1][11:]
    with pytest.raises(ValueError):
        jsonio.from_text_block("\n".join(lines))
    # tipo equivocado
    with pytest.raises(ValueError):
        jsonio.from_text_block(txt, "model")


def test_text_block_bounded_decompression():
    bomb = {"z": "0" * 5_000_000}
    txt = jsonio.to_text_block("style", bomb)
    with pytest.raises(ValueError):
        jsonio.from_text_block(txt, max_bytes=100_000)


def test_atomic_write_and_digest(tmp_path):
    p = jsonio.write_json(tmp_path / "a" / "x.json", {"b": 1, "a": np.float32(2.5), "arr": np.arange(3)})
    assert json.loads(p.read_text()) == {"b": 1, "a": 2.5, "arr": [0, 1, 2]}
    assert jsonio.digest({"a": 1, "b": 2}) == jsonio.digest({"b": 2, "a": 1})     # canónico: no depende del orden
    assert not list(p.parent.glob("*.tmp"))


def test_safe_name():
    assert paths.safe_name("../../etc/passwd") == "etc_passwd"
    assert paths.safe_name("   ") == "sin_nombre"
    with pytest.raises(ValueError):
        paths.sub("../fuera")


def test_schema_fresh_install_and_idempotent(kernel_home):
    info = schema.ensure()
    assert info["from"] == 0 and info["to"] == SCHEMA_VERSION
    assert schema.current() == SCHEMA_VERSION
    assert schema.ensure()["backup"] is None            # segunda vez: nada que hacer
    for d in paths.SUBDIRS:
        assert (kernel_home / d).is_dir()


def test_schema_migration_keeps_user_data_and_backs_up(kernel_home, monkeypatch):
    schema.ensure()
    mine = kernel_home / "capsules" / "mi_estilo.json"
    mine.write_text('{"keep": "me"}')
    # simulamos una versión futura del programa con una migración que SOLO agrega
    monkeypatch.setattr(schema, "SCHEMA_VERSION", SCHEMA_VERSION + 1)
    monkeypatch.setitem(schema._MIGRATIONS, SCHEMA_VERSION + 1, lambda home: (home / "capsules" / "nuevo.json").write_text("{}"))
    info = schema.ensure()
    assert info["from"] == SCHEMA_VERSION and info["to"] == SCHEMA_VERSION + 1 and info["backup"]
    assert mine.read_text() == '{"keep": "me"}' and (kernel_home / "capsules" / "nuevo.json").exists()
    assert (kernel_home / "backups").exists() and any((kernel_home / "backups").rglob("mi_estilo.json"))


def test_schema_failed_migration_restores(kernel_home, monkeypatch):
    schema.ensure()
    mine = kernel_home / "datasets" / "datos.txt"
    mine.write_text("importante")

    def boom(home):
        (home / "datasets" / "datos.txt").write_text("CORRUMPIDO")
        raise RuntimeError("falla simulada")
    monkeypatch.setattr(schema, "SCHEMA_VERSION", SCHEMA_VERSION + 1)
    monkeypatch.setitem(schema._MIGRATIONS, SCHEMA_VERSION + 1, boom)
    with pytest.raises(RuntimeError):
        schema.ensure()
    assert mine.read_text() == "importante"             # restaurado desde la copia previa
    assert schema.current() == SCHEMA_VERSION


def test_schema_refuses_newer_data(kernel_home):
    schema.ensure()
    jsonio.write_json(kernel_home / "schema.json", {"schema_version": SCHEMA_VERSION + 5})
    with pytest.raises(RuntimeError):
        schema.ensure()


def test_marching_squares_disc_with_hole():
    n = 80
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    r = np.hypot(xx - 40, yy - 40)
    field = ((r < 30) & (r > 12)).astype(np.float32)
    polys = geom.marching_squares(field, 0.5)
    closed = [np.asarray(p) for p in polys if np.allclose(p[0], p[-1], atol=1e-3)]
    assert len(closed) == 2                              # contorno exterior + agujero
    radii = sorted(float(np.mean(np.hypot(p[:, 0] - 40, p[:, 1] - 40))) for p in closed)
    assert abs(radii[0] - 12) < 0.6 and abs(radii[1] - 30) < 0.6


def test_simplify_and_resample():
    t = np.linspace(0, 1, 400)
    line = np.stack([t * 100, t * 50], 1)
    s = geom.simplify(line, 0.5)
    assert len(s) == 2                                   # una recta se reduce a sus extremos
    rs = geom.resample(line, 10.0)
    assert abs(np.linalg.norm(np.diff(rs, axis=0), axis=1).mean() - 10.0) < 0.5
