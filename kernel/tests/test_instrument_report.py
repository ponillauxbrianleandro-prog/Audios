"""packaging/instrument_report.py: lee la salida cruda de `am instrument -r`. Con salidas reales de ejemplo (bien, con una falla y su pila, con una suposición no cumplida, con la app caída,
con el corredor sin arrancar, sin pruebas): tiene que pasar solo la primera, y decir por qué no pasan las demás."""
import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "packaging" / "instrument_report.py"


def estado(test, code, stack=None, clase="local.kernel.app.KernelAppTest"):
    out = f"INSTRUMENTATION_STATUS: class={clase}\nINSTRUMENTATION_STATUS: current=1\nINSTRUMENTATION_STATUS: id=AndroidJUnitRunner\nINSTRUMENTATION_STATUS: numtests=3\n"
    out += "INSTRUMENTATION_STATUS: stream=\n" if code == 1 else ""
    out += f"INSTRUMENTATION_STATUS: test={test}\n"
    if stack:
        out += f"INSTRUMENTATION_STATUS: stack={stack}\n"
    return out + f"INSTRUMENTATION_STATUS_CODE: {code}\n"


def corrida(*pruebas, cierre="\nTime: 12.5\n\nOK (3 tests)\n\n\nINSTRUMENTATION_CODE: -1\n"):
    t = ""
    for nombre, code, *stack in pruebas:
        t += estado(nombre, 1) + estado(nombre, code, stack[0] if stack else None)
    return t + "INSTRUMENTATION_RESULT: stream=\n" + cierre


def correr(tmp_path, texto, *extra):
    raw = tmp_path / "instrument.txt"
    raw.write_text(texto, encoding="utf-8")
    out = tmp_path / "r.json"
    p = subprocess.run([sys.executable, str(SCRIPT), str(raw), "--json-out", str(out), *extra], capture_output=True, text=True, encoding="utf-8", timeout=60)
    return p.returncode, p.stdout, json.loads(out.read_text(encoding="utf-8"))


def test_una_corrida_sin_fallas_pasa(tmp_path):
    rc, out, r = correr(tmp_path, corrida(("t01_a", 0), ("t02_b", 0), ("t03_c", 0)), "--expect-min", "3")
    assert rc == 0 and r["ok"] == r["total"] == 3 and not r["problems"], out


def test_una_falla_hace_fallar_y_se_ve_su_causa(tmp_path):
    pila = "java.lang.AssertionError: el servidor respondió 200 sin clave\n\tat org.junit.Assert.fail(Assert.java:89)\n\tat local.kernel.app.KernelAppTest.t01(KernelAppTest.java:101)"
    rc, out, r = correr(tmp_path, corrida(("t01_a", 0), ("t02_b", -2, pila), ("t03_c", 0), cierre="\nTime: 3\n\nFAILURES!!!\nTests run: 3,  Failures: 1\n\n\nINSTRUMENTATION_CODE: -1\n"))
    assert rc == 1 and r["failed"] == ["t02_b"] and r["ok"] == 2, out
    assert "respondió 200 sin clave" in out


def test_un_error_de_la_prueba_tambien_falla(tmp_path):
    rc, _, r = correr(tmp_path, corrida(("t01_a", -1, "java.lang.IllegalStateException: boom")))
    assert rc == 1 and r["failed"] == ["t01_a"]


def test_una_suposicion_no_cumplida_se_nombra_pero_no_es_fallo(tmp_path):
    rc, out, r = correr(tmp_path, corrida(("t01_a", 0), ("t02_b", -4, "org.junit.AssumptionViolatedException: sin interfaces"), ("t03_c", 0)))
    assert rc == 0 and r["omitted"] == ["t02_b"] and r["ok"] == 2 and "OMITIDA  t02_b" in out


def test_una_suite_que_se_achica_no_pasa(tmp_path):
    rc, _, r = correr(tmp_path, corrida(("t01_a", 0)), "--expect-min", "9")
    assert rc == 1 and any("se esperaban al menos 9" in p for p in r["problems"])


def test_la_app_caida_o_el_corredor_sin_arrancar_no_pasan(tmp_path):
    caida = "INSTRUMENTATION_RESULT: shortMsg=Process crashed.\nINSTRUMENTATION_CODE: 0\n"
    rc, _, r = correr(tmp_path, estado("t01_a", 1) + caida)
    assert rc == 1 and any("se cayó" in p for p in r["problems"]) and any("sin resultado final" in p for p in r["problems"])
    rc, _, r = correr(tmp_path, "INSTRUMENTATION_FAILED: local.kernel.app.test/androidx.test.runner.AndroidJUnitRunner\n")
    assert rc == 1 and any("no arrancó" in p for p in r["problems"])


def test_sin_salida_o_sin_pruebas_falla_con_el_minimo_por_defecto(tmp_path):
    assert correr(tmp_path, "")[0] == 1
    assert correr(tmp_path, "INSTRUMENTATION_RESULT: stream=\n\nOK (0 tests)\n")[0] == 1
