import json
import sqlite3
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageFilter

from conftest import make_scene, make_sprite, upscale
from kernel_ai.core.rng import rng
from kernel_ai.dataset import store as S


def _img(seed, side=64):
    return rng(seed, "img").random((side, side, 3)).astype(np.float32)


@pytest.fixture
def st():
    s = S.Store("t")
    yield s
    s.close()


def test_arrival_numbering_is_sequential_and_stable(st):
    its = [st.add(_img(i), origin="user", license="propia")[0] for i in range(5)]
    assert [i.seq for i in its] == [1, 2, 3, 4, 5] and its[2].label == "imagen 3"
    st.remove(2)
    new, fresh = st.add(_img(99))
    assert fresh and new.seq == 6                                   # no se reutilizan números
    assert [i.seq for i in st.items()] == [1, 3, 4, 5, 6]
    with pytest.raises(KeyError):
        st.get(2)


def test_exact_duplicate_keeps_original_number(st):
    a, fa = st.add(_img(1), note="primera")
    b, fb = st.add(_img(1), note="otra vez")
    assert fa and not fb and b.seq == a.seq and len(st) == 1


def test_persistence_across_reopen_and_files_exist(tmp_path):
    s = S.Store("p")
    it, _ = s.add(make_scene(80), origin="test", url="https://ejemplo.org/x", author="Alguien", license="CC0", tags=["paisaje"])
    s.annotate(it.seq, estilo="óleo", nota_ñ="canción")
    s.close()
    s2 = S.Store("p")
    got = s2.get(it.seq)
    assert got.url == "https://ejemplo.org/x" and got.tags == ["paisaje"] and got.annotations == {"estilo": "óleo", "nota_ñ": "canción"}
    rgb, a = s2.load(it.seq)
    assert rgb.shape == (80, 80, 3) and np.abs(rgb - make_scene(80)).max() < 0.01
    assert s2.path(it.seq).exists()
    s2.close()


def test_features_only_items_store_no_pixels(st):
    it = st.add_features_only({"palette": ["#112233"], "style": "pixel_art"}, url="https://x.org/a", license="CC-BY 4.0", author="A")
    assert not it.has_pixels and it.kind == "research" and it.features["style"] == "pixel_art"
    with pytest.raises(ValueError):
        st.path(it.seq)
    assert not list((st.dir / "images").iterdir())


def test_near_duplicates_cluster_and_split_is_leak_free(st):
    base = make_scene(96)
    pil = Image.fromarray((base * 255).astype(np.uint8))
    variants = [base, np.asarray(pil.filter(ImageFilter.GaussianBlur(0.6)), np.float32) / 255, np.asarray(pil.resize((120, 120)).resize((96, 96)), np.float32) / 255]
    for v in variants:
        st.add(v)
    for i in range(30):
        st.add(_img(i + 10, 96))
    dups = st.duplicates()
    assert any(set(g) >= {1, 2, 3} for g in dups)                  # las tres variantes quedaron en el mismo cluster
    info = st.split(seed=3, fractions=(0.6, 0.2, 0.2))
    by_cluster = {}
    for it in st.items():
        by_cluster.setdefault(it.cluster, set()).add(it.split)
    assert all(len(v) == 1 for v in by_cluster.values())          # ningún cluster cruza particiones
    assert sum(info["counts"].values()) == len(st) and info["counts"]["train"] > info["counts"]["val"]
    assert st.split(seed=3, fractions=(0.6, 0.2, 0.2)) == info and [i.split for i in st.items()] == [i.split for i in st.items()]   # determinista


def test_resolve_natural_language_references(st):
    for i in range(4):
        st.add(_img(i + 50))
    assert st.resolve("usá la imagen 3 para el estilo") == 3
    assert st.resolve("Image #2 please") == 2 and st.resolve("la tercera") == 3 and st.resolve("the second one") == 2
    assert st.resolve("la última") == 4 and st.resolve("la imagen 9") is None and st.resolve("nada que ver") is None


def test_license_status_and_manifest_has_no_pixels(st):
    assert S.license_status("CC0 1.0") == "libre" and S.license_status("CC-BY 4.0") == "atribucion"
    assert S.license_status("") == "desconocida" and S.license_status("All rights reserved") == "restringida"
    st.add(_img(1), license="CC0")
    st.add(_img(2), license="© Artista")
    m = st.manifest()
    assert m["licenses"]["libre"] == 1 and m["licenses"]["restringida"] == 1
    json.dumps(m)
    assert "rgb" not in json.dumps(m) and all("path" not in it for it in m["items"])


def test_safe_against_path_traversal_and_bad_input(st, tmp_path):
    with pytest.raises(Exception):
        st.add(b"esto no es una imagen")
    it, _ = st.add(_img(5))
    con = sqlite3.connect(st.dir / "dataset.sqlite")
    con.execute("UPDATE items SET path='../../etc/passwd' WHERE seq=?", (it.seq,))
    con.commit(); con.close()
    with pytest.raises(ValueError):
        st.path(it.seq)


def test_newer_schema_is_refused(tmp_path):
    s = S.Store("n")
    s.close()
    con = sqlite3.connect(S.Store("n").dir / "dataset.sqlite")
    con.execute("UPDATE meta SET value='99' WHERE key='schema_version'")
    con.commit(); con.close()
    with pytest.raises(RuntimeError):
        S.Store("n")
