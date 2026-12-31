"""Las órdenes `kernel modelo estado|descargar|probar`."""
from __future__ import annotations

import json


def registrar(add) -> None:
    p = add("modelo", orden_modelo, "modelo de lenguaje local (solo texto): estado · descargar (huella verificada) · probar TEXTO")
    p.add_argument("accion", choices=["estado", "descargar", "probar"])
    p.add_argument("texto", nargs="?", default="")
    p.add_argument("--json", action="store_true")


def orden_modelo(a) -> int:
    from . import modelo as M

    if a.accion == "descargar":
        visto = [-1]

        def avance(hecho, total):
            paso = int(20 * hecho / max(1, total))
            if paso != visto[0]:
                visto[0] = paso
                print(f"  {hecho / 1e6:.0f}/{total / 1e6:.0f} MB", flush=True)

        print(f"{M.MODELO['nombre']} ({M.MODELO['bytes'] / 1e9:.1f} GB, {M.MODELO['licencia_pesos']})", flush=True)
        M.descargar(aviso=None if a.json else avance)
    if a.accion == "probar":
        if not a.texto.strip():
            print("falta el texto: kernel modelo probar \"un juego de…\"")
            return 1
        r = M.partir(a.texto)
        if a.json:
            print(json.dumps(r, ensure_ascii=False, indent=1))
        else:
            print(f"por {r['via']}" + (f" ({r['aviso']})" if r["aviso"] else ""))
            for i in r["ideas"]:
                print(f"  {i['area']:<11} {i['cita']}")
        return 0
    e = M.estado()
    if a.json:
        print(json.dumps(e, ensure_ascii=False, indent=1))
    else:
        print(f"{e['modelo']}: {'descargado' if e['modelo_presente'] else 'falta (kernel modelo descargar)'}")
        print(f"motor llama-server: {e['motor'] or 'no está en esta instalación'}")
        print("listo" if e["listo"] else "sin modelo local: los pedidos se interpretan con reglas y diccionario")
    return 0
