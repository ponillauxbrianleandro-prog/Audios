#!/usr/bin/env python3
"""Prueba de humo de un servidor de Kernel que YA está corriendo y exige la clave, por su API HTTP (es lo que usa la app de Android en el emulador de CI).

    python packaging/smoke_api.py --url http://127.0.0.1:PUERTO --token CLAVE [--only auth] [--json-out RESUMEN.json] [--out-dir CARPETA]

Es el equivalente de `smoke.py` (que maneja el programa por su línea de comandos) pero contra el servidor tal cual lo ve cualquier cliente. Pasos (cada uno dice OK o MAL;
sale con código 0 solo si todos pasan):
  auth   la clave es OBLIGATORIA: sin clave y con una clave equivocada no pasa nada (ni la página, ni la API, ni el cierre); con la clave, sí; un pedido que cambia algo
         sin la cabecera X-Kernel se rechaza; un `Host` que no es local se rechaza; la red local no está abierta. Cada una es un control negativo en sí misma.
  doctor el diagnóstico dice la verdad: lo que la app trae (NumPy, SciPy, Pillow, servidor, pintar, aprender, exportadores) y lo que NO trae (PyTorch, Godot, Rojo).
  trabajo 2 referencias reales (CC0) → se suben, la repetida se reconoce → los 6 modos de estilo se aprenden y repintan (el pixel art con pocos colores, los pictóricos
         con muchos matices) → una pintura nueva → un juego de Godot 2D y uno de Roblox (borradores, sin verificar: acá no está el motor) → el estilo se exporta como texto.
  replica la réplica de punta a punta, como la usa una persona: se sube la imagen de un personaje (la vaquera pixel), se hace su réplica (Resultado 1), el «personaje nuevo» (Resultado 2), las poses
         y animación (la pose cero tiene que repintar idéntica) y el 3D por capas con su GLB; las dos primeras se repintan SIN la imagen (presente, borrada, basura: mismos bytes) y la API informa en qué
         modo corrió ese sello. Es lo que en el APK no podía correr (`sys.executable` es `app_process`, no un Python): con `--sello-en-proceso` exige además que el informe diga que corrió «en este proceso».
Cada trabajo se mide y se anota; los PNG se descargan y se miran de verdad (tamaño, variación, cantidad de colores). Usa su propio conjunto de referencias («humo-api»)."""
from __future__ import annotations

import argparse
import http.client
import io
import json
import platform
import sys
import time
import zipfile
from pathlib import Path
from urllib.parse import quote, urlsplit

for _flujo in (sys.stdout, sys.stderr):                  # en Windows la tubería de la consola puede ser cp1252: lo que se imprime acá (acentos, flechas) no tiene que romper la herramienta
    try:
        _flujo.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures"
MODOS = ("painterly", "smooth", "flat", "cel", "line", "pixel")
DATASET = "humo-api"
RESULTS: list[tuple[bool, str]] = []
TIMES: dict[str, float] = {}


def check(ok, name: str, detail: str = "") -> bool:
    RESULTS.append((bool(ok), name))
    print(f"{'OK ' if ok else 'MAL'}  {name}" + (f"   → {detail}" if detail and not ok else ""), flush=True)
    return bool(ok)


class Api:
    """Cliente mínimo: una conexión por pedido (el servidor de la app es chico y local)."""

    def __init__(self, url: str, token: str | None):
        u = urlsplit(url)
        if u.scheme != "http" or not u.hostname:
            raise SystemExit(f"--url tiene que ser http://host:puerto (llegó {url!r})")
        self.host, self.port, self.token = u.hostname, u.port or 80, token or None

    def req(self, method: str, path: str, *, body=None, json_body=None, headers=None, token="default", csrf=True, host=None, timeout=300):
        h = dict(headers or {})
        tok = self.token if token == "default" else token
        if tok:
            h.setdefault("Authorization", f"Bearer {tok}")
        if csrf and method not in ("GET", "HEAD"):
            h.setdefault("X-Kernel", "1")
        if host:
            h["Host"] = host
        data = body
        if json_body is not None:
            data = json.dumps(json_body).encode("utf-8")
            h["Content-Type"] = "application/json"
        c = http.client.HTTPConnection(self.host, self.port, timeout=timeout)
        try:
            c.request(method, path, body=data, headers=h)
            r = c.getresponse()
            content = r.read()
            hd = {k.lower(): v for k, v in r.getheaders()}
            if "json" in hd.get("content-type", ""):
                try:
                    return r.status, hd, json.loads(content.decode("utf-8"))
                except ValueError:
                    pass
            return r.status, hd, content
        finally:
            c.close()

    def get(self, path, **kw):
        return self.req("GET", path, **kw)

    def post(self, path, payload=None, **kw):
        return self.req("POST", path, json_body=payload if payload is not None else {}, **kw)

    def job(self, kind: str, params: dict, title: str, timeout: float = 900) -> dict:
        """Manda un trabajo y espera a que termine (done/failed/cancelled/interrupted); un trabajo que no termina a tiempo se cancela y cuenta como fallo."""
        t0 = time.monotonic()
        st, _, j = self.post("/api/jobs", {"kind": kind, "params": params, "title": title})
        if st != 202:
            return {"status": "rechazado", "error": f"HTTP {st}: {j!r:.300}"}
        end = t0 + timeout
        while time.monotonic() < end:
            st, _, j = self.get(f"/api/jobs/{j['id']}")
            if st == 200 and j["status"] in ("done", "failed", "cancelled", "interrupted"):
                TIMES[title] = round(time.monotonic() - t0, 1)
                return j
            time.sleep(0.5)
        try:
            self.post(f"/api/jobs/{j['id']}/cancel")
        except OSError:
            pass
        return {"status": "tiempo agotado", "error": f"no terminó en {timeout:.0f} s"}


def _png_stats(data: bytes):
    """(ancho, alto, desvío, colores distintos de la mitad derecha) de un PNG real; None si no es una imagen legible."""
    try:
        from PIL import Image
        import numpy as np
        im = np.asarray(Image.open(io.BytesIO(data)).convert("RGB"))
    except Exception:   # noqa: BLE001 — no es un PNG: el control que lo usa lo informa como fallo
        return None
    half = im[:, (im.shape[1] - 8) // 2 + 8:]
    return im.shape[1], im.shape[0], float(im.astype(float).std()), len({tuple(c) for c in half.reshape(-1, 3)})


# ───────────────────────────────────────────────────────────── seguridad
def step_auth(api: Api, token: str):
    sin = Api(f"http://{api.host}:{api.port}", None)
    mala = Api(f"http://{api.host}:{api.port}", "x" * max(len(token), 24))
    codes = {}
    for ruta in ("/api/status", "/api/doctor", "/api/settings", "/api/datasets", "/api/token", "/api/capsules", "/api/jobs", "/ui/js/app.js", "/manifest.webmanifest", "/"):
        codes[ruta] = sin.get(ruta, token=None)[0]
    check(all(c == 401 for c in codes.values()), "sin la clave no pasa NADA (la página, la interfaz y la API contestan 401)", json.dumps(codes))
    sin_post = {
        "cierre": sin.req("POST", "/api/shutdown", token=None)[0],
        "subida": sin.req("POST", f"/api/datasets/{DATASET}/items", body=b"x", headers={"X-Filename": "a.png"}, token=None)[0],
        "trabajo": sin.post("/api/jobs", {"kind": "fit", "params": {}}, token=None)[0],
    }
    check(all(c == 401 for c in sin_post.values()), "sin la clave tampoco se puede cerrar el servidor, subir un archivo ni mandar un trabajo", json.dumps(sin_post))
    check(mala.get("/api/status", token="x" * max(len(token), 24))[0] == 401, "una clave equivocada tampoco entra")
    st, _, d = api.get("/api/status")
    check(st == 200 and isinstance(d, dict) and d.get("app") == "kernel" and d.get("lan_active") is False, "con la clave entra y la red local NO está abierta", f"{st} {d!r:.200}")
    check(api.req("PUT", "/api/settings", json_body={}, csrf=False)[0] == 403, "con la clave, un pedido que cambia algo SIN la cabecera X-Kernel se rechaza (403)")
    st, _, d = api.get("/api/status", host="evil.example")
    check(st == 403, "un pedido con un Host que no es local se rechaza (protege de ataques de re-vinculación de DNS)", str(st))
    st, hd, body = api.get("/")
    check(st == 200 and b"<title>" in body and hd.get("x-frame-options") == "DENY" and "content-security-policy" in hd, "con la clave, la página principal sale con sus encabezados de seguridad", f"{st}")


# ───────────────────────────────────────────────────────────── diagnóstico
def step_doctor(api: Api, expect_models: bool = False):
    st, _, d = api.get("/api/doctor")
    mods, caps = (d.get("modules", {}), d.get("capabilities", {})) if isinstance(d, dict) else ({}, {})
    check(st == 200 and all(mods.get(m) is True for m in ("numpy", "scipy", "PIL", "starlette", "uvicorn")), "doctor: NumPy, SciPy, Pillow y el servidor están en la app", json.dumps(mods))
    check(all(caps.get(c) is True for c in ("pintar", "aprender_estilo", "proyecto_godot", "juego_roblox")), "doctor: pintar, aprender estilos y los exportadores de Godot y Roblox disponibles", json.dumps(caps))
    if expect_models:
        redes = d.get("redes") or {}
        check(len(redes) == 2 and all(redes.values()), "doctor: las redes de visión (recorte y esqueleto) vienen en la app", json.dumps(redes))
    # Lo que la app NO trae tiene que figurar como no disponible: un diagnóstico que prometiera PyTorch, Godot o Rojo en un teléfono mentiría.
    check(caps.get("entrenar_redes") is False and caps.get("verificar_godot") is False and caps.get("verificar_roblox") is False and mods.get("torch") is False,
          "doctor: dice la verdad sobre lo que no trae (sin PyTorch, sin Godot, sin Rojo)", json.dumps({"caps": caps, "torch": mods.get("torch")}))
    if isinstance(d, dict):
        print(f"     Python {d.get('python')} · Kernel {d.get('kernel')} · {d.get('machine')} · {d.get('platform')}", flush=True)
    return d if isinstance(d, dict) else {}


# ───────────────────────────────────────────────────────────── trabajo real
def _subir(api: Api, nombre: str, ruta: Path):
    return api.req("POST", f"/api/datasets/{DATASET}/items", body=ruta.read_bytes(),
                   headers={"X-Filename": quote(nombre), "X-License": "CC0", "X-Origin": "fixture", "X-Note": quote("prueba de humo"), "Content-Type": "application/octet-stream"})


def step_trabajo(api: Api, out_dir: Path):
    st, _, c = api.post("/api/datasets", {"name": DATASET})
    check(st == 201, f"se crea el conjunto «{DATASET}»", f"{st} {c!r:.200}")
    st1, _, a = _subir(api, "cma_1983.155.jpg", FIX / "cma_1983.155.jpg")
    st2, _, b = _subir(api, "kenney_tiny_dungeon.png", FIX / "kenney_tiny_dungeon.png")
    seq_pintura = a["item"]["seq"] if st1 == 201 and isinstance(a, dict) else 1
    seq_pixel = b["item"]["seq"] if st2 == 201 and isinstance(b, dict) else 2
    check(st1 == 201 and st2 == 201 and seq_pintura != seq_pixel, "se suben dos referencias reales (una pintura y un pixel art, CC0)", f"{st1} {st2}")
    st3, _, rep = _subir(api, "cma_1983.155.jpg", FIX / "cma_1983.155.jpg")
    check(st3 == 200 and isinstance(rep, dict) and rep.get("new") is False, "subir la misma imagen otra vez no la duplica (control negativo)", f"{st3} {rep!r:.200}")
    st, _, lista = api.get(f"/api/datasets/{DATASET}/items")
    items = lista.get("items", []) if isinstance(lista, dict) else []
    check(st == 200 and len(items) == 2 and all(i.get("license") == "CC0" and i.get("origin") == "fixture" for i in items), "las dos referencias quedan con su licencia y su origen", f"{st} {len(items)}")

    capsulas: dict[str, str] = {}
    for modo in MODOS:
        seq = seq_pixel if modo == "pixel" else seq_pintura
        j = api.job("fit", {"dataset": DATASET, "name": f"humo-{modo}", "mode": modo, "seqs": [seq]}, f"aprender «{modo}»", 600)
        cid = ((j.get("result") or {}).get("capsule") or {}).get("id")
        if check(j.get("status") == "done" and cid, f"estilo «{modo}»: se aprende", f"{j.get('status')}: {j.get('error')}"):
            capsulas[modo] = cid

    st, _, pr = api.post("/api/projects", {"name": "Humo API", "capsule": capsulas.get("painterly"), "dataset": DATASET, "platform": {"platform": "steam", "dimension": "2d", "lang": "es"}, "spec": {"seed": 7}})
    pid = pr.get("id") if st in (200, 201) and isinstance(pr, dict) else None
    check(pid, "se crea un proyecto con el estilo pictórico", f"{st} {pr!r:.200}")

    if pid and "painterly" in capsulas:
        j = api.job("paint", {"text": "un caballero con capa roja en un bosque de noche", "size": 128, "seed": 3, "capsule": capsulas["painterly"], "project": pid, "dataset": DATASET}, "pintar", 600)
        res = j.get("result") or {}
        stt, _, png = api.get(f"/api/projects/{pid}/outputs/{quote(res.get('file') or 'nada.png')}") if res.get("file") else (0, {}, b"")
        s = _png_stats(png) if isinstance(png, (bytes, bytearray)) else None
        check(j.get("status") == "done" and stt == 200 and s and s[:2] == (128, 128) and s[2] > 12, "pintar un sujeto nuevo con el estilo: PNG real del tamaño pedido y sin estar liso",
              f"{j.get('status')}: {j.get('error')} · {stt} · {s}")
        if s and isinstance(png, (bytes, bytearray)):
            (out_dir / "pintura-nueva.png").write_bytes(bytes(png))

    colores: dict[str, int] = {}
    for modo, cid in capsulas.items():
        seq = seq_pixel if modo == "pixel" else seq_pintura
        j = api.job("repaint", {"dataset": DATASET, "seq": seq, "capsule": cid, "size": 128, "seconds": 5, "project": pid}, f"repintar «{modo}»", 600)
        res = j.get("result") or {}
        stt, _, png = api.get(f"/api/projects/{pid}/outputs/{quote(res['file'])}") if res.get("file") else (0, {}, b"")
        s = _png_stats(png) if isinstance(png, (bytes, bytearray)) else None
        ok = j.get("status") == "done" and stt == 200 and s and s[0] >= 192 and s[2] > 8
        check(ok, f"estilo «{modo}»: repintar una referencia (lado a lado con la original: tamaño y variación)", f"{j.get('status')}: {j.get('error')} · {stt} · {s}")
        if ok:
            colores[modo] = s[3]
            (out_dir / f"repintada-{modo}.png").write_bytes(bytes(png))
    if len(colores) == len(MODOS):
        check(colores["pixel"] <= 80 and colores["painterly"] > 200 and colores["smooth"] > 200,
              "el modo píxel da pocos colores y los pictóricos muchos matices (cada modo tiene su técnica)", json.dumps(colores))
    else:
        check(False, "el modo píxel da pocos colores y los pictóricos muchos matices (cada modo tiene su técnica)", f"faltan repintados: {sorted(set(MODOS) - set(colores))}")

    if pid:
        j = api.job("godot_game", {"project": pid, "dimension": "2d", "quick": True, "verify": False, "exports": [], "with_research": False}, "juego de Godot 2D", 900)
        res = j.get("result") or {}
        zip_ok, faltan = False, []
        if j.get("status") == "done" and res.get("zip"):
            stt, _, data = api.get(f"/api/projects/{pid}/outputs/{quote(res['zip'])}")
            if stt == 200 and isinstance(data, (bytes, bytearray)):
                names = set(zipfile.ZipFile(io.BytesIO(bytes(data))).namelist())
                need = ["project.godot", "export_presets.cfg", "main.tscn", "scripts/game.gd", "scripts/p2d/level.gd", "scripts/unit_tests.gd", "data/game.json", "data/level_1.json", "data/art.json", "audio/music.wav", "kernel_game.json"]
                faltan = [x for x in need if not any(n == x or n.endswith("/" + x) for n in names)]
                zip_ok = not faltan and not any(n.endswith((".exe", ".so", ".dll")) for n in names)
        check(zip_ok, "un juego de Godot 2D con plantillas, datos, arte y sonido, sin binarios", f"{j.get('status')}: {j.get('error')} · faltan {faltan}")
        j = api.job("roblox_game", {"project": pid, "verify": False, "with_research": False}, "juego de Roblox", 600)
        res = j.get("result") or {}
        ok = False
        if j.get("status") == "done" and res.get("zip"):
            stt, _, data = api.get(f"/api/projects/{pid}/outputs/{quote(res['zip'])}")
            if stt == 200 and isinstance(data, (bytes, bytearray)):
                names = zipfile.ZipFile(io.BytesIO(bytes(data))).namelist()
                ok = any(n.endswith("default.project.json") for n in names) and any(n.endswith((".luau", ".lua")) for n in names)
        check(ok, "un juego de Roblox (Rojo) con default.project.json y código Luau", f"{j.get('status')}: {j.get('error')}")

    if "painterly" in capsulas:
        st, hd, txt = api.get(f"/api/capsules/{capsulas['painterly']}/export")
        head = txt[:60].decode("utf-8", "replace") if isinstance(txt, (bytes, bytearray)) else str(txt)[:60]
        check(st == 200 and head.startswith("-----BEGIN KERNEL STYLE v1-----") and "attachment" in hd.get("content-disposition", ""), "el estilo se exporta como texto (archivo .kernel-style.txt)", f"{st} {head!r}")


# ───────────────────────────────────────────────────────────── réplica de punta a punta
def _json_de(x):
    """El cuerpo de una respuesta como diccionario: la API manda JSON, pero un archivo servido por su nombre puede llegar como bytes."""
    if isinstance(x, dict):
        return x
    try:
        return json.loads(bytes(x).decode("utf-8"))
    except (TypeError, ValueError):
        return {}


def step_replica(api: Api, out_dir: Path, sello_en_proceso: bool = False):
    imagen = FIX / "refs_usuario" / "img1_pixel_vaquera.jpg"
    st, _, c = api.post("/api/characters", {"name": "Humo réplica"})
    cid = c.get("id") if st in (200, 201) and isinstance(c, dict) else None
    if not check(cid, "réplica: se crea un personaje", f"{st} {c!r:.200}"):
        return
    st, _, r = api.req("POST", f"/api/characters/{cid}/images", body=imagen.read_bytes(), headers={"X-Filename": "vaquera.jpg", "Content-Type": "application/octet-stream"})
    seq = r.get("seq", 1) if isinstance(r, dict) else 1
    if not check(st in (200, 201), "réplica: se sube la imagen del personaje (la vaquera, pixel art)", f"{st} {r!r:.200}"):
        return

    j = api.job("replica", {"character": cid, "seq": seq}, "réplica de la vaquera", 1200)
    st, _, info = api.get(f"/api/characters/{cid}/images/{seq}/replica")
    info = info if isinstance(info, dict) else {}
    ver = info.get("verify") or {}
    runs = ver.get("runs") or {}
    puertas_malas = sorted(k for k, v in (info.get("gates") or {}).items() if not v)
    check(j.get("status") == "done" and info.get("done") is True and info.get("all_gates") is True, "réplica: se hace y pasa todas sus puertas", f"{j.get('status')}: {j.get('error')} · puertas que no pasan: {puertas_malas}")
    firmas_ok = set(runs) == {"presente", "borrada", "basura"} and len(set(runs.values())) == 1 and not str(runs.get("presente", "")).startswith("ERROR")
    check(ver.get("ok") is True and firmas_ok and not ver.get("archivos_ajenos_abiertos"),
          "réplica: repintada SIN la imagen (presente, borrada y basura dan los mismos bytes y no se abre ninguna imagen)", json.dumps({"ok": ver.get("ok"), "runs": {k: str(v)[:60] for k, v in runs.items()}, "ajenos": ver.get("archivos_ajenos_abiertos"), "scan": ver.get("scan")}))
    print(f"     el sello de la réplica corrió: {ver.get('modo')}", flush=True)
    if sello_en_proceso:
        check(str(ver.get("modo", "")).startswith("en este proceso"), "réplica: el sello corrió en este proceso (Android no puede lanzar otro Python) y el informe lo dice", str(ver.get("modo")))
    st, _, png = api.get(f"/api/characters/{cid}/images/{seq}/replica/replica_comparacion.png")
    s = _png_stats(png) if isinstance(png, (bytes, bytearray)) else None
    check(st == 200 and s and s[0] >= 200 and s[2] > 8, "réplica: la comparación original | réplica es un PNG real y no está lisa", f"{st} {s}")
    if s and isinstance(png, (bytes, bytearray)):
        (out_dir / "replica-comparacion.png").write_bytes(bytes(png))

    j2 = api.job("replica_extra", {"character": cid, "seq": seq, "modo": "nuevo"}, "personaje nuevo (Resultado 2)", 1200)
    st, _, med = api.get(f"/api/characters/{cid}/images/{seq}/replica/nuevo_medidas.json")
    med = _json_de(med)
    sello = med.get("sello_sin_la_imagen") or {}
    check(j2.get("status") == "done" and (j2.get("result") or {}).get("hecho") is True and med.get("ok") is True, "personaje nuevo: se hace y pasa sus compuertas", f"{j2.get('status')}: {j2.get('error')} · {med.get('motivo')}")
    firmas = sello.get("firmas") or {}
    check(sello.get("ok") is True and sello.get("igual_en_las_tres") is True and len(set(firmas.values())) == 1 and not sello.get("archivos_de_imagen_abiertos") and not sello.get("hallazgos_ast"),
          "personaje nuevo: vestido SIN la imagen (misma firma presente, borrada y basura; ninguna imagen abierta; el código no lee imágenes)",
          json.dumps({k: sello.get(k) for k in ("ok", "igual_en_las_tres", "archivos_de_imagen_abiertos", "hallazgos_ast")}) + " " + json.dumps({k: str(v)[:60] for k, v in firmas.items()}))
    print(f"     el sello del personaje nuevo corrió: {sello.get('modo')}", flush=True)
    if sello_en_proceso:
        check(str(sello.get("modo", "")).startswith("en este proceso"), "personaje nuevo: el sello corrió en este proceso y el informe lo dice", str(sello.get("modo")))
    st, _, png = api.get(f"/api/characters/{cid}/images/{seq}/replica/nuevo_comparacion.png")
    s = _png_stats(png) if isinstance(png, (bytes, bytearray)) else None
    check(st == 200 and s and s[0] >= 200 and s[2] > 8, "personaje nuevo: la comparación original | nuevo es un PNG real y no está lisa", f"{st} {s}")
    if s and isinstance(png, (bytes, bytearray)):
        (out_dir / "personaje-nuevo-comparacion.png").write_bytes(bytes(png))

    # poses y animación: el ciclo de 8 cuadros sale de deformar los trazos del modelo (no se mueve ningún píxel del original); la pose cero tiene que repintar idéntica a la réplica
    j3 = api.job("replica_extra", {"character": cid, "seq": seq, "modo": "poses"}, "poses y animación de la réplica", 1200)
    st, _, ps = api.get(f"/api/characters/{cid}/images/{seq}/replica/replica_poses.json")
    ps = _json_de(ps)
    check(j3.get("status") == "done" and (j3.get("result") or {}).get("hecho") is True and ps.get("pose_cero_identica") is True and ps.get("cuadros") == 8,
          "poses: se hace el ciclo de 8 cuadros y la pose cero repinta idéntica a la réplica", f"{j3.get('status')}: {j3.get('error')} · pose cero idéntica {ps.get('pose_cero_identica')} · cuadros {ps.get('cuadros')}")
    st, _, png = api.get(f"/api/characters/{cid}/images/{seq}/replica/replica_poses.png")
    s = _png_stats(png) if isinstance(png, (bytes, bytearray)) else None
    check(st == 200 and s and s[0] >= 400 and s[2] > 8, "poses: la hoja de poses es un PNG real y no está lisa", f"{st} {s}")
    if s and isinstance(png, (bytes, bytearray)):
        (out_dir / "replica-poses.png").write_bytes(bytes(png))

    # 3D por capas (cuerpo → ropa → pincel): el frente tiene que calzar con la silueta con la que se armó el cuerpo (el IoU es por construcción: solo prueba que el trabajo corrió entero en el teléfono) y el GLB con material tiene que existir de verdad
    j4 = api.job("replica_extra", {"character": cid, "seq": seq, "modo": "solido"}, "3D por capas de la réplica", 1200)
    st, _, so = api.get(f"/api/characters/{cid}/images/{seq}/replica/solido_medidas.json")
    so = _json_de(so)
    iou = so.get("iou_frente_vs_2d")
    check(j4.get("status") == "done" and (j4.get("result") or {}).get("hecho") is True and so.get("hecho") is True and isinstance(iou, (int, float)) and iou >= 0.9,
          "3D por capas: se arma el cuerpo y el frente calza con la silueta de la que sale (IoU ≥ 0,9; por construcción: confirma que el 3D se armó, no que sea idéntico)", f"{j4.get('status')}: {j4.get('error')} · {so.get('motivo')} · IoU {iou}")
    st, _, png = api.get(f"/api/characters/{cid}/images/{seq}/replica/solido_vistas.png")
    s = _png_stats(png) if isinstance(png, (bytes, bytearray)) else None
    check(st == 200 and s and s[0] >= 400 and s[2] > 8, "3D por capas: la hoja de vistas es un PNG real y no está lisa", f"{st} {s}")
    if s and isinstance(png, (bytes, bytearray)):
        (out_dir / "replica-3d-vistas.png").write_bytes(bytes(png))
    st, _, glb = api.get(f"/api/characters/{cid}/images/{seq}/replica/solido_pbr.glb")
    check(st == 200 and isinstance(glb, (bytes, bytearray)) and bytes(glb[:4]) == b"glTF" and len(glb) > 20000, "3D por capas: el GLB con material existe, empieza con «glTF» y no está vacío", f"{st} {len(glb) if isinstance(glb, (bytes, bytearray)) else glb!r:.80}")


def _argv(argv: list[str]) -> list[str]:
    """`--token CLAVE` → `--token=CLAVE`. La clave de la app es base64 «url-safe» (`secrets.token_urlsafe`): 1 de cada 64 empieza con «-» y argparse la tomaba por una opción
    («argument --token: expected one argument», código 2 y sin resumen), así que la prueba de humo, las pruebas de este repositorio y CI se ponían rojas AL AZAR. Con «=» el valor
    se toma tal cual, sea cual sea; los demás argumentos no se tocan."""
    out: list[str] = []
    i = 0
    while i < len(argv):
        if argv[i] == "--token" and i + 1 < len(argv):
            out.append(f"--token={argv[i + 1]}")
            i += 2
        else:
            out.append(argv[i])
            i += 1
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--url", required=True, help="dirección del servidor, p. ej. http://127.0.0.1:8765")
    ap.add_argument("--token", default="", help="la clave de la app (sin ella solo se pueden probar los controles de que NO pasa nada)")
    ap.add_argument("--only", choices=("auth", "replica", "all"), default="all", help="`auth`: solo los controles de seguridad (rápido); `replica`: solo la réplica de punta a punta")
    ap.add_argument("--sello-en-proceso", action="store_true", help="falla si el sello «repetido sin la imagen» corrió en otro proceso de Python (en el APK no se puede lanzar uno: tiene que decir que corrió en este)")
    ap.add_argument("--expect-models", action="store_true", help="falla si no vienen las redes de visión (recorte y esqueleto)")
    ap.add_argument("--out-dir", type=Path, help="carpeta donde dejar los PNG que se produjeron (evidencia)")
    ap.add_argument("--json-out", type=Path, help="deja un resumen (cuántas comprobaciones, cuáles fallaron, en qué sistema) en este archivo")
    a = ap.parse_args(_argv(sys.argv[1:]))
    out_dir = a.out_dir or Path(".")
    out_dir.mkdir(parents=True, exist_ok=True)
    api = Api(a.url, a.token)
    t0 = time.time()
    version, doc = "?", {}
    try:
        st, _, d = api.get("/api/status", token=None)
        check(st == 401, "el servidor responde y NO deja pasar un pedido sin clave", f"HTTP {st}")
    except OSError as e:
        check(False, "el servidor responde", f"{type(e).__name__}: {e}")
        return _fin(a, version, t0)
    if not a.token:
        check(False, "se pasó la clave (--token)", "sin clave no se puede seguir")
        return _fin(a, version, t0)
    st, _, d = api.get("/api/status")
    version = d.get("version", "?") if isinstance(d, dict) else "?"
    step_auth(api, a.token)
    if a.only == "all":
        doc = step_doctor(api, a.expect_models)
        step_trabajo(api, out_dir)
    if a.only in ("all", "replica"):
        step_replica(api, out_dir, a.sello_en_proceso)
    return _fin(a, version, t0, doc)


def _fin(a, version, t0, doc=None) -> int:
    bad = [n for ok, n in RESULTS if not ok]
    print(f"\nKernel {version}: {len(RESULTS) - len(bad)}/{len(RESULTS)} comprobaciones bien en {time.time() - t0:.0f} s" + ("" if not bad else f" · MAL: {bad}"), flush=True)
    if a.json_out:
        a.json_out.parent.mkdir(parents=True, exist_ok=True)
        a.json_out.write_text(json.dumps({"version": version, "ok": len(RESULTS) - len(bad), "total": len(RESULTS), "bad": bad, "seconds": round(time.time() - t0),
                                          "platform": f"{(doc or {}).get('platform') or platform.platform()} · Python {(doc or {}).get('python') or platform.python_version()}",
                                          "compare_source": False, "job_seconds": TIMES}, ensure_ascii=False, indent=2), encoding="utf-8")
    return 1 if bad or not RESULTS else 0


if __name__ == "__main__":
    sys.exit(main())
