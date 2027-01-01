"""Las órdenes `kernel academia …` y `kernel ojos …`: la escalera, el cuerpo completo, el 3D, las pruebas 2 y 3, la hoja y los cambios de ropa."""
from __future__ import annotations

import json
from pathlib import Path

from ..core import paths
from ..core.errors import UserError
from ..core.jsonio import read_json, write_json

ACCIONES = ("entrenar", "memoria", "mejorar", "aprender", "ver", "niveles", "cuerpo", "3d", "hoja", "prueba2", "vestir", "prueba3")


def registrar(add) -> None:
    p = add("academia", orden_academia, "aprende a rehacer una imagen desde cero (sin usarla), y de ahí 3D, otras poses, cambios de ropa y animación")
    p.add_argument("accion", choices=ACCIONES)
    p.add_argument("objetivo", nargs="?", help="imagen (aprender) o corrida (las demás)")
    p.add_argument("otro", nargs="?", help="vestir: la corrida de la que se toma la ropa o los rasgos")
    p.add_argument("--division", default="estilo", choices=["personaje", "estilo"], help="entrenar: qué aprender")
    p.add_argument("--rondas", type=int, default=3, help="mejorar: cuántas rondas")
    p.add_argument("--deshacer", action="store_true", help="mejorar: volver el último cambio")
    p.add_argument("--texto", default="", help="lo que sabés del personaje (ayuda a investigar su ropa)")
    p.add_argument("--idioma", default="es")
    p.add_argument("--carpeta", help="dónde dejar la corrida")
    p.add_argument("--hasta", type=int, help="aprender: cortar en este nivel")
    p.add_argument("--sin-ojos", action="store_true", help="sin los modelos de visión")
    p.add_argument("--sin-buscar", action="store_true", help="sin buscar en la red")
    p.add_argument("--cambiar", action="append", default=[], metavar="CLAVE=VALOR", help="cuerpo: abajo=falda, calzado=zapatos, color_abajo=#334455…")
    p.add_argument("--aprobar", action="store_true", help="cuerpo: dar por bueno lo inferido")
    p.add_argument("--variantes", default="3d2d", help="3d: 3d2d,3d (el 3D realista usa Blender)")
    p.add_argument("--pose", help="prueba2: una pose por nombre (--listar-poses)")
    p.add_argument("--posiciones", help="prueba2: JSON {punto: [x, y]} — sin imagen")
    p.add_argument("--listar-poses", action="store_true")
    p.add_argument("--giro", type=float, default=0.0, help="grados alrededor del personaje")
    p.add_argument("--subida", type=float, default=0.0, help="cámara más arriba (grados)")
    p.add_argument("--zoom", type=float, default=1.0)
    p.add_argument("--dimensiones", help="3d2d,2d,3d")
    p.add_argument("--que", default="ropa", help="vestir: ropa,pelo,…")
    p.add_argument("--nombre")
    p.add_argument("--estilo", default="natural", choices=["natural", "anime", "anime_3", "pose_a_pose", "cartoon"])
    p.add_argument("--movimientos", help="prueba3: respirar,saludar,caminar")
    p.add_argument("--segundos", type=float, default=3.0)
    p.add_argument("--video", help="prueba3: video de referencia del movimiento")
    p.add_argument("--veces", type=int, help="prueba3: regeneraciones seguidas que tienen que salir bien")
    p.add_argument("--json", action="store_true")

    q = add("ojos", orden_ojos, "modelos de visión locales: estado · descargar (con huella verificada)")
    q.add_argument("accion", choices=["estado", "descargar"])
    q.add_argument("herramientas", nargs="*", help="por defecto, todas las recomendadas")
    q.add_argument("--json", action="store_true")


def _decir(a, datos: dict, lineas: list) -> int:
    if getattr(a, "json", False):
        print(json.dumps(datos, ensure_ascii=False, indent=1, default=str))
    else:
        for l in lineas:
            print(l)
    return 0 if datos.get("ok", True) else 1


def _aviso(m, *_):
    print(f"  {m}", flush=True)


def _corrida(a) -> Path:
    if not a.objetivo:
        raise UserError("falta la corrida: mirá las que hay con «kernel academia ver»")
    p = Path(a.objetivo)
    if not p.exists():
        p = paths.sub("academia") / a.objetivo
    if not (p / "estado.json").exists():
        raise UserError(f"{a.objetivo}: no es una corrida de la Academia")
    return p


def corridas() -> list:
    base = paths.sub("academia")
    out = []
    for ep in sorted(base.glob("*/estado.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            e = read_json(ep)
        except (OSError, ValueError):
            continue
        c = ep.parent
        ultimo = next((h for h in reversed(e.get("historia", [])) if "parecido_pct" in h), {})
        out.append({"corrida": c.name, "carpeta": str(c), "estado": e.get("estado"), "nivel": e.get("nivel"), "modo": e.get("modo"),
                    "parecido_pct": ultimo.get("parecido_pct"), "3d": (c / "3d" / "escena" / "escena.json").exists(), "cuerpo": (e.get("cuerpo") or {}).get("recortado")})
    return out


def orden_academia(a) -> int:
    accion = a.accion
    if accion == "entrenar":
        from . import division
        if not a.objetivo or not Path(a.objetivo).is_file():
            raise UserError("entrenar necesita una imagen: kernel academia entrenar mi_personaje.png --division estilo")
        r = division.entrenar(a.objetivo, a.division, carpeta=a.carpeta, texto=a.texto, idioma=a.idioma, buscar_red=not a.sin_buscar, ojos=not a.sin_ojos, aviso=_aviso)
        lineas = [f"Estado: {r['estado']} (nivel {r['nivel']}), parecido {r.get('parecido_pct')} %"]
        lineas += [f"{k}: {'✓' if v.get('ok') else '✗ ' + str(v.get('falta', ''))}" for k, v in r["resultados"].items()]
        return _decir(a, {"ok": r["estado"] == "aprobado", **r}, lineas)
    if accion == "memoria":
        from . import division
        entradas = division.buscar(a.objetivo or "")
        return _decir(a, {"ok": True, "entradas": entradas},
                      [f"{e['cuando']}  {e['corrida']}  {e['division']}  {e.get('estado')}  {e.get('parecido_pct')} %" for e in entradas] or ["La memoria técnica está vacía."])
    if accion == "mejorar":
        from . import mejora
        if a.deshacer:
            return _decir(a, {"ok": mejora.deshacer()}, ["Último ajuste deshecho (si había)."])
        hechas = [mejora.ronda(aviso=_aviso) for _ in range(max(1, a.rondas))]
        if not a.sin_buscar:
            mejora.leer_mas()
        n = sum(bool(x["adoptado"]) for x in hechas)
        return _decir(a, {"ok": True, "rondas": hechas}, [f"{len(hechas)} rondas, {n} ajustes adoptados (error actual {hechas[-1]['error']} ΔE)"])
    if accion == "aprender":
        from . import escalera, informe, niveles
        if not a.objetivo or not Path(a.objetivo).is_file():
            raise UserError("aprender necesita una imagen: kernel academia aprender mi_personaje.png")
        e = escalera.Escalera(a.objetivo, carpeta=a.carpeta, ojos=not a.sin_ojos, texto=a.texto, idioma=a.idioma, buscar=not a.sin_buscar, aviso=_aviso)
        estado = e.correr(hasta=a.hasta or niveles.FINAL)
        hoja = informe.hoja(e.carpeta)
        datos = {"ok": estado["estado"] in ("aprobado", "en curso"), "estado": estado["estado"], "nivel": estado["nivel"], "carpeta": str(e.carpeta),
                 "hoja_de_niveles": str(hoja), "motivo": estado.get("motivo"), "cuerpo": estado.get("cuerpo")}
        lineas = [f"Estado: {estado['estado']} (nivel {estado['nivel']})", f"Corrida: {e.carpeta}", f"Hoja de niveles: {hoja}"]
        if estado.get("motivo"):
            lineas.append(f"Motivo: {estado['motivo']}")
        if (estado.get("cuerpo") or {}).get("recortado"):
            lineas.append(f"Cuerpo completado (inferido): {e.carpeta / estado['cuerpo']['imagen']} — corregilo con «kernel academia cuerpo {e.carpeta.name} --cambiar …»")
        return _decir(a, datos, lineas)
    if accion == "ver":
        if a.objetivo:
            run = _corrida(a)
            estado = read_json(run / "estado.json")
            return _decir(a, {"ok": True, **{k: v for k, v in estado.items() if k != "historia"}, "vueltas": len(estado.get("historia", []))},
                          [json.dumps({k: v for k, v in estado.items() if k not in ("historia", "aprendido")}, ensure_ascii=False, indent=1)])
        lista = corridas()
        return _decir(a, {"ok": True, "corridas": lista}, [f"{c['corrida']:<34} {c['estado']:<10} nivel {c['nivel']}  {c['parecido_pct'] or ''}%" + ("  3D" if c["3d"] else "")
                                                           for c in lista] or ["No hay corridas: kernel academia aprender IMAGEN"])
    if accion == "niveles":
        from . import informe
        ruta = informe.hoja(_corrida(a))
        return _decir(a, {"ok": True, "hoja": str(ruta)}, [str(ruta)])
    if accion == "cuerpo":
        return _cuerpo(a)
    if accion == "3d":
        from .tresde import modelar
        r = modelar.modelar(_corrida(a), variantes=tuple(v.strip() for v in a.variantes.split(",") if v.strip()), ojos=not a.sin_ojos, godot=True, aviso=_aviso)
        v = r.get("variantes", {})
        ok = all(x.get("verde") for x in v.values()) if v else False
        lineas = [f"{k}: {'en verde' if x.get('verde') else 'no pasa todavía'} (parecido {x.get('parecido_pct')} %)" for k, x in v.items()]
        return _decir(a, {"ok": ok, **r}, lineas)
    if accion == "hoja":
        from . import hoja
        r = hoja.hoja(_corrida(a), nombre=a.nombre or "personaje")
        return _decir(a, {"ok": True, **r}, [f"Hoja del personaje: {r.get('hoja') or (_corrida(a) / 'hoja' / 'hoja.png')}"])
    if accion == "prueba2":
        from . import posar, prueba2
        if a.listar_poses:
            return _decir(a, {"ok": True, "poses": sorted(posar.POSES)}, [", ".join(sorted(posar.POSES))])
        posiciones = read_json(Path(a.posiciones)) if a.posiciones else None
        r = prueba2.prueba2(_corrida(a), pose=a.pose, posiciones=posiciones, giro=a.giro, subida=a.subida, zoom=a.zoom,
                            dimensiones=tuple((a.dimensiones or "3d2d,2d").split(",")), nombre=a.nombre, aviso=_aviso)
        lineas = ["Prueba 2: " + ("en verde" if r["ok"] else "no pasa") + " · " + ", ".join(f"{k} {'✓' if v else '✗'}" for k, v in r["puertas"].items())]
        lineas += [f"{k}: {v}" for k, v in r["imagenes"].items()]
        return _decir(a, r, lineas)
    if accion == "vestir":
        from . import vestir
        if not a.otro:
            raise UserError("vestir necesita dos corridas: kernel academia vestir QUIEN DE_QUIEN_LA_ROPA")
        otro = a.otro if Path(a.otro).exists() else str(paths.sub("academia") / a.otro)
        r = vestir.vestir(_corrida(a), otro, que=tuple(a.que.split(",")), nombre=a.nombre, dimensiones=tuple((a.dimensiones or "3d2d,2d").split(",")), aviso=_aviso)
        return _decir(a, r, ["Cambio: " + ("en verde" if r.get("ok") else "no pasa")] + [f"{k}: {v}" for k, v in r.get("imagenes", {}).items()])
    # prueba3
    from . import animar, prueba3
    dims = tuple(a.dimensiones.split(",")) if a.dimensiones else None
    movs = tuple(a.movimientos.split(",")) if a.movimientos else animar.MOVIMIENTOS
    mas = {"segundos": a.segundos}
    r = prueba3.prueba3(_corrida(a), ojos=not a.sin_ojos, variantes=tuple(v.strip() for v in a.variantes.split(",") if v.strip()), dimensiones=dims, estilo=a.estilo,
                        movimientos=movs, video=a.video, veces=a.veces or prueba3.REPETICIONES, aviso=_aviso, **mas)
    g, an = r["desde_cero"], r.get("animacion") or {}
    lineas = [f"Regeneración desde cero: {'✓' if g['ok'] else '✗'}"]
    lineas += [f"{k}: {'✓' if v.get('ok') else '✗ ' + v.get('omitido', '')}" for k, v in (an.get("clips") or {}).items()]
    if an.get("juego"):
        j = an["juego"]["godot"]
        lineas.append(f"Godot: {'no probado: ' + j.get('motivo', '') if not j.get('probado') else str(j.get('tests')) + ' pruebas, ' + str(j.get('fallas')) + ' fallas'}")
    return _decir(a, r, lineas)


def _cuerpo(a) -> int:
    from . import escalera
    run = _corrida(a)
    estado = read_json(run / "estado.json")
    if estado.get("estado") != "aprobado":
        raise UserError("el cuerpo se completa después de aprobar la escalera")
    cuerpo = estado.get("cuerpo") or {}
    if a.cambiar:
        elecciones = {}
        for par in a.cambiar:
            if "=" not in par:
                raise UserError(f"--cambiar espera clave=valor, no «{par}»")
            k, v = par.split("=", 1)
            elecciones[k.strip()] = v.strip()
        import numpy as np
        from PIL import Image
        ref = next((run / "referencia").iterdir())
        e = escalera.Escalera(ref, carpeta=run, ojos=not a.sin_ojos, texto=a.texto, idioma=a.idioma, buscar=not a.sin_buscar, elecciones=elecciones, aviso=_aviso)
        with Image.open(run / "entrega" / "resultado.png") as im:
            dibujo = np.asarray(im.convert("RGB"))
        cuerpo = e.completar_cuerpo(estado, dibujo, estado.get("modo", "pintado"))
        cuerpo["elegido_por_vos"] = sorted(elecciones)
        estado["cuerpo"] = cuerpo
    if a.aprobar:
        estado["cuerpo"] = {**cuerpo, "aprobado": True}
    write_json(run / "estado.json", estado)
    cuerpo = estado.get("cuerpo") or {}
    info = read_json(run / "cuerpo" / "inferencia.json") if (run / "cuerpo" / "inferencia.json").exists() else {}
    lineas = [f"Recortada: {'sí' if cuerpo.get('recortado') else 'no (ya estaba de cuerpo completo)'}"]
    if cuerpo.get("recortado"):
        at = info.get("atuendo", {})
        for k in ("abajo", "calzado"):
            if at.get(k):
                lineas.append(f"  {k}: {at[k].get('prenda')} (alternativas: {', '.join(at[k].get('alternativas', []))}) · color {at[k].get('color')}")
        lineas.append(f"  imagen: {run / cuerpo['imagen']}" + (" · aprobado" if cuerpo.get("aprobado") else " · sin aprobar"))
    return _decir(a, {"ok": True, "cuerpo": cuerpo, "inferencia": info}, lineas)


def orden_ojos(a) -> int:
    from ..ojos import catalogo, sesion
    nombres = a.herramientas or list(catalogo.CATALOGO)
    if a.accion == "descargar":
        vistos: dict = {}

        def avance(h, archivo, hecho, total):
            paso = int(10 * hecho / max(1, total))
            if vistos.get(archivo) != paso:
                vistos[archivo] = paso
                print(f"  {h}: {archivo} {hecho / 1e6:.0f}/{total / 1e6:.0f} MB", flush=True)

        res = catalogo.descargar(nombres if a.herramientas else None, aviso=None if a.json else avance)
        mal = [k for k, v in res.items() if any(estado not in ("ok", "sin huella") for estado in v.values())]
        return _decir(a, {"ok": not mal, "resultado": res, "carpeta": str(catalogo.carpeta())},
                      [f"Modelos en {catalogo.carpeta()}"] + [f"  {k}: {'✓' if k not in mal else '✗ ' + str(res[k])}" for k in res])
    filas = [{"herramienta": k, "presente": catalogo.presente(k), "disponible": sesion.disponible(k), "uso": catalogo.CATALOGO[k]["use"],
              "licencia_codigo": catalogo.CATALOGO[k]["code_license"], "licencia_pesos": catalogo.CATALOGO[k]["weights_license"]} for k in nombres if k in catalogo.CATALOGO]
    return _decir(a, {"ok": True, "carpeta": str(catalogo.carpeta()), "ojos": filas},
                  [f"Carpeta: {catalogo.carpeta()}"] + [f"  {f['herramienta']:<16} {'listo' if f['disponible'] else ('descargado' if f['presente'] else 'falta')}  {f['uso']}" for f in filas])
