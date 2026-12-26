"""Comprobaciones del toolchain de Roblox (Rojo + Lune + StyLua + selene)."""
from __future__ import annotations

import json
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from . import roblox
from .registry import check, ev


@check("rojo-lune", "Rojo construye .rbxl/.rbxlx; Lune lee el árbol y los scripts; pruebas Luau con simulación; StyLua y selene; con controles negativos", quick=False)
def _rojo_lune():
    work = Path(tempfile.mkdtemp(prefix="krbx_"))
    proj = roblox.copy_template(work / "game")
    rep = roblox.verify_project(proj, work / "out")
    steps = {k: rep[k]["ok"] for k in ("build_rbxl", "build_rbxlx", "place", "tests", "format", "lint")}
    if not rep["ok"]:
        return False, f"etapas={steps}; detalle={ {k: rep[k].get('log', '')[-200:] for k, v in steps.items() if not v} }", []
    # contenido real: el árbol esperado y el código fuente idéntico al archivo, leídos del .rbxl con Lune
    place = {row["path"]: row for row in rep["place"]["descendants"]}
    expected = {"ReplicatedStorage.Shared.Economy": "ModuleScript", "ReplicatedStorage.Shared.Config": "ModuleScript",
                "ServerScriptService.Server.Main": "Script", "StarterPlayer.StarterPlayerScripts.Client.Hud": "LocalScript", "Workspace.Baseplate": "Part"}
    tree_ok = all(place.get(p, {}).get("class") == c for p, c in expected.items())
    src_ok = (place["ReplicatedStorage.Shared.Economy"]["source"] == (proj / "src/shared/Economy.luau").read_text(encoding="utf-8")
              and place["ServerScriptService.Server.Main"]["source"] == (proj / "src/server/Main.server.luau").read_text(encoding="utf-8"))
    base = place["Workspace.Baseplate"]
    props_ok = base["size"] == [512, 20, 512] and base["anchored"] is True
    # dos serializaciones distintas (binaria leída con Lune, XML leída con Python) deben coincidir en las clases
    root = ET.parse(work / "out" / "game.rbxlx").getroot()
    xml_classes = sorted(i.get("class") for i in root.iter("Item"))
    bin_classes = sorted(r["class"] for r in rep["place"]["descendants"])
    # el XML trae además el DataModel raíz? no: Rojo escribe los servicios como Items de primer nivel
    xml_ok = xml_classes == bin_classes
    # --- controles negativos
    neg = {}
    broken = work / "broken"
    roblox.copy_template(broken)
    eco = broken / "src/shared/Economy.luau"
    eco.write_text(eco.read_text(encoding="utf-8").replace("cfg.baseCost * cfg.growth ^ level", "cfg.baseCost * cfg.growth ^ (level + 1)"), encoding="utf-8")
    neg["pruebas detectan una fórmula rota"] = not roblox.run_tests(broken)["ok"]
    badproj = work / "badpath"
    roblox.copy_template(badproj)
    pj = json.loads((badproj / "default.project.json").read_text())
    pj["tree"]["ReplicatedStorage"]["Shared"]["$path"] = "src/no_existe"
    (badproj / "default.project.json").write_text(json.dumps(pj))
    neg["rojo rechaza un $path inexistente"] = not roblox.build(badproj, work / "bad.rbxl")["ok"]
    ugly = work / "ugly"
    roblox.copy_template(ugly)
    (ugly / "src/shared/Feo.luau").write_text("local   x={1,2,    3}\nreturn   x\n", encoding="utf-8")
    neg["StyLua detecta código mal formateado"] = not roblox.format_check(ugly)["ok"]
    (ugly / "src/shared/Feo.luau").write_text("local x = { 1, 2, 3 }\nlocal sin_usar = 5\nprint(variable_global_inexistente)\nreturn x\n", encoding="utf-8")
    li = roblox.lint(ugly)
    neg["selene detecta variable sin usar y global inexistente"] = (not li["ok"]) and "unused_variable" in li["log"] and "undefined_variable" in li["log"]
    ok = tree_ok and src_ok and props_ok and xml_ok and all(neg.values()) and rep["tests"]["passed"] >= 13
    e = ev("rojo-lune")
    (e / "verify_report.json").write_text(json.dumps({k: (v if k != "place" else {"descendants": len(v["descendants"])}) for k, v in rep.items()}, indent=1, ensure_ascii=False) + "\n")
    (e / "place_tree.json").write_text(json.dumps([{k: v for k, v in r.items() if k != "source"} for r in rep["place"]["descendants"]], indent=1) + "\n")
    note = (f"rbxl {rep['build_rbxl']['bytes']} B ({rep['build_rbxl']['format']}), rbxlx {rep['build_rbxlx']['bytes']} B; árbol esperado={tree_ok}; fuentes idénticas a los archivos={src_ok}; propiedades={props_ok}; "
            f"clases del XML == clases leídas del binario={xml_ok}; pruebas Luau {rep['tests']['passed']}/{rep['tests']['passed'] + rep['tests']['failed']}; stylua={rep['format']['ok']} selene={rep['lint']['errors_warnings_parse']}; "
            f"controles negativos={neg}. Simulación del runtime: no es Roblox Studio.")
    return ok, note, [e / "verify_report.json", e / "place_tree.json"]
