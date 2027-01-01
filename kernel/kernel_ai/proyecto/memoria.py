"""El estado durable de un proyecto (04 §2 y §3): requisitos con identificador y origen, decisiones, referencias, tareas, pruebas, cambios y cierre.

Un mensaje nunca borra lo anterior. Corregir un requisito deja la versión vieja como «reemplazado». «Completado» exige que los criterios se cumplan con evidencia."""
from __future__ import annotations

import re
import shutil
import threading
import time
import uuid
from pathlib import Path

from ..core import jsonio, paths
from ..lengua import modelo
from . import cuestionario as Q, bloques
from . import referencias as R

MODOS = ("guiado", "pedido")
ESTADOS_PROYECTO = ("activo", "pausado", "completado")
ESTADOS_TAREA = ("pendiente", "en_curso", "hecha", "bloqueada")
ARCHIVOS = {"manifest": {}, "requisitos": [], "decisiones": [], "cuestionario": {}, "referencias": [], "investigacion": [], "tareas": [], "recursos": [],
            "pruebas": [], "mensajes": [], "cambios": []}
# qué trabajo habilita cada área apenas hay algo dicho: la producción empieza antes de terminar el cuestionario (04 §4.4)
TAREAS_DE = {"juego": "Documento de diseño del juego", "personaje": "Diseño del personaje", "entorno": "Hoja de mundo y escenario", "objeto": "Objetos del mundo",
             "mecanica": "Especificación de mecánicas", "interfaz": "Interfaz y menús", "audio": "Música y sonidos", "estilo": "Guía de estilo visual",
             "plataforma": "Exportación y controles"}
CRITERIOS = ("mecanicas", "contenido", "recursos", "abre_en_godot", "pruebas", "errores_criticos", "exportacion", "documentacion")
_candado = threading.RLock()


def _ahora() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def carpeta_raiz(home: Path | None = None) -> Path:
    return (Path(home) if home else paths.home()) / "juegos"


class Proyecto:
    def __init__(self, carpeta: Path):
        self.carpeta = Path(carpeta)
        if not (self.carpeta / "manifest.json").is_file():
            raise ValueError("no existe ese proyecto")

    # ---------------------------------------------------------------- archivos
    @classmethod
    def crear(cls, titulo: str, modo: str, home: Path | None = None) -> "Proyecto":
        if modo not in MODOS:
            raise ValueError("modo: guiado o pedido")
        pid = uuid.uuid4().hex[:12]
        d = carpeta_raiz(home) / pid
        d.mkdir(parents=True)
        for nombre, vacio in ARCHIVOS.items():
            jsonio.write_json(d / f"{nombre}.json", vacio)
        jsonio.write_json(d / "manifest.json", {"id": pid, "titulo": (titulo or "").strip()[:120] or "Juego sin título", "modo": modo, "estado": "activo",
                                                "creado": _ahora(), "actualizado": _ahora(), "plataformas": [], "revision": 1, "criterios": {}})
        p = cls(d)
        p._cambio("proyecto creado", "persona")
        return p

    @classmethod
    def abrir(cls, pid: str, home: Path | None = None) -> "Proyecto":
        if not re.fullmatch(r"[0-9a-f]{12}", pid or ""):
            raise ValueError("identificador de proyecto inválido")
        return cls(carpeta_raiz(home) / pid)

    @staticmethod
    def listar(home: Path | None = None) -> list[dict]:
        raiz = carpeta_raiz(home)
        out = [jsonio.read_json(f) for f in raiz.glob("*/manifest.json")] if raiz.is_dir() else []
        return sorted(out, key=lambda m: m["actualizado"], reverse=True)

    def leer(self, nombre: str):
        return jsonio.read_json(self.carpeta / f"{nombre}.json")

    def _escribir(self, nombre: str, dato) -> None:
        jsonio.write_json(self.carpeta / f"{nombre}.json", dato)
        if nombre != "manifest":
            m = self.leer("manifest")
            m["actualizado"] = _ahora()
            jsonio.write_json(self.carpeta / "manifest.json", m)

    def _cambio(self, que: str, quien: str, **mas) -> None:
        c = self.leer("cambios")
        c.append({"id": f"CAM-{len(c) + 1:04d}", "cuando": _ahora(), "quien": quien, "que": que, **mas})
        jsonio.write_json(self.carpeta / "cambios.json", c)

    def punto_de_control(self, motivo: str) -> str:
        """Copia del estado antes de un cambio grande, para poder volver."""
        base = self.carpeta / "puntos"
        n = len(list(base.glob("P*"))) + 1 if base.is_dir() else 1
        destino = base / f"P{n:03d}"
        destino.mkdir(parents=True)
        for nombre in ARCHIVOS:
            shutil.copy2(self.carpeta / f"{nombre}.json", destino / f"{nombre}.json")
        self._cambio(f"punto de control: {motivo}", "kernel", punto=destino.name)
        return destino.name

    def volver(self, punto: str) -> None:
        origen = self.carpeta / "puntos" / punto
        if not re.fullmatch(r"P\d{3}", punto) or not origen.is_dir():
            raise ValueError("no existe ese punto de control")
        with _candado:
            self.punto_de_control(f"antes de volver a {punto}")
            for nombre in ARCHIVOS:
                if nombre != "cambios":
                    shutil.copy2(origen / f"{nombre}.json", self.carpeta / f"{nombre}.json")
            self._cambio(f"se volvió a {punto}", "persona")

    # ---------------------------------------------------------------- lo que dice la persona
    def decir(self, texto: str, seccion: str | None = None, partir=None, clave: str | None = None) -> dict:
        """Registra un mensaje entero y lo convierte en requisitos, referencias y tareas. -> qué se entendió."""
        texto = (texto or "").strip()
        if not texto or len(texto) > 2_000_000:
            raise ValueError("el mensaje está vacío o pasa los 2.000.000 de caracteres")
        if seccion is not None:
            Q.seccion(seccion)
        partido = (partir or modelo.partir)(texto)                      # puede tardar: va fuera del candado
        if clave is not None:                                            # el bloque dice de qué habla: manda sobre lo deducido
            area, seccion = bloques.PALABRAS[clave][0], seccion or bloques.PALABRAS[clave][1]
            partido = {**partido, "ideas": [{**i, "area": area} for i in partido["ideas"]]}
        with _candado:
            man = self.leer("manifest")
            if man["estado"] == "completado":
                self.reabrir("llegó un mensaje nuevo")
            mensajes = self.leer("mensajes")
            mid = f"M-{len(mensajes) + 1:04d}"
            mensajes.append({"id": mid, "cuando": _ahora(), "seccion": seccion, "texto": texto})
            self._escribir("mensajes", mensajes)
            reqs = self.leer("requisitos")
            vistos = {r["texto"].lower() for r in reqs if r["estado"] == "vigente"}
            nuevos = []
            for idea in partido["ideas"]:
                if idea["cita"].lower() in vistos:                     # repetir algo no lo duplica
                    continue
                vistos.add(idea["cita"].lower())
                sec = seccion if seccion and idea["area"] in Q.seccion(seccion)["areas"] else Q.seccion_de(idea["area"])
                r = {"id": f"REQ-{len(reqs) + 1:04d}", "texto": idea["cita"], "area": idea["area"], "seccion": sec, "origen": mid, "estado": "vigente",
                     "interpretado_por": idea["por"], "historia": []}
                if clave:
                    r["palabra"] = clave
                reqs.append(r)
                nuevos.append(r)
            self._escribir("requisitos", reqs)
            refs = self._referencias(R.interpretar(texto), mid)
            self._responder(seccion, nuevos, mid)
            tareas = self._planear()
            self._cambio(f"{mid}: {len(nuevos)} requisitos nuevos", "persona")
        recuperar = bloques.recuperar(texto, clave)
        if recuperar:
            with _candado:
                self._escribir("recuperar", (self.recuperar() + [{**x, "origen": mid} for x in recuperar])[-2000:])
        return {"mensaje": mid, "recuperar": recuperar, "requisitos": nuevos, "referencias": refs, "tareas_nuevas": tareas, "via": partido["via"], "aviso": partido["aviso"]}

    def recuperar(self) -> list:
        """Lo que la persona pidió recuperar (los juegos creados antes de 0.6 no tienen el archivo: es lo mismo que vacío)."""
        f = self.carpeta / "recuperar.json"
        return jsonio.read_json(f) if f.is_file() else []

    def bloque(self, palabra: str, texto: str, imagenes: list | None = None) -> dict:
        """Un bloque con palabra clave y las imágenes que se le adjuntaron (por número)."""
        k = bloques.palabra(palabra)
        if k is None:
            raise ValueError(f"palabra clave desconocida: {palabra!r}")
        nums = [int(n) for n in (imagenes or [])]
        res = self.decir((texto or "").strip() or f"{bloques.PALABRAS[k][2]}: ver las imágenes.", clave=k)
        if nums:
            with _candado:
                refs = self.leer("referencias")
                for r in refs:
                    if r["numero"] in nums:
                        r["palabra"] = k
                        r["uso"] = r["uso"] or bloques.PALABRAS[k][2].lower()
                self._escribir("referencias", refs)
        return res

    def todo(self, texto: str) -> dict:
        """Modo todo en uno: un texto larguísimo se reparte solo entre las palabras clave que tenga como títulos."""
        partes = bloques.repartir(texto)
        if not partes:
            raise ValueError("el texto está vacío")
        total = {"bloques": [], "requisitos": 0, "recuperar": []}
        for k, trozo in partes:
            r = self.decir(trozo, clave=k)
            total["bloques"].append({"palabra": k, "requisitos": len(r["requisitos"]), "caracteres": len(trozo)})
            total["requisitos"] += len(r["requisitos"])
            total["recuperar"] += r["recuperar"]
        return total

    def corregir_referencia(self, numero: int, cambios: dict) -> dict:
        with _candado:
            refs = self.leer("referencias")
            r = next((x for x in refs if x["numero"] == int(numero)), None)
            if r is None:
                raise ValueError("no existe esa imagen")
            for k in ("tomar", "excluir", "uso"):
                if k in cambios:
                    r[k] = str(cambios[k]).strip()[:2000]
            self._escribir("referencias", refs)
        return r

    def corregir(self, rid: str, texto: str | None) -> dict:
        """Cambia (o anula, con `texto=None`) UN requisito; los demás no se tocan y la versión anterior queda en su historia."""
        with _candado:
            reqs = self.leer("requisitos")
            r = next((x for x in reqs if x["id"] == rid), None)
            if r is None:
                raise ValueError("no existe ese requisito")
            self.punto_de_control(f"antes de cambiar {rid}")
            r["historia"].append({"cuando": _ahora(), "texto": r["texto"], "estado": r["estado"]})
            if texto is None:
                r["estado"] = "anulado"
            else:
                if not texto.strip():
                    raise ValueError("el texto no puede quedar vacío")
                r["texto"], r["estado"] = texto.strip(), "vigente"
            self._escribir("requisitos", reqs)
            tareas = self.leer("tareas")
            for t in tareas:                                            # solo lo que dependía de esto vuelve atrás
                if rid in t["requisitos"] and t["estado"] == "hecha":
                    t["estado"], t["evidencia"] = "pendiente", ""
            self._escribir("tareas", tareas)
            self._cambio(f"{rid} {'anulado' if texto is None else 'corregido'}", "persona")
        return r

    def _referencias(self, halladas: list, mid: str) -> list:
        refs = self.leer("referencias")
        por_num = {r["numero"]: r for r in refs}
        for h in halladas:
            r = por_num.get(h["numero"])
            if r is None:
                r = {"numero": h["numero"], "archivo": "", "tomar": "", "excluir": "", "uso": "", "aspectos": [], "origen": []}
                refs.append(r)
                por_num[h["numero"]] = r
            for k in ("tomar", "excluir", "uso"):
                r[k] = h[k] or r[k]
            r["aspectos"] = sorted(set(r["aspectos"]) | set(h["aspectos"]))
            r["origen"].append(mid)
        refs.sort(key=lambda r: r["numero"])
        self._escribir("referencias", refs)
        return [por_num[h["numero"]] for h in halladas]

    def adjuntar(self, nombre: str, datos: bytes, numero: int | None = None) -> dict:
        """Guarda una imagen o archivo con su número visible."""
        if not datos or len(datos) > 64 * 1024 * 1024:
            raise ValueError("el archivo está vacío o pesa más de 64 MB")
        with _candado:
            refs = self.leer("referencias")
            n = numero or max((r["numero"] for r in refs if r["archivo"]), default=0) + 1
            archivo = f"{n:03d}-{paths.safe_name(nombre)}"
            (self.carpeta / "adjuntos").mkdir(exist_ok=True)
            (self.carpeta / "adjuntos" / archivo).write_bytes(datos)
            r = next((x for x in refs if x["numero"] == n), None)
            if r is None:
                r = {"numero": n, "archivo": "", "tomar": "", "excluir": "", "uso": "", "aspectos": [], "origen": []}
                refs.append(r)
            r["archivo"], r["nombre_original"] = archivo, str(nombre)[:160]
            refs.sort(key=lambda x: x["numero"])
            self._escribir("referencias", refs)
            self._cambio(f"referencia {n} adjuntada", "persona")
        return r

    # ---------------------------------------------------------------- cuestionario
    def _responder(self, seccion: str | None, nuevos: list, mid: str) -> None:
        q = self.leer("cuestionario")
        for sid in {r["seccion"] for r in nuevos} | ({seccion} if seccion else set()):
            e = q.setdefault(sid, {"estado": "sin_empezar", "mensajes": []})
            e["mensajes"].append(mid)
            e["estado"] = "respondida" if sid == seccion else ("en_curso" if e["estado"] in ("sin_empezar", "salteada") else e["estado"])
        self._escribir("cuestionario", q)

    def marcar_seccion(self, sid: str, estado: str) -> None:
        Q.seccion(sid)
        if estado not in Q.ESTADOS:
            raise ValueError("estado de sección desconocido")
        with _candado:
            q = self.leer("cuestionario")
            q.setdefault(sid, {"estado": estado, "mensajes": []})["estado"] = estado
            self._escribir("cuestionario", q)

    def secciones(self, lang: str = "es") -> list[dict]:
        q, reqs = self.leer("cuestionario"), self.leer("requisitos")
        return [{**Q.vista(sid, lang), "estado": q.get(sid, {}).get("estado", "sin_empezar"),
                 "requisitos": [r["id"] for r in reqs if r["seccion"] == sid and r["estado"] == "vigente"]} for sid in Q.IDS]

    # ---------------------------------------------------------------- producción
    def _planear(self) -> list:
        reqs, tareas = self.leer("requisitos"), self.leer("tareas")
        por_area = {t["area"]: t for t in tareas}
        nuevas = []
        for area, titulo in TAREAS_DE.items():
            ids = [r["id"] for r in reqs if r["area"] == area and r["estado"] == "vigente"]
            if not ids:
                continue
            t = por_area.get(area)
            if t is None:
                t = {"id": f"T-{len(tareas) + 1:03d}", "area": area, "titulo": titulo, "estado": "pendiente", "requisitos": ids, "evidencia": "", "bloqueo": ""}
                tareas.append(t)
                nuevas.append(t)
            elif set(ids) - set(t["requisitos"]):
                t["requisitos"] = ids
                if t["estado"] == "hecha":                              # llegó algo nuevo para ese trabajo: ya no está hecho
                    t["estado"], t["evidencia"] = "pendiente", ""
        self._escribir("tareas", tareas)
        return nuevas

    def avanzar(self, tid: str, estado: str, evidencia: str = "", bloqueo: str = "") -> dict:
        if estado not in ESTADOS_TAREA:
            raise ValueError("estado de tarea desconocido")
        with _candado:
            tareas = self.leer("tareas")
            t = next((x for x in tareas if x["id"] == tid), None)
            if t is None:
                raise ValueError("no existe esa tarea")
            if estado == "hecha" and not (evidencia and (self.carpeta / evidencia).is_file()):
                raise ValueError("una tarea solo se da por hecha con un archivo de evidencia del proyecto")
            if estado == "bloqueada" and not bloqueo:
                raise ValueError("decí qué la bloquea")
            t.update(estado=estado, evidencia=evidencia, bloqueo=bloqueo)
            self._escribir("tareas", tareas)
        return t

    def decidir(self, que: str, porque: str, propuesta: bool = True, mecanica: str = "") -> dict:
        """Una decisión de Kernel nace como propuesta; pasa a aceptada o rechazada solo cuando la persona lo dice."""
        with _candado:
            d = self.leer("decisiones")
            x = {"id": f"DEC-{len(d) + 1:03d}", "que": que, "porque": porque, "estado": "propuesta" if propuesta else "aceptada", "cuando": _ahora(), "mecanica": mecanica}
            d.append(x)
            self._escribir("decisiones", d)
        return x

    def responder_decision(self, did: str, acepta: bool) -> dict:
        with _candado:
            d = self.leer("decisiones")
            x = next((y for y in d if y["id"] == did), None)
            if x is None:
                raise ValueError("no existe esa decisión")
            x["estado"] = "aceptada" if acepta else "rechazada"
            self._escribir("decisiones", d)
            self._cambio(f"{did} {x['estado']}", "persona")
        return x

    # ---------------------------------------------------------------- cierre y reapertura
    def criterio(self, nombre: str, evidencia: str) -> None:
        if nombre not in CRITERIOS:
            raise ValueError("criterio desconocido")
        if not (evidencia and (self.carpeta / evidencia).is_file()):
            raise ValueError("un criterio se cumple con un archivo de evidencia del proyecto")
        with _candado:
            m = self.leer("manifest")
            m["criterios"][nombre] = evidencia
            self._escribir("manifest", m)

    def falta(self) -> list[str]:
        """Por qué todavía no se puede dar por completado. Lista vacía = se puede."""
        m, tareas, reqs = self.leer("manifest"), self.leer("tareas"), self.leer("requisitos")
        out = []
        if not any(r["estado"] == "vigente" for r in reqs):
            out.append("no hay requisitos")
        out += [f"criterio sin verificar: {c}" for c in CRITERIOS if not (m["criterios"].get(c) and (self.carpeta / m["criterios"][c]).is_file())]
        out += [f"tarea sin terminar: {t['id']} {t['titulo']}" for t in tareas if t["estado"] != "hecha"]
        out += [f"propuesta sin respuesta: {d['id']}" for d in self.leer("decisiones") if d["estado"] == "propuesta"]
        return out

    def completar(self) -> dict:
        with _candado:
            falta = self.falta()
            if falta:
                raise ValueError("todavía no está completo: " + "; ".join(falta[:6]))
            paquete = {nombre: self.leer(nombre) for nombre in ("manifest", "requisitos", "decisiones", "recursos", "pruebas", "tareas")}
            jsonio.write_json(self.carpeta / f"entrega-r{paquete['manifest']['revision']}.json", paquete)
            m = self.leer("manifest")
            m["estado"] = "completado"
            self._escribir("manifest", m)
            self._cambio("proyecto completado", "kernel")
        return paquete

    def reabrir(self, motivo: str) -> None:
        with _candado:
            m = self.leer("manifest")
            if m["estado"] != "completado":
                return
            m.update(estado="activo", revision=m["revision"] + 1, criterios={})     # lo nuevo hay que volver a verificarlo
            self._escribir("manifest", m)
            self._cambio(f"reabierto (revisión {m['revision']}): {motivo}", "persona")

    # ---------------------------------------------------------------- lo que entendí
    def resumen(self) -> dict:
        """El panel «Lo que entendí»: lo vigente, agrupado, sin depender de releer la conversación."""
        m, reqs = self.leer("manifest"), [r for r in self.leer("requisitos") if r["estado"] == "vigente"]
        areas: dict = {}
        for r in reqs:
            areas.setdefault(r["area"], []).append({"id": r["id"], "texto": r["texto"]})
        return {"manifest": m, "areas": areas, "referencias": self.leer("referencias"), "tareas": self.leer("tareas"), "decisiones": self.leer("decisiones"),
                "falta": self.falta(), "mensajes": len(self.leer("mensajes"))}
