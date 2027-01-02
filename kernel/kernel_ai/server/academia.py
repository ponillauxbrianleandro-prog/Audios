"""La Academia en la app: subir la referencia (queda privada en tus datos), lanzar cada paso como trabajo, listar las corridas y servir sus archivos."""
from __future__ import annotations

import hashlib
import io
import re
import zipfile
from pathlib import Path

from ..core import paths
from ..core.errors import UserError
from ..core.jsonio import read_json

NOMBRE_RX = re.compile(r"^[\w][\w.\-]{0,120}$")
VISIBLES = {".png": "image/png", ".webp": "image/webp", ".jpg": "image/jpeg", ".mp4": "video/mp4", ".glb": "model/gltf-binary", ".json": "application/json",
            ".zip": "application/zip", ".ora": "image/openraster", ".pxo": "application/octet-stream", ".sifz": "application/octet-stream", ".md": "text/markdown; charset=utf-8",
            ".txt": "text/plain; charset=utf-8"}
INTERNAS = {"escena", "escena_3d", "sello", "trabajo", "godot", "__pycache__", "reports"}
MAX_ARCHIVOS = 600


def base() -> Path:
    return paths.sub("academia")


def _referencias() -> Path:
    return paths.sub("academia_referencias")


def carpeta(corrida: str) -> Path:
    if not NOMBRE_RX.match(corrida or ""):
        raise UserError("nombre de corrida inválido")
    p = base() / corrida
    if not (p / "estado.json").exists():
        raise UserError("esa corrida no existe")
    return p


def subir(datos: bytes, nombre: str) -> dict:
    """Guarda la imagen de referencia (solo imágenes; nunca sale de tu equipo)."""
    from PIL import Image
    try:
        with Image.open(io.BytesIO(datos)) as im:
            im.verify()
            formato, ancho, alto = im.format, im.width, im.height
    except Exception as e:  # noqa: BLE001
        raise UserError("no es una imagen que pueda abrir") from e
    if formato not in ("PNG", "JPEG", "WEBP", "BMP", "GIF"):
        raise UserError(f"formato {formato} no soportado: usá PNG, JPG o WebP")
    sha = hashlib.sha256(datos).hexdigest()
    tallo = paths.safe_name(Path(nombre or "referencia").stem)[:60] or "referencia"
    ext = {"PNG": ".png", "JPEG": ".jpg", "WEBP": ".webp", "BMP": ".bmp", "GIF": ".gif"}[formato]
    destino = _referencias() / sha[:16] / f"{tallo}{ext}"
    if not destino.exists():
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(datos)
    return {"referencia": f"{sha[:16]}/{destino.name}", "ancho": ancho, "alto": alto, "corrida_sugerida": f"{tallo}-{sha[:10]}"}


def _referencia(ident: str) -> Path:
    partes = (ident or "").split("/")
    if len(partes) != 2 or not all(NOMBRE_RX.match(x) for x in partes):
        raise UserError("referencia inválida: subila de nuevo")
    p = _referencias() / partes[0] / partes[1]
    if not p.is_file():
        raise UserError("la referencia ya no está: subila de nuevo")
    return p


def listar() -> dict:
    from ..academia import animar, ordenes, posar
    from ..academia import division
    return {"divisiones": division.DIVISIONES, "corridas": ordenes.corridas(), "poses": sorted(posar.POSES), "movimientos": list(animar.MOVIMIENTOS), "estilos": list(animar.ESTILOS)}


def archivos(c: Path) -> list:
    out = []
    for p in sorted(c.rglob("*")):
        rel = p.relative_to(c)
        if not p.is_file() or p.suffix.lower() not in VISIBLES or any(parte in INTERNAS for parte in rel.parts[:-1]):
            continue
        out.append({"ruta": rel.as_posix(), "bytes": p.stat().st_size, "grupo": rel.parts[0] if len(rel.parts) > 1 else ""})
        if len(out) >= MAX_ARCHIVOS:
            break
    return out


def detalle(corrida: str) -> dict:
    c = carpeta(corrida)
    estado = read_json(c / "estado.json")
    historia = [{k: h.get(k) for k in ("vuelta", "nivel", "nombre", "parecido_pct", "verde", "miradas", "dibujo", "errores", "segundos")} for h in estado.get("historia", [])]
    out = {"corrida": corrida, "estado": {k: v for k, v in estado.items() if k not in ("historia", "firma_ref", "sello")}, "historia": historia,
           "archivos": archivos(c)}
    if (c / "division.json").exists():
        out["division"] = read_json(c / "division.json")
    inf = c / "cuerpo" / "inferencia.json"
    if inf.exists():
        out["inferencia"] = read_json(inf)
    return out


def archivo(corrida: str, ruta: str) -> tuple:
    c = carpeta(corrida).resolve()
    p = (c / ruta).resolve()
    if not p.is_relative_to(c) or not p.is_file() or p.suffix.lower() not in VISIBLES:
        raise UserError("no encontré ese archivo")
    return p, VISIBLES[p.suffix.lower()]


def empaquetar(corrida: str) -> bytes:
    """Todos los entregables de una corrida en un zip (sin las carpetas internas)."""
    c = carpeta(corrida)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for a in archivos(c):
            z.write(c / a["ruta"], f"{corrida}/{a['ruta']}")
    return buf.getvalue()


def memoria(consulta: str = "") -> dict:
    from ..academia import division
    return {"entradas": division.buscar(consulta[:200])[:60]}


def mejora_estado(cambios: dict | None = None) -> dict:
    """Ver o cambiar la mejora continua: {"continua": bool} o {"deshacer": true}."""
    from ..academia import mejora
    if cambios:
        if "continua" in cambios:
            mejora.continuar(bool(cambios["continua"]))
        if cambios.get("deshacer"):
            mejora.deshacer()
    d = mejora.estado()
    return {"continua": bool(d.get("continua")), "rondas": d["rondas"], "cambios": len(d["historial"]), "ultimo": (d["historial"] or [None])[-1],
            "lecturas": d["lecturas"][-12:]}


# ------------------------------------------------------------------------------------------------ trabajos
def run_job(ctx, p: dict) -> dict:
    """`p.accion`: retrato · entrenar · mejorar · aprender · cuerpo · 3d · hoja · niveles · prueba2 · vestir · prueba3."""
    accion = p.get("accion")

    def avisar(m, *_):
        ctx.progress(None, str(m))

    if accion == "retrato":
        from ..dibujo import estudio
        ref = _referencia(p.get("referencia", ""))
        nombre = str(p.get("corrida") or f"retrato-{ref.parent.name[:10]}")
        if not NOMBRE_RX.match(nombre):
            raise UserError("nombre de corrida inválido")
        return estudio.estudiar(ref, str(p.get("texto", ""))[:2000], base() / nombre, minutos=max(0.0, min(float(p.get("minutos") or 20), 600)), aviso=avisar,
                                revisar=ctx.check)
    if accion == "entrenar":
        from ..academia import division
        r = division.entrenar(_referencia(p.get("referencia", "")), str(p.get("division", "estilo")), texto=str(p.get("texto", ""))[:2000],
                              idioma=str(p.get("idioma", "es"))[:5], buscar_red=bool(p.get("buscar", True)), aviso=avisar)
        return r
    if accion == "mejorar":
        from ..academia import mejora
        hechas = []
        for _ in range(max(1, min(int(p.get("rondas") or 3), 50))):
            hechas.append(mejora.ronda(aviso=avisar, revisar=ctx.check))
        if p.get("buscar", True):
            mejora.leer_mas()
        return {"rondas": len(hechas), "adoptadas": sum(bool(x["adoptado"]) for x in hechas)}
    if accion == "aprender":
        from ..academia import escalera, informe, niveles
        ref = _referencia(p.get("referencia", ""))
        e = escalera.Escalera(ref, texto=str(p.get("texto", ""))[:2000], idioma=str(p.get("idioma", "es"))[:5], buscar=bool(p.get("buscar", True)), aviso=avisar)
        estado = e.correr(hasta=int(p.get("hasta") or niveles.FINAL))
        informe.hoja(e.carpeta)
        return {"corrida": e.carpeta.name, "estado": estado["estado"], "nivel": estado["nivel"], "motivo": estado.get("motivo")}
    c = carpeta(str(p.get("corrida", "")))
    if accion == "niveles":
        from ..academia import informe
        return {"corrida": c.name, "hoja": informe.hoja(c).name}
    if accion == "cuerpo":
        from types import SimpleNamespace

        from ..academia import ordenes
        cambios = [f"{k}={v}" for k, v in (p.get("cambiar") or {}).items() if NOMBRE_RX.match(str(k)) and v]
        a = SimpleNamespace(objetivo=str(c), cambiar=cambios, aprobar=bool(p.get("aprobar")), sin_ojos=False, texto=str(p.get("texto", ""))[:2000],
                            idioma=str(p.get("idioma", "es"))[:5], sin_buscar=False, json=False)
        ordenes._cuerpo(a)
        return {"corrida": c.name, "cuerpo": read_json(c / "estado.json").get("cuerpo")}
    if accion == "3d":
        from ..academia.tresde import modelar
        from ..pro3d import blender

        # siempre lo más completo que haya en el equipo (pedido del usuario): con Blender, además del 3D+2D, el 3D realista
        variantes = ("3d2d", "3d") if blender.find() else ("3d2d",)
        r = modelar.modelar(c, variantes=variantes, aviso=avisar)
        return {"corrida": c.name, "variantes": {k: {x: v.get(x) for x in ("verde", "parecido_pct")} for k, v in r.get("variantes", {}).items()}}
    if accion == "hoja":
        from ..academia import hoja
        hoja.hoja(c, nombre=str(p.get("nombre") or "personaje")[:40])
        return {"corrida": c.name}
    if accion == "prueba2":
        from ..academia import prueba2
        pos = p.get("posiciones")
        r = prueba2.prueba2(c, pose=None if pos else str(p.get("pose")), posiciones=pos, giro=float(p.get("giro", 0)), subida=float(p.get("subida", 0)),
                            zoom=float(p.get("zoom", 1)), dimensiones=tuple(p.get("dimensiones") or ("3d2d", "2d")), aviso=avisar)
        return {"corrida": c.name, "ok": r["ok"], "puertas": r["puertas"]}
    if accion == "vestir":
        from ..academia import vestir
        r = vestir.vestir(c, carpeta(str(p.get("de", ""))), que=tuple(p.get("que") or ("ropa",)), dimensiones=tuple(p.get("dimensiones") or ("3d2d", "2d")), aviso=avisar)
        return {"corrida": c.name, "ok": r.get("ok")}
    if accion == "prueba3":
        from ..academia import animar, prueba3
        movs = tuple(m for m in (p.get("movimientos") or animar.MOVIMIENTOS) if m in animar.MOVIMIENTOS) or animar.MOVIMIENTOS
        r = prueba3.prueba3(c, variantes=tuple(p.get("variantes") or ("3d2d",)), dimensiones=tuple(p.get("dimensiones") or ()) or None,
                            estilo=str(p.get("estilo", "natural")), movimientos=movs, segundos=float(p.get("segundos", 3.0)), aviso=avisar)
        clips = (r.get("animacion") or {}).get("clips") or {}
        return {"corrida": c.name, "ok": r["ok"], "desde_cero": r["desde_cero"]["ok"], "clips": {k: v.get("ok") for k, v in clips.items()}}
    raise UserError(f"acción desconocida: {accion}")
