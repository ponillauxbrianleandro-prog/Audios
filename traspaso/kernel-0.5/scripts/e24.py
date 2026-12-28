import json
def ed(p,a,b,n=1):
    s=open(p).read(); assert s.count(a)==n,(a,s.count(a)); open(p,'w').write(s.replace(a,b))
p='kernel_ai/pro3d/escena_realista.bpy'
s=open(p).read()
i=s.index('zw = float(S["pared_z"])'); j=s.index('rect("pared", -1100')
ed_=s[i:j]
helper='''

def mascara(nombre, polis, suave):
    """Polígonos observados (píxeles de la cámara del dibujo) -> textura de máscara. No sale de ninguna imagen: solo de los vértices."""
    w, h = CAM["size"]
    gx, gy = np.meshgrid(np.arange(w) + 0.5, np.arange(h) + 0.5)
    m = np.zeros((h, w))
    for poli, fuerza in polis:
        dentro = np.zeros((h, w), bool)
        for (x1, y1), (x2, y2) in zip(poli, poli[1:] + poli[:1]):
            if y1 != y2:
                dentro ^= ((y1 > gy) != (y2 > gy)) & (gx < x1 + (gy - y1) * (x2 - x1) / (y2 - y1))
        m = np.maximum(m, dentro * fuerza)
    r = max(1, int(suave))
    for eje in (0, 1, 0, 1):                                    # borde suave: dos pasadas de media móvil en cada eje
        ac = np.cumsum(np.pad(m, [(r + 1, r) if e == eje else (0, 0) for e in (0, 1)], mode="edge"), axis=eje)
        n_ = m.shape[eje]
        m = (ac.take(range(2 * r + 1, 2 * r + 1 + n_), axis=eje) - ac.take(range(n_), axis=eje)) / (2 * r + 1)
    img = bpy.data.images.new(nombre, w, h, alpha=True, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(np.dstack([m, m, m, np.ones_like(m)])[::-1].astype(np.float32).ravel())
    return img


def pintar_pared(mat):
    """Luz y manchas observadas sobre la pared: quedan pegadas a la superficie (desde otra cámara se ven en su sitio)."""
    capas = S.get("pintura_pared")
    if not capas:
        return mat
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    base = bsdf.inputs["Base Color"].links[0].from_socket
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Position"], sep.inputs[0])

    def cuenta(op, a, b=None):
        nd = nt.nodes.new("ShaderNodeMath")
        nd.operation = op
        for k, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                nd.inputs[k].default_value = float(v)
            else:
                nt.links.new(v, nd.inputs[k])
        return nd.outputs[0]

    w, h = CAM["size"]
    k = cuenta("DIVIDE", CAM["f"], cuenta("ADD", sep.outputs["Y"], CAM["dist"]))        # B(): y de Blender = -z del modelo
    u = cuenta("ADD", cuenta("MULTIPLY", cuenta("SUBTRACT", sep.outputs["X"], CAM["x"]), cuenta("DIVIDE", k, w)), 0.5)
    v = cuenta("ADD", cuenta("MULTIPLY", cuenta("SUBTRACT", sep.outputs["Z"], CAM["y"]), cuenta("DIVIDE", k, h)), 0.5)
    uv = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(u, uv.inputs[0])
    nt.links.new(v, uv.inputs[1])

    def muestra(img):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image, t.extension = img, "EXTEND"
        nt.links.new(uv.outputs[0], t.inputs["Vector"])
        sc = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t.outputs["Color"], sc.inputs[0])
        return sc.outputs[0]

    for i, c in enumerate(x for x in capas if "tinte" in x):
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
        nt.links.new(muestra(mascara(f"tinte{i}", [(q, c.get("fuerza", 1.0)) for q in c["poligonos"]], c.get("suave", 2))), mix.inputs["Factor"])
        nt.links.new(base, mix.inputs["A"])
        mix.inputs["B"].default_value = lin(c["tinte"])
        base = mix.outputs["Result"]
    nt.links.new(base, bsdf.inputs["Base Color"])
    luces = [c for c in capas if "luz" in c]
    if luces:
        m = muestra(mascara("franja", [(q, c["luz"]) for c in luces for q in c["poligonos"]], luces[0].get("suave", 5)))
        tono = nt.nodes.new("ShaderNodeVectorMath")
        tono.operation = "MULTIPLY"
        nt.links.new(base, tono.inputs[0])
        tono.inputs[1].default_value = lin(LUZ.get("mancha_color", "#fff2c0"))[:3]
        nt.links.new(tono.outputs[0], bsdf.inputs["Emission Color"])
        nt.links.new(cuenta("MULTIPLY", m, float(LUZ.get("mancha_fuerza", 0.5))), bsdf.inputs["Emission Strength"])
    return mat


'''
s=s[:j]+helper.lstrip('\n')+s[j:]
open(p,'w').write(s)
s=open(p).read()
a='        rect("losa", x + 1.3, y + 1.3, x + az["paso_x"] - 1.3, y + az["paso_y"] - 1.3, zw + 0.12, losas[random.randrange(4)], grosor=0.1, bevel=0.035)'
assert a in s
k=s.index(a); ini=s.rfind('\nfor ', 0, s.rfind('\n    for ', 0, k))
s=s[:ini]+'\nfor m_ in losas:\n    pintar_pared(m_)'+s[ini:]
open(p,'w').write(s)
p='kernel_ai/core/perfiles.py'
ed(p,'"pelo_obs"}','"pelo_obs"}') if False else None
p='kernel_ai/pro3d/entrenar.py'
ed(p,'''    for k in ("desde", "hasta"):''','''    if escena.get("pintura_pared"):                              # la franja de luz observada: cuánto brilla y de qué tono
        out += [D.Perilla("luz.mancha_fuerza", 0.2, 0.0, 4.0, 0.5)]
    for k in ("desde", "hasta"):''')
capas=[{"luz":1.0,"suave":5,"poligonos":[[[-30,383],[60,361],[130,340],[220,314],[300,311],[345,310],[430,290],[430,352],[335,385],[267,415],[-30,430]]]},
       {"tinte":"#d8b860","fuerza":0.75,"suave":2,"poligonos":[[[148,318],[156,318],[157,372],[152,378]],[[163,318],[170,318],[168,345],[164,348]],[[176,318],[181,318],[180,362],[177,366]],
                                          [[200,318],[206,318],[207,395],[202,400]],[[212,318],[219,318],[216,370],[213,375]]]},
       {"tinte":"#7a6a50","fuerza":0.8,"suave":3,"poligonos":[[[0,305],[210,307],[170,314],[120,313],[60,318],[0,316]],[[150,308],[168,307],[163,322],[158,319]]]}]
for f in ('tests/fixtures/refs_usuario/img2_realista.escena.json','kernel_ai/pro3d/escenas/bano_realista.json'):
    j=json.load(open(f))
    if f.startswith('kernel_ai'):
        e=json.load(open('/tmp/claude-0/s/481512945320/scratchpad/entreno2/aprendido.json')); e=e.get('escena',e)
        for k in ('luz','grado','material','linea_del_pelo','volumen_pelo','raya_x'): j[k]=e[k]
    j['pintura_pared']=capas; j['azulejos']['x0']=round(j['azulejos']['x0']-4.3,1)
    j['luz'].update(mancha_fuerza=0.5, mancha_color="#fff0c0")
    json.dump(j,open(f,'w'),indent=1,ensure_ascii=False)
