"""El modelo local solo puede citar: se comprueba con un modelo de mentira que inventa, se olvida y responde basura."""
import json
import os

import pytest

from kernel_ai.lengua import modelo as M

PEDIDO = "Un juego en una estación abandonada, de noche. La chica puede trepar y guardar. Música tranquila."


def _mentira(ideas):
    return lambda mensajes, esquema: json.dumps({"ideas": ideas})


def test_descarta_lo_inventado_y_repone_lo_olvidado():
    r = M.partir(PEDIDO, _mentira([{"cita": "estación abandonada", "area": "entorno"}, {"cita": "con puzzles de neblina", "area": "mecanica"},
                                   {"cita": "de NOCHE", "area": "cualquiera"}]))
    citas = [i["cita"] for i in r["ideas"]]
    assert r["descartadas"] == ["con puzzles de neblina"] and all(c in PEDIDO for c in citas)
    assert "de noche" in citas and any("trepar" in c for c in citas) and "Música tranquila" in citas
    assert {i["area"] for i in r["ideas"]} <= set(M.AREAS)
    assert next(i for i in r["ideas"] if i["cita"] == "Música tranquila") == {"cita": "Música tranquila", "area": "audio", "por": "reglas", "inicio": PEDIDO.index("Música")}


@pytest.mark.parametrize("basura", ["no es json", '{"otra": 1}', '{"ideas": 5}'])
def test_una_respuesta_rota_no_pierde_el_pedido(basura):
    r = M.partir(PEDIDO, lambda m, e: basura)
    assert r["aviso"] and [i for i in r["ideas"] if "trepar" in i["cita"]]


def test_sin_modelo_se_usan_reglas_y_se_dice(monkeypatch, tmp_path):
    monkeypatch.setenv("KERNEL_MODELOS", str(tmp_path))
    assert M.estado()["listo"] is False
    r = M.partir(PEDIDO)
    assert r["via"] == "reglas" and len(r["ideas"]) >= 4 and M.partir("")["ideas"] == []


def test_un_pedido_largo_va_por_partes_sin_perder_nada():
    largo = " ".join(f"La puerta número {i} se abre con una llave." for i in range(100))
    partes = []
    r = M.partir(largo, lambda m, e: partes.append(m[-1]["content"]) or '{"ideas": []}')
    assert len(partes) > 1 and all(len(p) <= M.TROZO for p in partes) and "".join(partes) == largo and len(r["ideas"]) == 100


@pytest.mark.slow
@pytest.mark.skipif(not os.environ.get("KERNEL_MODELOS") or not os.environ.get("KERNEL_LLAMA"), reason="necesita KERNEL_MODELOS y KERNEL_LLAMA")
def test_con_el_modelo_real():
    r = M.partir(PEDIDO)
    assert r["via"] == "modelo" and not r["aviso"] and sum(i["por"] == "modelo" for i in r["ideas"]) >= 4, r
    areas = {i["cita"].lower(): i["area"] for i in r["ideas"]}
    assert any("trepar" in c and a == "mecanica" for c, a in areas.items()) and any("música" in c and a == "audio" for c, a in areas.items()), r
