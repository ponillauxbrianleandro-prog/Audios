"""La matriz de cumplimiento no pierde puntos y no deja decir «hecho» sin prueba."""
import importlib.util
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("matriz", RAIZ / "tools" / "matriz.py")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


def test_la_matriz_esta_al_dia_y_tiene_cada_punto():
    assert M.main(["--check"]) == 0
    texto = M.SALIDA.read_text(encoding="utf-8")
    for doc in M.ESPEC.glob("[01]*.md"):
        for _n, _s, p in M.puntos(doc.read_text(encoding="utf-8")):
            assert p.replace("|", "\\|") in texto, (doc.name, p)


def test_hecho_exige_una_prueba_que_exista():
    base = {"doc": "00_PEDIDO.md", "estado": "hecho"}
    assert M.revisar_reglas([base])
    assert M.revisar_reglas([{**base, "prueba": "tests/test_matriz.py::test_que_no_existe"}])
    assert not M.revisar_reglas([{**base, "prueba": "tests/test_matriz.py::test_hecho_exige_una_prueba_que_exista"}])
