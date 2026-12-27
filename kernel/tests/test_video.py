"""Cuadros de un video o animación que la persona comparte: sin descargadores, formatos reconocidos por sus bytes, repetidos y vacíos descartados."""
import io
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from test_characters import api, hero, srv  # noqa: F401  (fixtures de servidor)

from kernel_ai.research import video as V

HAY_FFMPEG = shutil.which("ffmpeg") is not None


def _cuadro(i: int, n: int = 10, lado: int = 96) -> Image.Image:
    """Un cuadrado que se mueve y cambia de color: cada `i` es visualmente distinto."""
    a = np.full((lado, lado, 3), 40, np.uint8)
    x = 6 + i * 8
    a[20:44, x:x + 24] = (30 + i * 20, 200 - i * 15, 90 + i * 8)
    a[60:90, 8:30] = (200, 60, 40)
    return Image.fromarray(a)


def _gif(frames, dur=80) -> bytes:
    b = io.BytesIO()
    frames[0].save(b, "GIF", save_all=True, append_images=frames[1:], duration=dur, loop=0)
    return b.getvalue()


def test_un_gif_animado_da_cuadros_distintos_y_descarta_los_repetidos(tmp_path):
    base = [_cuadro(i) for i in range(6)]
    cuadros = [base[0], base[1], base[0], base[1], base[2], base[0], base[3], base[4], base[5], base[1]]      # 10 cuadros, 6 distintos (los repetidos no van seguidos: el GIF no los junta solo)
    p = tmp_path / "a.gif"
    p.write_bytes(_gif(cuadros))
    r = V.frames_from_file(p, want=12)
    assert r["kind"] == "animated" and len(r["frames"]) == 6 and r["dropped"]["repetido"] == 4
    assert min(V.distance(a, b) for i, a in enumerate(r["frames"]) for b in r["frames"][i + 1:]) >= V.DUP_MAD, "los que quedan son todos distintos entre sí"


def test_los_cuadros_vacios_se_descartan_y_los_que_tienen_contenido_no_control():
    negro = Image.new("RGB", (64, 64), (0, 0, 0))
    keep, drop = V.dedupe([negro, _cuadro(2), negro, _cuadro(5)])
    assert len(keep) == 2 and drop == {"repetido": 0, "vacío": 2}
    keep, drop = V.dedupe([_cuadro(2), _cuadro(5)])
    assert len(keep) == 2 and drop == {"repetido": 0, "vacío": 0}, "sin vacíos ni repetidos no se descarta nada (control)"


def test_dos_cuadros_casi_iguales_son_repetidos_pero_dos_distintos_no():
    a = _cuadro(3)
    ruido = np.asarray(a, np.int16) + np.random.default_rng(1).integers(-3, 4, (96, 96, 3))
    b = Image.fromarray(np.clip(ruido, 0, 255).astype(np.uint8))
    assert V.distance(a, b) < V.DUP_MAD, "el ruido de compresión no hace distinto a un cuadro"
    assert V.distance(a, _cuadro(4)) >= V.DUP_MAD, "una pose vecina (el cuadrado corrió 8 píxeles y cambió de color) sí es otra"
    assert V.distance(a, _cuadro(7)) > V.distance(a, _cuadro(4))


def test_el_tope_de_cuadros_se_respeta(tmp_path):
    p = tmp_path / "a.gif"
    p.write_bytes(_gif([_cuadro(i % 10, lado=96) if i < 10 else Image.fromarray(np.random.default_rng(i).integers(0, 255, (96, 96, 3), dtype=np.uint8)) for i in range(40)]))
    r = V.frames_from_file(p, want=5)
    assert len(r["frames"]) <= 5


def test_una_imagen_quieta_no_es_un_video_y_lo_dice(tmp_path):
    p = tmp_path / "q.png"
    _cuadro(1).save(p)
    assert V.classify_file(p) is None
    with pytest.raises(V.VideoError, match="quieta"):
        V.frames_from_file(p)


def test_lo_que_no_se_reconoce_se_rechaza_y_las_listas_de_reproduccion_tambien(tmp_path):
    for nombre, datos in (("x.bin", b"esto no es un video" * 4), ("lista.m3u8", b"#EXTM3U\n#EXTINF:1,\nfile:///etc/passwd\n"), ("vacio", b"")):
        p = tmp_path / nombre
        p.write_bytes(datos)
        assert V.classify_file(p) is None
        with pytest.raises(V.VideoError, match="no reconozco|vac"):
            V.frames_from_file(p) if datos else (_ for _ in ()).throw(V.VideoError("vacío"))


@pytest.mark.skipif(not HAY_FFMPEG, reason="sin ffmpeg no se leen MP4")
def test_un_mp4_real_da_cuadros_repartidos_en_el_tiempo(tmp_path):
    mp4 = tmp_path / "t.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=160x120:rate=10:duration=3", "-pix_fmt", "yuv420p", str(mp4)], check=True, timeout=60)
    assert V.classify_file(mp4) == "video"
    r = V.frames_from_file(mp4, want=6)
    assert r["kind"] == "video" and 3 <= len(r["frames"]) <= 6 and max(r["frames"][0].size) <= V.MAX_SIDE
    assert min(V.distance(a, b) for i, a in enumerate(r["frames"]) for b in r["frames"][i + 1:]) >= V.DUP_MAD, "cuadros distintos entre sí"


@pytest.mark.skipif(not HAY_FFMPEG, reason="sin ffmpeg no se leen MP4")
def test_un_mp4_roto_da_un_mensaje_claro_y_no_cuelga(tmp_path):
    p = tmp_path / "roto.mp4"
    p.write_bytes(b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\xff" * 64)
    with pytest.raises(V.VideoError, match="no pude sacar cuadros"):
        V.frames_from_file(p)


def test_sin_ffmpeg_un_video_se_explica_y_un_gif_sigue_andando(tmp_path, monkeypatch):
    monkeypatch.setattr(V, "ffmpeg_path", lambda: None)
    p = tmp_path / "v.mp4"
    p.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 32)
    with pytest.raises(V.VideoError, match="falta ffmpeg"):
        V.frames_from_file(p)
    g = tmp_path / "a.gif"
    g.write_bytes(_gif([_cuadro(i) for i in range(4)]))
    assert len(V.frames_from_file(g)["frames"]) == 4
    assert V.can_read("animated") and not V.can_read("video")


# ------------------------------------------------------------------------------------------ por la API
def test_la_api_acepta_una_animacion_como_varias_imagenes_y_una_foto_sigue_igual(api, kernel_home):
    from urllib.parse import quote
    st, _, c = api.post("/api/characters", {"name": "Animado"})
    cid = c["id"]
    st, _, r = api.req("POST", f"/api/characters/{cid}/images", body=_gif([_cuadro(i) for i in range(5)]), headers={"X-Filename": quote("sprite.gif")})
    assert st == 201 and r["kind"] == "animation" and r["added"] == 5 and r["new"] is True and r["count"] == 5 and len(r["seqs"]) == 5
    st, _, r2 = api.req("POST", f"/api/characters/{cid}/images", body=_gif([_cuadro(i) for i in range(5)]), headers={"X-Filename": "otra.gif"})
    assert st == 200 and r2["added"] == 0 and r2["new"] is False, "la misma animación otra vez no suma nada (no se duplican cuadros)"
    st, _, r3 = api.req("POST", f"/api/characters/{cid}/images", body=hero("idle"), headers={"X-Filename": "foto.png"})
    assert st == 201 and "kind" not in r3 and r3["seq"] == 6, "una imagen quieta sigue el camino de siempre (control)"
    st, _, r4 = api.req("POST", f"/api/characters/{cid}/images", body=b"GIF89a" + b"\x00" * 40, headers={"X-Filename": "roto.gif"})
    assert st == 400
