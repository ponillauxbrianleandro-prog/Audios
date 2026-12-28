def ed(p,a,b,n=1):
    s=open(p).read(); assert s.count(a)==n,(a,s.count(a)); open(p,'w').write(s.replace(a,b))
p='kernel_ai/pro3d/escena_realista.bpy'
ed(p,'if S.get("guardar_blend"):','''if S.get("guardar_glb"):                                   # para motores de juego: curvas a malla y una malla por material (pocas órdenes de dibujo)
    bpy.ops.object.select_all(action="DESELECT")
    curvas = [o for o in sc.objects if o.type == "CURVE"]
    for o in curvas:
        o.data.bevel_resolution, o.data.resolution_u = 0, 1
        o.select_set(True)
    if curvas:
        bpy.context.view_layer.objects.active = curvas[0]
        bpy.ops.object.convert(target="MESH")
    grupos = {}
    for o in [o for o in sc.objects if o.type == "MESH"]:
        grupos.setdefault(o.data.materials[0].name if o.data.materials else "", []).append(o)
    for nombre, obs in grupos.items():
        bpy.ops.object.select_all(action="DESELECT")
        for o in obs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = obs[0]
        bpy.ops.object.convert(target="MESH")                 # aplica modificadores
        if len(obs) > 1:
            bpy.ops.object.join()
        bpy.context.view_layer.objects.active.name = "m_" + nombre
    bpy.ops.export_scene.gltf(filepath=S["guardar_glb"], export_format="GLB", export_yup=True, export_lights=False, export_cameras=False)
if S.get("guardar_blend"):''')
ed(p,'bpy.ops.render.render(write_still=True)','''if not S.get("sin_render"):
    bpy.ops.render.render(write_still=True)''')
ed('kernel_ai/pro3d/realista.py','if r.returncode or not salida.exists():','if r.returncode or not Path(escena.get("guardar_glb") if escena.get("sin_render") else salida).exists():')
ed('kernel_ai/core/perfiles.py','"nota", "imagen"}','"nota", "imagen", "guardar_glb", "guardar_blend", "sin_render"}')
ed('pyproject.toml','"pro3d/data/*.txt"]','"pro3d/data/*.txt", "pro3d/godot/*"]')
