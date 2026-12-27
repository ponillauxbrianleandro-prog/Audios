import sys, shutil
sys.path.insert(0,'/home/user/Audios/kernel')
from pathlib import Path
from kernel_ai.game import godot_project, art
from kernel_ai.game.spec import GameSpec
import re
src=open('/home/user/Audios/kernel/tests/test_godot_3d.py',encoding='utf-8').read()
PALETTE=eval(re.search(r'^PALETTE\s*=\s*(\[.*?\])\s*$',src,re.M|re.S).group(1))
out=Path(sys.argv[1]); shutil.rmtree(out,ignore_errors=True)
spec=GameSpec(name="Jardín de Luz", seed=7, palette=PALETTE, style_name="prueba", renderer=sys.argv[2] if len(sys.argv)>2 else "auto")
cap=art.default_capsule(PALETTE, mode="cel", name="prueba")
godot_project.export_project(spec, cap, out, mode="explore3d", dimension="3d", quick=True)
print("ok", out)
