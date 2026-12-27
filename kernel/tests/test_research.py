"""Investigación en línea: cliente cortés, mecánicas, Roblox, imágenes/video en memoria, fuentes abiertas y wikis.
Todo con red falsa (transporte inyectado): las pruebas no salen a internet. Cada comprobación lleva un control que SÍ debe fallar/cambiar."""
import io
import json
import os
import shutil
import struct
import subprocess
import tempfile
import uuid
import zlib

import numpy as np
import pytest
from PIL import Image

from kernel_ai.research import images, mechanics, roblox, sources, wiki
from kernel_ai.research.http import UA, FetchError, Polite, is_internal_host


# ------------------------------------------------------------------------------------------------ red falsa
class Clock:
    def __init__(self):
        self.t = 0.0
        self.sleeps = []

    def now(self):
        return self.t

    def sleep(self, s):
        self.sleeps.append(s)
        self.t += s


class Net:
    """routes: {prefijo_de_url: (estado, cabeceras, cuerpo) | función(url)->tupla}. Gana el prefijo más largo; lo demás da 404."""

    def __init__(self, routes=None, clock=None):
        self.routes = routes or {}
        self.calls = []
        self.clock = clock

    def __call__(self, url, headers, timeout, max_bytes):
        self.calls.append((url, dict(headers), self.clock.now() if self.clock else None))
        for pre in sorted(self.routes, key=len, reverse=True):
            if url.startswith(pre):
                r = self.routes[pre]
                r = r(url) if callable(r) else r
                if isinstance(r, Exception):
                    raise r
                st, hd, body = r
                hd = {k.lower(): v for k, v in hd.items()}
                return st, hd, body[:max_bytes], len(body) > max_bytes
        return 404, {}, b"", False

    def urls(self):
        return [c[0] for c in self.calls]


def client(routes=None, **kw):
    ck = Clock()
    net = Net(routes, ck)
    return Polite(transport=net, sleep=ck.sleep, now=ck.now, **kw), net, ck


def jr(obj, status=200):
    return status, {"Content-Type": "application/json"}, json.dumps(obj).encode()


def png_bytes(w=96, h=72, seed=0):
    r = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w]
    a = np.stack([xx / w, yy / h, np.full((h, w), 0.4)], -1)
    a[(xx - w * 0.5) ** 2 + (yy - h * 0.5) ** 2 < (min(w, h) * 0.3) ** 2] = (0.9, 0.2, 0.1)
    a = np.clip(a + r.normal(0, 0.01, a.shape), 0, 1)
    b = io.BytesIO()
    Image.fromarray((a * 255).astype(np.uint8)).save(b, "PNG")
    return b.getvalue()


def bomb_png(w=30000, h=30000):
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IEND", b"")


# ------------------------------------------------------------------------------------------------ cliente cortés
def test_solo_https_y_hosts_internos_sin_tocar_la_red():
    c, net, _ = client({"https://example.com/": (200, {}, b"ok")})
    with pytest.raises(FetchError) as e:
        c.get("http://example.com/x")
    assert e.value.kind == "scheme"
    for u in ["https://localhost/x", "https://127.0.0.1/", "https://10.1.2.3/", "https://192.168.0.5/a", "https://169.254.169.254/latest/meta-data",
              "https://[::1]/", "https://impresora.local/", "https://metadata.internal/", "https://0.0.0.0/"]:
        with pytest.raises(FetchError) as e:
            c.get(u)
        assert e.value.kind == "internal_host", u
    assert net.calls == []                                                   # ni siquiera se pidió su robots.txt
    assert not is_internal_host("example.com") and is_internal_host("LOCALHOST")
    assert c.get("https://example.com/x").body == b"ok"                      # control: un host público sí pasa
    assert net.calls


def test_robots_casos():
    robots = b"User-agent: *\nDisallow: /privado\n"
    c, net, _ = client({"https://a.test/robots.txt": (200, {}, robots), "https://a.test/": (200, {}, b"hola")})
    assert c.get("https://a.test/publico").body == b"hola"
    with pytest.raises(FetchError) as e:
        c.get("https://a.test/privado/x")
    assert e.value.kind == "robots"
    assert "https://a.test/privado/x" not in net.urls()                      # el pedido bloqueado nunca salió
    assert net.urls().count("https://a.test/robots.txt") == 1                # robots.txt se pide una sola vez por host
    # 404 → sin restricciones; 403/429/500/caída de red → no se puede leer, no se asume permiso
    for st, ok in [(404, True), (410, True), (401, True), (403, False), (429, False), (500, False)]:
        c2, _, _ = client({"https://b.test/robots.txt": (st, {}, b""), "https://b.test/": (200, {}, b"x")})
        if ok:
            assert c2.get("https://b.test/p").body == b"x", st
        else:
            with pytest.raises(FetchError) as e:
                c2.get("https://b.test/p")
            assert e.value.kind == "robots", st
    c3, _, _ = client({"https://b.test/robots.txt": FetchError("network", "caído"), "https://b.test/": (200, {}, b"x")})
    with pytest.raises(FetchError) as e:
        c3.get("https://b.test/p")
    assert e.value.kind == "robots"
    # control negativo: sin respetar robots, lo bloqueado SÍ se pide (la prueba de arriba puede fallar)
    c4, net4, _ = client({"https://a.test/robots.txt": (200, {}, robots), "https://a.test/": (200, {}, b"hola")}, respect_robots=False)
    assert c4.get("https://a.test/privado/x").body == b"hola" and "https://a.test/privado/x" in net4.urls()


def test_pausa_minima_entre_pedidos_al_mismo_host():
    routes = {"https://p.test/": (200, {}, b"x")}
    c, net, _ = client(routes, min_delay=2.0)
    for i in range(4):
        c.get(f"https://p.test/{i}")
    ts = [t for _, _, t in net.calls]
    assert len(ts) == 5                                                      # robots.txt + 4
    assert all(b - a >= 2.0 - 1e-9 for a, b in zip(ts, ts[1:]))
    c0, net0, _ = client(routes, min_delay=0.0)                              # control: sin pausa, los pedidos salen pegados
    for i in range(3):
        c0.get(f"https://p.test/{i}")
    t0 = [t for _, _, t in net0.calls]
    assert any(b - a < 2.0 for a, b in zip(t0, t0[1:]))
    c2, net2, _ = client({"https://q.test/": (200, {}, b"x"), "https://r.test/": (200, {}, b"x")}, min_delay=5.0)   # hosts distintos no se esperan entre sí
    c2.get("https://q.test/a")
    c2.get("https://r.test/a")
    assert max(net2.calls[-1][2], 0) < 5.0 + 1e-9 + 5.0


def test_sin_reintentos_ante_429_403():
    for st, kind in [(429, "rate_limited"), (503, "rate_limited"), (403, "forbidden"), (401, "forbidden"), (404, "not_found"), (500, "http")]:
        c, net, _ = client({"https://e.test/x": (st, {"Retry-After": "7"}, b"no")})
        with pytest.raises(FetchError) as e:
            c.get("https://e.test/x")
        assert e.value.kind == kind and e.value.status == st, st
        assert net.urls().count("https://e.test/x") == 1, "no se reintenta"
        if kind == "rate_limited":
            assert e.value.retry_after == 7.0


def _secuencia(*respuestas):
    it = iter(respuestas)
    return lambda url: next(it)


def test_un_solo_reintento_cortes_cuando_el_servidor_pide_una_espera_corta():
    ok = (200, {"Content-Type": "application/json"}, b"{}")
    for st in (429, 503):
        c, net, ck = client({"https://e.test/x": _secuencia((st, {"Retry-After": "2"}, b"despacio"), ok)})
        r = c.get("https://e.test/x")
        assert r.status == 200 and net.urls().count("https://e.test/x") == 2, st
        assert 2.0 in ck.sleeps, "esperó lo que pidió el servidor"
        xs = [c for c in net.calls if c[0] == "https://e.test/x"]
        assert xs[1][2] - xs[0][2] >= 2.0 - 1e-9, "el segundo pedido salió después de la espera"
    # si vuelve a negarse, se rinde: exactamente dos pedidos y el error dice el motivo
    c, net, ck = client({"https://e.test/x": (429, {"Retry-After": "2"}, b"no")})
    with pytest.raises(FetchError) as e:
        c.get("https://e.test/x")
    assert e.value.kind == "rate_limited" and e.value.retry_after == 2.0 and "una vez" in str(e.value)
    assert net.urls().count("https://e.test/x") == 2, "ni un pedido más"


def test_sin_reintento_si_la_espera_es_larga_no_se_sabe_o_es_un_403_control_negativo():
    for hd, st in [({"Retry-After": "30"}, 429), ({}, 429), ({"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"}, 429), ({"Retry-After": "-3"}, 429), ({"Retry-After": "1"}, 403), ({"Retry-After": "1"}, 401)]:
        c, net, ck = client({"https://e.test/x": (st, hd, b"no")})
        with pytest.raises(FetchError):
            c.get("https://e.test/x")
        assert net.urls().count("https://e.test/x") == 1 and not [x for x in ck.sleeps if x > 1.0], (st, hd)       # (la pausa de cortesía entre pedidos es de 1 s)
    # control del control: con una espera corta SÍ reintenta (si no, las comprobaciones de arriba no probarían nada)
    c, net, ck = client({"https://e.test/x": (429, {"Retry-After": "1"}, b"no")})
    with pytest.raises(FetchError):
        c.get("https://e.test/x")
    assert net.urls().count("https://e.test/x") == 2


def test_tope_de_bytes_y_tipo_de_contenido():
    c, _, _ = client({"https://t.test/g": (200, {"Content-Type": "image/png"}, b"x" * 3000), "https://t.test/h": (200, {"Content-Type": "text/html"}, b"<html>")}, max_bytes=2000)
    with pytest.raises(FetchError) as e:
        c.get("https://t.test/g", accept=("image/*",))
    assert e.value.kind == "too_large"
    with pytest.raises(FetchError) as e:                                        # pedir un tope mayor por llamada no pasa el tope del cliente
        c.get("https://t.test/g", accept=("image/*",), max_bytes=4000)
    assert e.value.kind == "too_large"
    with pytest.raises(FetchError) as e:
        c.get("https://t.test/h", accept=("image/*",))
    assert e.value.kind == "content_type"
    ok, _, _ = client({"https://t.test/s": (200, {"Content-Type": "image/png"}, b"x" * 500)}, max_bytes=2000)
    assert len(ok.get("https://t.test/s", accept=("image/*",)).body) == 500          # control: lo chico y del tipo pedido pasa


def test_cabeceras_genericas_sin_datos_del_usuario():
    c, net, _ = client({"https://h.test/": (200, {"Content-Type": "application/json"}, b"{}")})
    c.get("https://h.test/a", accept=("application/json",))
    for _, hd, _ in net.calls:
        assert set(hd) <= {"User-Agent", "Accept"}                           # sin cookies, sin Authorization, sin Referer
        assert hd["User-Agent"] == UA
    assert "@" not in UA and "claude" not in UA.lower() and "anthropic" not in UA.lower()
    assert [u for u, s in c.log] and all(isinstance(s, int) for _, s in c.log)


# ------------------------------------------------------------------------------------------------ mecánicas
def test_mecanicas_etiquetas_con_evidencia():
    m = mechanics.extract("Pet Simulator 99", "Hatch eggs, collect pets and trade them with friends. Upgrade and rebirth! Use codes for luck boosts.", "Simulation")
    assert {"simulator", "pets_collect"} <= set(m["genre"])
    assert {"hatch_open", "rebirth_prestige", "trade", "upgrade"} <= set(m["loop"])
    assert {"codes", "boosts_luck"} <= set(m["economy"]) and "friends_coop" in m["social"]
    assert m["genre"]["simulator"]["strength"] >= 3                           # está en el nombre y en el género oficial
    assert all(isinstance(w, str) for t in m["loop"].values() for w in t["evidence"])
    assert mechanics.extract("Tycoon de pizzas", "Simulador de restaurante: cocina y atiende clientes.", "")["genre"].keys() >= {"tycoon", "simulator", "cooking_service"}
    assert "tower_defense" in mechanics.extract("Toy TD", "Classic tower defense with waves.", "Strategy")["genre"]
    assert "obby" in mechanics.extract("Mega Obby", "Parkour obstacle course", "")["genre"]
    nada = mechanics.extract("Mi juego", "Bienvenido. Que te diviertas.", "")                   # control negativo: texto neutro no etiqueta nada
    assert all(not nada[f] for f in mechanics.FAMILIES)


def test_agregado_pondera_y_exige_evidencia():
    amb = {"genre": {}, "loop": {"explore": {"evidence": ["map"], "strength": 1}}, "economy": {}, "social": {}, "session": {}}
    esp = {"genre": {}, "loop": {"rebirth_prestige": {"evidence": ["rebirth"], "strength": 1}}, "economy": {}, "social": {}, "session": {}}
    ag = mechanics.aggregate([{"players": 1000, "mechanics": amb}, {"players": 1000, "mechanics": esp}])
    tags = {x["tag"] for x in ag["patterns"].get("loop", [])}
    assert "rebirth_prestige" in tags and "explore" not in tags                # una mención suelta de una palabra ambigua no cuenta; una específica sí
    fuerte = {**amb, "loop": {"explore": {"evidence": ["map", "explor"], "strength": 2}}}
    assert "explore" in {x["tag"] for x in mechanics.aggregate([{"players": 10, "mechanics": fuerte}])["patterns"]["loop"]}
    a = {"genre": {"obby": {"evidence": ["obby"], "strength": 5}}, "loop": {}, "economy": {}, "social": {}, "session": {}}
    b = {"genre": {"tycoon": {"evidence": ["tycoon"], "strength": 5}}, "loop": {}, "economy": {}, "social": {}, "session": {}}
    sh = {x["tag"]: x["share"] for x in mechanics.aggregate([{"players": 1_000_000, "mechanics": a}, {"players": 100, "mechanics": b}])["patterns"]["genre"]}
    assert sh["obby"] > sh["tycoon"]                                           # más jugadores, más peso


# ------------------------------------------------------------------------------------------------ Roblox (red falsa)
def explore_payload():
    g = lambda u, n, pc, up, dn, **k: {"universeId": u, "rootPlaceId": u + 1, "name": n, "playerCount": pc, "totalUpVotes": up, "totalDownVotes": dn, "genreL1": k.get("genre", ""), **k}   # noqa: E731
    return {"sorts": [
        {"sortId": "top-playing-now", "games": [g(1, "Pet Simulator X", 5000, 900, 100, genre="Simulation"), g(2, "Mega Obby", 800, 50, 10), g(9, "Anuncio", 99999, 1, 1, isSponsored=True)]},
        {"sortId": "top-trending", "games": [g(1, "Pet Simulator X", 5200, 900, 100), g(3, "Tower Defense Z", 1200, 700, 300, genre="Strategy")]},
        {"sortId": "fun-with-friends", "games": [g(4, "No pedido", 77777, 1, 1)]},                       # un listado que no se pidió
    ]}


def details_payload(ids):
    d = {1: "Hatch eggs and collect pets. Upgrade and rebirth. Codes!", 2: "Parkour obstacle course.", 3: "Classic tower defense with waves."}
    return {"data": [{"id": i, "description": d.get(i, ""), "genre_l1": "", "maxPlayers": 20, "visits": 10 ** 6, "favoritedCount": 1000, "playing": 1, "created": "2020-01-01", "updated": "2026-01-01"} for i in ids]}


def roblox_routes():
    def det(url):
        ids = [int(x) for x in url.split("universeIds=")[1].split("&")[0].split(",")]
        return jr(details_payload(ids))
    return {"https://apis.roblox.com/explore-api/v1/get-sorts": jr(explore_payload()), "https://games.roblox.com/v1/games": det,
            "https://thumbnails.roblox.com/v1/games/icons": jr({"data": [{"targetId": 1, "state": "Completed", "imageUrl": "https://tr.rbxcdn.com/a/256/256/Image/Png/noFilter"},
                                                                          {"targetId": 2, "state": "Blocked", "imageUrl": None}]}),
            "https://tr.rbxcdn.com/a/": (200, {"Content-Type": "image/png"}, png_bytes(64, 64))}


def test_roblox_listados_sin_repetidos_ni_anuncios():
    c, net, _ = client(roblox_routes())
    games = roblox.top_games(c, n=10)
    assert [g["universe_id"] for g in games] == [1, 3, 2]                      # por jugadores; sin anuncios (9) ni listados no pedidos (4); el 1 aparece una sola vez
    g1 = games[0]
    assert g1["players"] == 5200 and g1["sorts"] == ["top-playing-now", "top-trending"] and g1["likes_ratio"] == 0.9
    assert games[2]["likes_ratio"] is None                                     # <100 votos: no se estima
    sid = net.urls()[1].split("sessionId=")[1]
    assert str(uuid.UUID(sid)) == sid                                          # el identificador de sesión es un uuid aleatorio, sin datos del usuario


def test_roblox_fichas_se_detienen_ante_429():
    ok, _, _ = client(roblox_routes())
    assert len(roblox.game_details(ok, [1, 2, 3], batch=2)) == 3
    r = roblox_routes()
    state = {"n": 0}

    def limited(url):
        state["n"] += 1
        return jr(details_payload([1, 2]) if state["n"] == 1 else {}, 200 if state["n"] == 1 else 429)
    r["https://games.roblox.com/v1/games"] = limited
    c, net, _ = client(r)
    got = roblox.game_details(c, [1, 2, 3, 4, 5, 6], batch=2)
    assert set(got) == {1, 2}                                                  # lo leído antes del límite se conserva
    assert state["n"] == 2                                                     # y tras el 429 no se insiste con los lotes siguientes


def test_roblox_investigacion_completa():
    c, net, _ = client(roblox_routes())
    rep = roblox.research(c, n=5, icons=2)
    assert rep["n"] == 3 and rep["kind"] == "estimated" and rep["limits"]
    by = {g["name"]: g for g in rep["games"]}
    assert "pets_collect" in by["Pet Simulator X"]["mechanics"]["genre"] and "rebirth_prestige" in by["Pet Simulator X"]["mechanics"]["loop"]
    assert "obby" in by["Mega Obby"]["mechanics"]["genre"] and "tower_defense" in by["Tower Defense Z"]["mechanics"]["genre"]
    tags = {x["tag"] for x in rep["aggregate"]["patterns"]["genre"]}
    assert {"pets_collect", "obby", "tower_defense"} <= tags
    assert "description" not in json.dumps(rep).lower().replace("has_description", "")          # no se guardan las descripciones ajenas
    assert len(rep["icons_visual"]) == 1 and rep["icons_visual"][0]["stored"] is False        # solo el ícono «Completed»; analizado en memoria


# ------------------------------------------------------------------------------------------------ imágenes en memoria
def test_analisis_de_imagen_solo_rasgos_derivados():
    data = png_bytes(96, 72)
    r = images.analyze_bytes(data, source={"origin": "test"})
    f = r["features"]
    assert r["stored"] is False and r["bytes"] == len(data) and r["source"] == {"origin": "test"}
    assert f["size"] == [96, 72] and len(f["palette"]) >= 2 and f["style_guess"]["label"]
    txt = json.dumps(r)
    assert len(txt) < 14000 and "imgs" not in txt and "pixels" not in txt
    assert images.analyze_bytes(data)["features"]["content_sha256"] == f["content_sha256"]                       # determinista
    assert images.analyze_bytes(png_bytes(96, 72, seed=5), max_side=64)["features"]["content_sha256"] != f["content_sha256"]   # control: otra imagen, otra huella
    assert "description" in images.analyze_bytes(data, full=True)


def test_imagen_por_url_rechaza_html_bombas_y_basura():
    c, net, _ = client({"https://i.test/ok.png": (200, {"Content-Type": "image/png"}, png_bytes()), "https://i.test/pag": (200, {"Content-Type": "text/html"}, b"<html>hola</html>"),
                        "https://i.test/bomba.png": (200, {"Content-Type": "image/png"}, bomb_png()), "https://i.test/rota.png": (200, {"Content-Type": "image/png"}, b"no soy una imagen"),
                        "https://i.test/grande.png": (200, {"Content-Type": "image/png"}, b"x" * 5000)})
    r = images.analyze_image_url(c, "https://i.test/ok.png", source={"license": "CC0"})
    assert r["source"]["url"] == "https://i.test/ok.png" and r["source"]["license"] == "CC0" and r["source"]["content_type"] == "image/png"
    for u in ("pag", "bomba.png", "rota.png"):
        with pytest.raises(FetchError) as e:
            images.analyze_image_url(c, f"https://i.test/{u}")
        assert e.value.kind == "content_type", u
    with pytest.raises(FetchError) as e:
        images.analyze_image_url(c, "https://i.test/grande.png", max_bytes=1000)
    assert e.value.kind == "too_large"


def _hay_ffmpeg():
    return shutil.which("ffmpeg") and shutil.which("ffprobe")


def _make_video(path, src="testsrc2=size=160x90:rate=10", secs=1.5):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", src, "-t", str(secs), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path)], check=True)
    return path.read_bytes()


@pytest.mark.skipif(not _hay_ffmpeg(), reason="requiere ffmpeg/ffprobe")
def test_video_en_memoria_con_control_de_estatico(tmp_path):
    mov = _make_video(tmp_path / "mov.mp4")
    est = _make_video(tmp_path / "est.mp4", src="color=c=0x336699:size=160x90:rate=10")
    vacio, cwd = tmp_path / "vacio_tmp", tmp_path / "vacio_cwd"
    vacio.mkdir()
    cwd.mkdir()
    old, old_cwd, old_td = os.environ.get("TMPDIR"), os.getcwd(), tempfile.tempdir
    os.environ["TMPDIR"] = str(vacio)
    tempfile.tempdir = str(vacio)
    os.chdir(cwd)
    try:
        a = images.analyze_video_bytes(mov, n_frames=4, side=128, source={"origin": "test"})
        b = images.analyze_video_bytes(est, n_frames=4, side=128)
        assert os.listdir(vacio) == [] and os.listdir(cwd) == []              # ni temporales ni archivos en el directorio de trabajo
    finally:
        os.chdir(old_cwd)
        tempfile.tempdir = old_td
        (os.environ.__setitem__("TMPDIR", old) if old is not None else os.environ.pop("TMPDIR", None))
    assert a["video"]["frames_analyzed"] == 4 and a["video"]["width"] == 160 and abs(a["video"]["duration_s"] - 1.5) < 0.2 and a["stored"] is False
    assert len(a["frames"]) == 4 and len(a["temporal"]["frame_diff"]) == 3
    assert min(a["temporal"]["frame_diff"]) > 0.02                             # la carta de ajuste se mueve
    assert max(b["temporal"]["frame_diff"]) < 0.01                             # control: un fondo liso no cambia
    with pytest.raises(FetchError) as e:
        images.analyze_video_bytes(b"esto no es un video", n_frames=3)
    assert e.value.kind == "content_type"


# ------------------------------------------------------------------------------------------------ fuentes abiertas y wikis
CMA = {"data": [{"id": 1, "title": "Vale", "creators": [{"description": "Robert S. Duncanson (American, 1821-1872)"}], "url": "https://clevelandart.org/art/2014.12", "share_license_status": "CC0",
                 "creation_date": "1867", "images": {"web": {"url": "https://openaccess-cdn.clevelandart.org/2014.12/web.jpg", "width": 900, "height": 700}}},
                {"id": 2, "title": "Con derechos", "creators": [], "url": "x", "share_license_status": "Copyrighted", "images": {"web": {"url": "https://cdn.test/c.jpg"}}},
                {"id": 3, "title": "Sin imagen", "creators": [], "url": "y", "share_license_status": "CC0", "images": {}}]}
AIC = {"config": {"iiif_url": "https://www.artic.edu/iiif/2"}, "data": [{"id": 7, "title": "Noche", "artist_title": "Van Gogh", "image_id": "abc-123", "is_public_domain": True, "date_display": "1889",
                                                                           "thumbnail": {"width": 800, "height": 600}}, {"id": 8, "title": "Privada", "artist_title": "X", "image_id": "zzz", "is_public_domain": False}]}
OV = {"results": [{"title": "Lago", "creator": "Ana", "license": "cc0", "license_url": "https://creativecommons.org/publicdomain/zero/1.0/", "url": "https://img.test/a.jpg",
                   "thumbnail": "https://api.openverse.org/v1/images/x/thumb/", "foreign_landing_url": "https://img.test/a", "width": 800, "height": 600},
                  {"title": "NC", "creator": "Bo", "license": "by-nc", "url": "https://img.test/b.jpg"}]}
WM = {"query": {"pages": [{"title": "File:Cuadro.jpg", "imageinfo": [{"thumburl": "https://upload.wikimedia.org/t/Cuadro.jpg", "url": "https://upload.wikimedia.org/o/Cuadro.jpg", "width": 2000, "height": 1500,
                                                                   "descriptionurl": "https://commons.wikimedia.org/wiki/File:Cuadro.jpg",
                                                                   "extmetadata": {"LicenseShortName": {"value": "Public domain"}, "Artist": {"value": "<a href='x'>Pintora   Y</a>"},
                                                                                   "LicenseUrl": {"value": "https://creativecommons.org/publicdomain/mark/1.0/"}}}]}]}}


def test_fuentes_normalizan_y_filtran_licencias():
    c, _, _ = client({"https://openaccess-api.clevelandart.org/": jr(CMA), "https://api.artic.edu/": jr(AIC), "https://api.openverse.org/": jr(OV), "https://commons.wikimedia.org/": jr(WM)})
    cl = sources.cleveland(c, "landscape")
    assert [x.title for x in cl] == ["Vale"] and cl[0].license == "CC0" and "Duncanson" in cl[0].creator and cl[0].image_url.endswith("web.jpg")     # sin derechos / sin imagen: fuera
    ar = sources.artic(c, "night")
    assert len(ar) == 1 and ar[0].image_url == "https://www.artic.edu/iiif/2/abc-123/full/843,/0/default.jpg" and ar[0].page_url.endswith("/artworks/7")
    ov = sources.openverse(c, "lake")
    assert len(ov) == 2 and {x.license for x in ov} == {"CC0", "BY-NC"}
    assert [x.license for x in sources.search(c, "x", sources=("openverse",), public_domain_only=True)[0]] == ["CC0"]          # BY-NC no es abierta
    assert sources.search(c, "x", sources=("openverse",), public_domain_only=False)[0][0].license == "CC0"
    wm = sources.wikimedia(c, "painting")
    assert wm[0].title == "Cuadro.jpg" and wm[0].creator == "Pintora Y" and wm[0].license == "Public domain" and sources.is_open(wm[0], public_domain_only=True)
    assert "image_url" not in cl[0].provenance() and cl[0].provenance()["origin"] == "cleveland"


def test_las_medidas_siempre_son_enteros_aunque_la_api_las_mande_como_texto():
    """Cleveland devuelve «width»/«height» como texto en la API real: un filtro «ancho ≥ 500» explotaba con TypeError. Control: un texto que no es número queda en None."""
    cma = json.loads(json.dumps(CMA))
    cma["data"][0]["images"]["web"].update(width="900", height="700")
    cma["data"].append({"id": 4, "title": "Raro", "creators": [], "url": "z", "share_license_status": "CC0", "images": {"web": {"url": "https://cdn.test/r.jpg", "width": "n/d", "height": ""}}})
    c, _, _ = client({"https://openaccess-api.clevelandart.org/": jr(cma)})
    cl = sources.cleveland(c, "landscape")
    assert (cl[0].width, cl[0].height) == (900, 700) and all(isinstance(x, int) for x in (cl[0].width, cl[0].height))
    assert (cl[1].width, cl[1].height) == (None, None)
    assert [sources._num(v) for v in (None, "", "12.0", 7, -3, "abc", 0)] == [None, None, 12, 7, None, None, None]


def test_una_fuente_caida_no_tumba_a_las_demas():
    c, net, _ = client({"https://openaccess-api.clevelandart.org/": jr(CMA), "https://api.artic.edu/": (429, {"Retry-After": "30"}, b""), "https://api.artic.edu/robots.txt": (404, {}, b""),
                        "https://commons.wikimedia.org/": (403, {}, b""), "https://commons.wikimedia.org/robots.txt": (404, {}, b"")})
    cands, errs = sources.search(c, "landscape", sources=("cleveland", "artic", "wikimedia"))
    assert [x.source for x in cands] == ["cleveland"]
    assert errs["artic"].startswith("rate_limited") and errs["wikimedia"].startswith("forbidden") and "cleveland" not in errs
    assert sum(1 for u in net.urls() if u.startswith("https://api.artic.edu/api")) == 1                 # sin reintentos
    many = [sources.Candidate("s", f"t{i}", "a", "CC0", "", "", f"u{i}") for i in range(10)]
    assert sources.pick(many, 3).title == sources.pick(many, 3).title and len({sources.pick(many, s).title for s in range(12)}) >= 3
    assert sources.pick([], 1) is None


def test_wikis_mecanicas_en_memoria():
    mw = {"query": {"pages": [{"title": "Adopt Me", "extract": "Players hatch eggs and raise pets, trade with friends and decorate houses. Roleplay game."}]}}
    wp = {"extract": "Plants vs. Zombies is a tower defense video game. Collect sun to plant defenders and defeat zombies in waves."}
    c, net, _ = client({"https://wiki.test/api.php": jr(mw), "https://en.wikipedia.org/api/rest_v1/page/summary/": jr(wp), "https://fandom.test/robots.txt": (403, {}, b"")})
    a = wiki.game_mechanics(c, "Adopt Me", api_url="https://wiki.test/api.php")
    assert a["text_stored"] is False and a["chars_read"] > 40 and {"pets_collect", "roleplay"} <= set(a["mechanics"]["genre"]) and "hatch_open" in a["mechanics"]["loop"]
    b = wiki.game_mechanics(c, "Plants vs. Zombies")
    assert "tower_defense" in b["mechanics"]["genre"] and "defend" in b["mechanics"]["loop"]
    assert "Plants_vs._Zombies" in " ".join(net.urls()) or "Plants_vs.%20Zombies" in " ".join(net.urls()) or "Plants" in " ".join(net.urls())
    with pytest.raises(FetchError) as e:                                       # Fandom tras desafío anti-bots: no se lee
        wiki.game_mechanics(c, "Algo", api_url="https://fandom.test/api.php")
    assert e.value.kind == "robots"


@pytest.mark.skipif(not os.environ.get("KERNEL_LIVE"), reason="prueba en vivo: solo con KERNEL_LIVE=1 (sale a internet)")
def test_en_vivo_roblox_listados():
    games = roblox.top_games(Polite(min_delay=1.0), n=10)
    assert len(games) >= 5 and all(g["players"] > 0 for g in games)
