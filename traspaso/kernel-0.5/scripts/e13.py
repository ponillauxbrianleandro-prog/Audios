def ed(p,a,b,n=1):
    s=open(p).read(); assert s.count(a)==n,(a,s.count(a)); open(p,'w').write(s.replace(a,b))
p='kernel_ai/pro3d/escena_realista.bpy'
ed(p,'for n_m, i in enumerate(raices * 9):','''densidad = float(S.get("densidad_pelo", 1.0))              # menos mechones y más gruesos: perfil liviano
grueso = 1.0 / math.sqrt(max(0.05, densidad))
for n_m, i in enumerate((raices * 9)[:int(len(raices) * 9 * densidad)]):''')
ed(p,'curva("m", pts, random.uniform(0.004, 0.0075),','curva("m", pts, random.uniform(0.004, 0.0075) * grueso,')
ed('kernel_ai/core/perfiles.py','"sin_render"}','"sin_render", "densidad_pelo"}')
p='kernel_ai/pro3d/motor.py'
ed(p,'def exportar(escena: dict, carpeta, *, ajuste: dict | None = None)','''DENSIDAD_PELO = {"pc": 1.0, "celular": 0.18, "compatibilidad": 0.18}
ENERGIA = 0.6                                  # de vatios de Blender a energía de Godot (calibrado mirando el mismo plano)


def exportar(escena: dict, carpeta, *, perfil: str = "pc", ajuste: dict | None = None)''')
ed(p,'{**s, "guardar_glb": str(glb), "sin_render": True}','{**s, "guardar_glb": str(glb), "sin_render": True, "densidad_pelo": DENSIDAD_PELO[perfil]}')
ed(p,'s.update(cara=','s.update(energia=ENERGIA, cara=')
p='kernel_ai/pro3d/godot/main.gd'
ed(p,'sol.light_energy = float(l[d[0]]) / (PI * desde.distance_squared_to(hacia))','sol.light_energy = float(l[d[0]]) / (PI * desde.distance_squared_to(hacia)) * float(s.get("energia", 1.0))')
ed(p,'e.ambient_light_energy = l["ambiente"]','e.ambient_light_energy = float(l["ambiente"]) * float(s.get("energia", 1.0))')
ed(p,'foco.light_energy = float(l[d[0]]) / (PI * desde.distance_squared_to(hacia)) * 2.0','foco.light_energy = float(l[d[0]]) / (PI * desde.distance_squared_to(hacia)) * 2.0 * float(s.get("energia", 1.0))')
