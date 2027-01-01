"""La escalera completa. El visor tiene la referencia; el alumno dibuja; el juez decide. No se entrega nada hasta que el nivel a ciegas sale todo en verde.

Si un nivel no pasa: se muestra la referencia solo para reconocer errores, el juez dice si faltan (sin decir dónde), el alumno decide de qué nivel vienen,
los corrige todos y vuelve a subir desde ahí. Todo queda guardado y se puede reanudar."""
from __future__ import annotations

import hashlib
import os
import shutil
import time
from pathlib import Path

import numpy as np

from .. import aislado
from ..core import paths
from ..core.jsonio import read_json, write_json
from . import cuerpo, diagnostico, mejora, niveles, observar, sello
from .alumno import Alumno
from .cerebro import Cerebro
from .cuaderno import Cuaderno
from .lienzo import firma
from .visor import abrir

VERSION = 1
MAX_SIN_PROGRESO = 3                 # el mismo nivel con exactamente los mismos errores: está trabado (se informa; se puede reanudar)


def _guardar_png(ruta: Path, img: np.ndarray) -> str:
    from PIL import Image
    ruta.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(img).save(ruta)
    return str(ruta)


class Escalera:
    def __init__(self, referencia, *, carpeta=None, cerebro: Cerebro | None = None, ojos: bool = True, aparte: bool | None = None,
                 alumno: Alumno | None = None, aviso=None, limpiar: bool = True, texto: str = "", idioma: str = "es", buscar: bool = True,
                 elecciones: dict | None = None, pasos: tuple | None = None):
        self.pasos = tuple(pasos) if pasos else tuple(range(1, niveles.FINAL + 1))
        if self.pasos != tuple(sorted(set(self.pasos))) or self.pasos[-1] != niveles.FINAL or self.pasos[0] < 1:
            raise ValueError("los pasos van de menor a mayor y terminan siempre a ciegas")
        origen = Path(referencia)
        datos = origen.read_bytes()
        self.firma_ref = hashlib.sha256(datos).hexdigest()
        self.carpeta = Path(carpeta) if carpeta else paths.sub("academia") / f"{paths.safe_name(origen.stem)}-{self.firma_ref[:10]}"
        destino = self.carpeta / "referencia" / paths.safe_name(origen.name)
        if not destino.exists():
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(origen, destino)
            destino.chmod(0o444)                                   # el original del usuario no se toca; esta copia tampoco
        self.ref = destino
        self.cerebro = cerebro if cerebro is not None else Cerebro()
        self.alumno = alumno or Alumno(self.cerebro, ojos=ojos, pasadas=mejora.pasadas())
        self.ojos, self.aparte, self.limpiar = ojos, aparte, limpiar
        self.texto, self.idioma, self.buscar, self.elecciones = texto, idioma, buscar, dict(elecciones or {})
        self.aviso = aviso or (lambda *_: None)

    def _es_trampa(self, ruta: str) -> bool:
        """Abrir cualquier imagen, o algo de la carpeta de la referencia, mientras rinde."""
        prohibida = os.path.realpath(self.carpeta / "referencia")
        real = os.path.realpath(ruta)
        return ruta.lower().endswith(aislado.IMG) or real == prohibida or real.startswith(prohibida + os.sep)

    # ----------------------------------------------------------------------------------------------- estado
    def _cargar(self, info) -> tuple:
        ep, cp = self.carpeta / "estado.json", self.carpeta / "cuaderno.json"
        if ep.exists() and cp.exists():
            estado = read_json(ep)
            if estado.get("firma_ref") == self.firma_ref and estado.get("version") == VERSION:
                return estado, Cuaderno.de_dict(read_json(cp))
        estado = {"version": VERSION, "firma_ref": self.firma_ref, "estado": "en curso", "nivel": self.pasos[0], "pasos": list(self.pasos), "vuelta": 0, "historia": [], "modo": info["modo"],
                  "size": info["size"]}
        return estado, Cuaderno(info["size"], info["modo"])

    def _guardar(self, estado, cu) -> None:
        write_json(self.carpeta / "estado.json", estado)
        write_json(self.carpeta / "cuaderno.json", cu.a_dict(), indent=None)

    # ----------------------------------------------------------------------------------------------- correr
    def correr(self, *, hasta: int = niveles.FINAL) -> dict:
        visor = abrir(self.ref, limpiar=self.limpiar, ojos=self.ojos, aparte=self.aparte)
        try:
            info = visor.info()
            estado, cu = self._cargar(info)
            if estado["estado"] == "aprobado":
                return estado
            estado["estado"] = "en curso"
            estado["pasos"] = list(self.pasos)
            if estado["nivel"] not in self.pasos:
                estado["nivel"] = max((p for p in self.pasos if p <= estado["nivel"]), default=self.pasos[0])
            repetidos: dict = {}
            while estado["nivel"] <= hasta:
                self._vuelta(visor, estado, cu, repetidos)
                self._guardar(estado, cu)
                if estado["estado"] != "en curso":
                    break
            if estado["estado"] == "aprobado":
                self._cerrar_aprobado(visor, estado, cu)
            self._guardar(estado, cu)
            return estado
        finally:
            visor.cerrar()

    def _vuelta(self, visor, estado, cu, repetidos) -> None:
        nivel = int(estado["nivel"])
        cfg = visor.empezar(nivel)
        estado["vuelta"] += 1
        vuelta = estado["vuelta"]
        self.aviso(f"nivel {nivel} ({cfg['nombre']}), vuelta {vuelta}")
        t = time.time()
        with aislado.auditar_aperturas(vigiladas=[self.ref]) as abiertos:
            dibujo, hecho = self.alumno.rendir(cfg, visor, cu)
        trampas = [p for p in abiertos if self._es_trampa(p)]
        entrada = {"vuelta": vuelta, "nivel": nivel, "nombre": cfg["nombre"], "hecho": hecho, "segundos": round(time.time() - t, 2)}
        estado["historia"].append(entrada)
        if trampas:
            entrada["trampa"] = trampas
            estado["estado"] = "trampa"
            self.aviso("el alumno intentó abrir una imagen: examen anulado")
            return
        miradas = visor.bitacora()[-1]["miradas"]
        entrada["miradas"] = sum(1 for m in miradas if m["tipo"] in ("ventana", "vistazo"))
        entrada["registro"] = miradas
        v = visor.juzgar(dibujo)
        entrada.update({"verde": v["verde"], "puertas": v["puertas"], "cifras": v["cifras"], "parecido_pct": v["parecido_pct"],
                        "dibujo": str(Path("niveles") / f"v{vuelta:02d}_nivel{nivel}.png")})
        _guardar_png(self.carpeta / entrada["dibujo"], dibujo)
        self.aviso(f"  parecido {v['parecido_pct']} %" + (" · todo en verde" if v["verde"] else " · no pasa"))
        if v["verde"]:
            entrada["errores"] = {"cajas": 0}
            if nivel >= niveles.FINAL:
                estado["estado"] = "aprobado"
                return
            estado["nivel"] = self.pasos[self.pasos.index(nivel) + 1]
            return
        # no pasó: reconocer errores (la referencia se muestra solo para eso)
        ref = visor.revelar()
        cajas = self.alumno.reconocer(ref, dibujo, cu.modo)
        falta = visor.faltan(cajas)
        falta_primera = falta
        for _ in range(3):
            if not falta:
                break
            self.aviso(f"  el juez dice que faltan {falta} píxeles equivocados sin reconocer")
            cajas = cajas + diagnostico.cajas_de(diagnostico.error_mask(ref, dibujo, cu.modo), junta=2)
            falta = visor.faltan(cajas)
        mal = diagnostico.error_mask(ref, dibujo, cu.modo)
        origen = diagnostico.origen(cu, mal, nivel)
        if nivel >= niveles.FINAL and len(self.pasos) > 1:
            origen = min(origen, self.pasos[-2])             # a ciegas no hay nada que mirar: vuelve atrás
        origen = max((p for p in self.pasos if p <= origen), default=self.pasos[0])
        corregidos = self.alumno.corregir(cu, ref, nivel=origen)
        entrada["errores"] = {"cajas": len(cajas), "pixeles": int(mal.sum()), "sin_reconocer_al_principio": int(falta_primera), "sin_reconocer": int(falta),
                              "origen": origen, "corregidos": int(corregidos)}
        _guardar_png(self.carpeta / "niveles" / f"v{vuelta:02d}_nivel{nivel}_errores.png", _resaltar(dibujo, mal))
        clave = hashlib.sha256(bytes([nivel]) + np.packbits(mal).tobytes() + dibujo.tobytes()).hexdigest()
        repetidos[clave] = repetidos.get(clave, 0) + 1
        if repetidos[clave] >= MAX_SIN_PROGRESO:
            estado["estado"] = "atascado"
            estado["motivo"] = f"tres veces los mismos errores en el nivel {nivel}: " + ", ".join(k for k, ok in v["puertas"].items() if ok is not True)
            return
        estado["nivel"] = origen

    # ----------------------------------------------------------------------------------------------- al aprobar
    def _cerrar_aprobado(self, visor, estado, cu) -> None:
        dibujo = cu.dibujar()
        entrega = self.carpeta / "entrega"
        _guardar_png(entrega / "resultado.png", dibujo)
        estado["entrega"] = "entrega/resultado.png"
        estado["firma_dibujo"] = firma(dibujo)
        estado["cuaderno"] = {**cu.tamano(), **cu.validar()}
        etapas = []
        for i, e in enumerate(cu.etapas_usadas()):
            p = self.carpeta / "etapas" / f"{i + 1:02d}_{e}.png"
            _guardar_png(p, cu.dibujar(hasta=e))
            etapas.append(str(p.relative_to(self.carpeta)))
        estado["etapas"] = etapas
        estado["sello"] = sello.sellar(cu, self.ref, estado["firma_dibujo"], trabajo=self.carpeta / "sello")
        if not estado["sello"]["ok"] or not estado["cuaderno"]["ok"]:
            estado["estado"] = "rechazado"
            estado["motivo"] = "el sello sin la referencia falló" if not estado["sello"]["ok"] else "; ".join(estado["cuaderno"]["problemas"])
            (entrega / "resultado.png").unlink(missing_ok=True)
            return
        estado["aprendido"] = self.cerebro.aprender(self.firma_ref, self.alumno.reflexionar(cu))
        write_json(entrega / "cuaderno.json", cu.a_dict(), indent=None)
        self.cerebro.recordar_caso(self.firma_ref, str(entrega / "cuaderno.json"), estado["firma_dibujo"])
        self.completar_cuerpo(estado, dibujo, cu.modo)

    def completar_cuerpo(self, estado, dibujo, modo: str) -> dict:
        """Siempre de cuerpo completo: si la referencia estaba cortada se completa desde SU dibujo; si no, se aprenden sus proporciones."""
        obs = observar.observar(dibujo, modo=modo, ojos=self.ojos)
        if not obs["puntos"]:
            estado["cuerpo"] = {"omitido": "no vi un cuerpo (sin puntos): no hay nada que completar"}
            return estado["cuerpo"]
        corte = cuerpo.recorte(obs["figura"], obs["puntos"])
        if not corte["recortado"]:
            prop = cuerpo.proporciones(obs["figura"], obs["puntos"], nivel="completo")
            if prop["origen_piernas"] == "medido en la imagen":
                self.cerebro.aprender_proporciones(self.firma_ref, prop["cabeza_relativa"], prop["piernas_en_hombros"], prop["torso_en_hombros"])
            estado["cuerpo"] = {"recortado": False, "proporciones": prop}
            return estado["cuerpo"]
        self.aviso(f"cuerpo completo: la referencia llega hasta {corte['nivel']}; completando lo que falta")
        res = cuerpo.completar(dibujo, obs=obs, texto=self.texto, idioma=self.idioma, elecciones=self.elecciones, modo=modo, ojos=self.ojos, buscar=self.buscar,
                               cerebro=self.cerebro)
        cuerpo.guardar(res, self.carpeta / "cuerpo")
        estado["cuerpo"] = {"recortado": True, "nivel": corte["nivel"], "imagen": "cuerpo/cuerpo_completo.png", "ok": res["controles"]["ok"],
                            "controles": res["controles"]["controles"]}
        if not res["controles"]["ok"]:
            self.aviso("  el cuerpo completo no pasa los controles de coherencia: queda marcado para revisar")
        return estado["cuerpo"]


def _resaltar(img: np.ndarray, mal: np.ndarray) -> np.ndarray:
    out = (img.astype(np.float32) * 0.35).astype(np.uint8)
    out[mal] = (255, 0, 255)
    return out
