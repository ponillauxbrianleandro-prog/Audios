import sys, json, importlib.util
sys.path.insert(0, "/home/user/Audios/kernel")
spec = importlib.util.spec_from_file_location("t_obs", "/home/user/Audios/kernel/tests/test_observadas.py")
t = importlib.util.module_from_spec(spec); sys.modules["t_obs"] = t; spec.loader.exec_module(t)
from kernel_ai.character.solid import observadas as O
r = O.demo("/home/user/Audios/kernel/tests/fixtures/refs_usuario", "/home/user/Audios/demo/replica/solido_observado",
           anotado={"img3_pixel_soldado_logo.jpg": t.ANOTADO}, ventana=t.VENTANA)
for b, d in r.items():
    print(b, d["prendas"], "| IoU:", d["iou_contra_anotacion_a_mano"], "| 3D ok:", d["solido_3d"].get("ok"), "iou_frente", round(d["solido_3d"].get("iou_frente_vs_2d", 0), 4), "reposo", d["solido_3d"]["choques"]["reposo"]["atraviesa"], "paso invade", d["solido_3d"]["choques"]["paso"]["restante_tras_empuje"], "barrido", d["solido_3d"]["barrido_de_poses"])
