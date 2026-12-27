"""Entrenamiento con referencia DECRECIENTE: el modelo (los números de una escena: luces, colores, pelo, rasgos) aprende mirando la referencia en cada intento,
después cada N intentos, después nunca.

- fase «siempre»: cada intento se compara con la referencia; se queda si mejora.
- fase «cada N»: el modelo encadena N cambios elegidos por lo que YA APRENDIÓ (qué perilla bajó el error y para dónde) y recién entonces mira una vez.
- fase «nunca»: no se mira. Lo entregado son los números aprendidos; dibujar con ellos no necesita la imagen.

Solo `Jurado` tiene la referencia: cuenta cada consulta. `render(escena)` recibe únicamente la escena."""
from __future__ import annotations

import copy
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image


@dataclass(frozen=True)
class Perilla:
    """Un número de la escena. `ruta`: claves separadas por punto (índices de lista incluidos); «#0..#2» al final = canal de un color «#rrggbb»."""
    ruta: str
    paso: float
    minimo: float
    maximo: float
    inicial: float | None = None


def _ir(escena: dict, ruta: str, crear: bool = False):
    canal = None
    if "#" in ruta:
        ruta, c = ruta.split("#")
        canal = int(c)
    *camino, ultima = ruta.split(".")
    d = escena
    for k in camino:
        if isinstance(d, list):
            d = d[int(k)]
        else:
            d = d.setdefault(k, {}) if crear else d[k]
    return d, (int(ultima) if isinstance(d, list) else ultima), canal


def leer(escena: dict, p: Perilla) -> float:
    try:
        d, k, canal = _ir(escena, p.ruta)
        v = d[k]
    except (KeyError, IndexError):
        if p.inicial is None:
            raise
        return float(p.inicial)
    return float(int(v[1 + 2 * canal:3 + 2 * canal], 16)) if canal is not None else float(v)


def poner(escena: dict, p: Perilla, valor: float) -> None:
    valor = float(np.clip(valor, p.minimo, p.maximo))
    d, k, canal = _ir(escena, p.ruta, crear=True)
    if canal is None:
        d[k] = round(valor, 4)
    else:
        v = d[k]
        d[k] = v[:1 + 2 * canal] + f"{int(round(valor)):02x}" + v[3 + 2 * canal:]


class Jurado:
    """El único que ve la referencia. Error: diferencia media de color píxel a píxel y en zonas, con un castigo extra cuando cambia el tono."""

    def __init__(self, referencia: Image.Image, peso_zonas: dict | None = None):
        self._ref = referencia.convert("RGB")
        self._zonas = peso_zonas or {}
        self.consultas = 0

    def _mirar(self, img: Image.Image, ancho: int) -> tuple:
        size = (ancho, max(1, round(ancho * self._ref.height / self._ref.width)))
        return (np.asarray(img.convert("RGB").resize(size, Image.BOX), np.float32), np.asarray(self._ref.resize(size, Image.BOX), np.float32))

    def error(self, img: Image.Image) -> float:
        self.consultas += 1
        total = 0.0
        for ancho in (self._ref.width // 2, self._ref.width // 12):
            a, b = self._mirar(img, ancho)
            dif = a - b
            tono = np.abs(dif - dif.mean(2, keepdims=True)).mean(2)          # lo que cambia el TONO y no solo la claridad: un cuello rosa no es un cuello claro
            d = np.abs(dif).mean(2) + 0.6 * tono
            w = np.ones_like(d)
            s = ancho / self._ref.width
            for (x0, y0, x1, y1), k in self._zonas.items():          # zonas que importan más (cara, arma…)
                w[int(y0 * s):int(np.ceil(y1 * s)), int(x0 * s):int(np.ceil(x1 * s))] = k
            total += float((d * w).sum() / w.sum())
        return total / 2.0


def entrenar(escena: dict, perillas: list[Perilla], render, jurado: Jurado, *, siempre: int = 200, cada: tuple = (3, 6, 12), por_tramo: int = 20,
             semilla: int = 0, guardar=None, aviso=None) -> dict:
    """-> {escena, historia: [[intento, consultas, error, fase]], error_inicial, error_final, consultas}. `guardar`: JSON de punto de control."""
    rng = np.random.default_rng(semilla)
    mejor = copy.deepcopy(escena)
    for p in perillas:
        poner(mejor, p, leer(mejor, p))
    n = len(perillas)
    sentido = rng.choice((-1.0, 1.0), n)          # lo aprendido: para dónde bajó el error cada perilla…
    escala = np.ones(n)                           # …con qué tamaño de paso…
    ganancia = np.full(n, 0.2)                    # …y cuánto sirve tocarla
    e_mejor = jurado.error(render(mejor))
    historia = [[0, jurado.consultas, round(e_mejor, 4), "inicio"]]
    e_ini, intento = e_mejor, 0

    def anotar(fase):
        historia.append([intento, jurado.consultas, round(e_mejor, 4), fase])
        if aviso:
            aviso(historia[-1])
        if guardar:
            Path(guardar).write_text(json.dumps({"escena": mejor, "historia": historia}, ensure_ascii=False, indent=1), encoding="utf-8")

    def elegir(k, evitar=()):
        prob = ganancia + 0.05
        prob[list(evitar)] = 0.0
        return rng.choice(n, size=k, replace=False, p=prob / prob.sum())

    def mover(esc, i):
        p = perillas[i]
        poner(esc, p, leer(esc, p) + sentido[i] * p.paso * escala[i])

    def premiar(ids, bajada):
        for i in ids:
            ganancia[i] = 0.6 * ganancia[i] + 0.4 * min(1.0, bajada * 4)
            escala[i] = min(3.0, escala[i] * 1.5)

    for _ in range(siempre):                                           # fase 1: se mira en cada intento
        intento += 1
        i = int(elegir(1)[0])
        for vuelta in range(2):
            prueba = copy.deepcopy(mejor)
            mover(prueba, i)
            if leer(prueba, perillas[i]) == leer(mejor, perillas[i]):
                sentido[i] *= -1
                continue
            e = jurado.error(render(prueba))
            if e < e_mejor:
                premiar([i], e_mejor - e)
                mejor, e_mejor = prueba, e
                break
            sentido[i] *= -1
            if vuelta:
                escala[i] = max(0.25, escala[i] * 0.6)
                ganancia[i] *= 0.6
        anotar("siempre")
    for N in cada:                                                     # fase 2: N cambios de memoria, una mirada
        for _ in range(por_tramo):
            intento += 1
            prueba, ids = copy.deepcopy(mejor), elegir(min(N, n))
            for i in ids:
                mover(prueba, int(i))
            e = jurado.error(render(prueba))
            if e < e_mejor:
                premiar(ids, (e_mejor - e) / len(ids))
                mejor, e_mejor = prueba, e
            else:
                for i in ids:
                    escala[i] = max(0.25, escala[i] * 0.75)
                    if rng.random() < 0.5:
                        sentido[i] *= -1
            anotar(f"cada {N}")
    return {"escena": mejor, "historia": historia, "error_inicial": round(e_ini, 4), "error_final": round(e_mejor, 4), "consultas": jurado.consultas}
