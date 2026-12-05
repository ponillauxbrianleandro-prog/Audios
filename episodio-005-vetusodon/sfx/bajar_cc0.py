#!/usr/bin/env python3
"""Baja paquetes de efectos de sonido CC0 de OpenGameArt (solo los que la página declara CC0) y arma INDEX.json
(título, autor, licencia, URL, archivos) para `creditos.md`. Los audios van a sfx/cc0/ (no se versionan; se regeneran con este script).
Uso: python bajar_cc0.py [slug ...]   (sin argumentos: la lista PAQUETES)"""
import json, re, subprocess, sys, urllib.parse, urllib.request, zipfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
DEST = AQUI / "cc0"
PAQUETES = [
    # pasos y hojas
    "20-rustles-dry-leaves", "different-steps-on-wood-stone-leaves-gravel-and-mud", "fantozzis-footsteps-grasssand-stone",
    "footsteps-0", "random-sounds-samples", "fabric-rustling", "tree-chop-fall-thud", "horse-trotting",
    # ambientes, aves, insectos, viento, agua, fuego
    "forest-bird-sounds", "ambient-bird-sounds", "bird-chirping-sounds", "park-ambiences", "insect-sounds",
    "crickets-ambient-noise-loopable", "mild-wind-background-noise", "short-wind-sound", "storm-arwen-2022",
    "beach-ocean-waves", "dripping-water-loop", "6-short-water-splashes", "fire-crackling", "fireplace-sound-loop",
    # animales y criaturas
    "rabbit-eating", "some-animal-noise", "alien-animal-sounds", "quail-imitation", "vulture-imitation",
    # colecciones generales CC0
    "100-cc0-sfx-2", "80-cc0-rpg-sfx", "30-cc0-sfx-loops", "202-more-sound-effects", "40-cc0-water-splash-slime-sfx",
    "bubble-sound-effects", "sound-effects-pack",
]
EXT_AUDIO = {".ogg", ".wav", ".mp3", ".flac"}
EXT_ZIP = {".zip", ".7z", ".rar", ".tar", ".gz"}


def pedir(url, binario=False):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        d = r.read()
    return d if binario else d.decode("utf-8", "replace")


def extraer(ruta, carpeta):
    s = ruta.suffix.lower()
    if s == ".zip":
        zipfile.ZipFile(ruta).extractall(carpeta)
    elif s == ".7z":
        import py7zr
        with py7zr.SevenZipFile(ruta) as z:
            z.extractall(carpeta)
    ruta.unlink()


def paquete(slug):
    html = pedir(f"https://opengameart.org/content/{slug}")
    titulo = re.search(r"<title>([^<|]+)", html).group(1).strip()
    licencia = sorted(set(re.findall(r"license-name'>([^<]+)<", html)))
    if licencia != ["CC0"]:
        return {"slug": slug, "titulo": titulo, "licencia": licencia, "omitido": "no es solo CC0"}
    autor = re.search(r'about="/users/[^"]+"[^>]*property="foaf:name"[^>]*>([^<]+)<', html)
    urls = sorted(set(u for u in re.findall(r"https?://opengameart\.org/sites/default/files/[^\"'\s<>]+", html)
                      if "/styles/" not in u and "license_images" not in u and "audio_preview" not in u))
    carpeta = DEST / slug
    carpeta.mkdir(parents=True, exist_ok=True)
    archivos = []
    for u in urls:
        nombre = urllib.parse.unquote(u.rsplit("/", 1)[1].split("?")[0])
        ext = Path(nombre).suffix.lower()
        if ext not in EXT_AUDIO | EXT_ZIP:
            continue
        ruta = carpeta / nombre
        try:
            ruta.write_bytes(pedir(u, True))
            if ext in EXT_ZIP:
                extraer(ruta, carpeta)
        except Exception as e:  # noqa: BLE001
            archivos.append({"error": f"{nombre}: {e}"})
    for p in sorted(carpeta.rglob("*")):
        if p.suffix.lower() in EXT_AUDIO:
            archivos.append(str(p.relative_to(DEST)))
    return {"slug": slug, "titulo": titulo, "autor": autor.group(1).strip() if autor else "?", "licencia": "CC0",
            "url": f"https://opengameart.org/content/{slug}", "archivos": archivos}


def main():
    DEST.mkdir(exist_ok=True)
    idx = AQUI / "INDEX.json"
    actual = json.loads(idx.read_text()) if idx.exists() else {}
    for slug in (sys.argv[1:] or PAQUETES):
        if slug in actual and actual[slug].get("archivos"):
            continue
        try:
            actual[slug] = paquete(slug)
            n = len([a for a in actual[slug].get("archivos", []) if isinstance(a, str)])
            print(f"{slug}: {actual[slug].get('omitido') or str(n) + ' audios'}", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"{slug}: ERROR {e}", flush=True)
        idx.write_text(json.dumps(actual, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
