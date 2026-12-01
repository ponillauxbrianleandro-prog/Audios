"""blender/common.py -- utilidades bpy: reset de escena, materiales procedurales, MeshBuilder (cajas/cilindros por material)."""
import bpy, bmesh, math, random
from mathutils import Vector, Matrix, Euler

def reset(res=(960, 540), spp=24, engine='CYCLES'):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = engine
    sc.cycles.device = 'CPU'
    sc.cycles.samples = spp
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    sc.cycles.max_bounces = 5
    sc.cycles.diffuse_bounces = 2
    sc.cycles.glossy_bounces = 3
    sc.cycles.transmission_bounces = 2
    sc.cycles.volume_bounces = 0
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.03
    sc.cycles.film_exposure = 1.0
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.fps = 30
    sc.view_settings.view_transform = 'Filmic' if 'Filmic' in [v.identifier for v in sc.view_settings.bl_rna.properties['view_transform'].enum_items] else 'AgX'
    return sc

def hexc(h, a=1.0):
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    # sRGB -> linear
    lin = [(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c]
    return (*lin, a)

_mats = {}
def principled(name, color='#888888', rough=0.6, metal=0.0, emit=None, emit_strength=0.0, spec=0.5, coat=0.0, sss=0.0, alpha=1.0, transmission=0.0, ior=1.45):
    if name in _mats:
        return _mats[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    def S(k, v):
        if k in bsdf.inputs:
            bsdf.inputs[k].default_value = v
    S('Base Color', hexc(color)); S('Roughness', rough); S('Metallic', metal)
    S('Coat Weight', coat); S('Subsurface Weight', sss); S('Alpha', alpha); S('Transmission Weight', transmission); S('IOR', ior)
    if 'Specular IOR Level' in bsdf.inputs: S('Specular IOR Level', spec)
    if emit:
        S('Emission Color', hexc(emit)); S('Emission Strength', emit_strength)
    _mats[name] = m
    return m

def _tex_coord_world_uv(nt):
    """Devuelve nodo que entrega coords (x+y, z) en espacio mundo (sirve para caras con normal ±X o ±Y)."""
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(geo.outputs['Position'], sep.inputs[0])
    add = nt.nodes.new('ShaderNodeMath'); add.operation = 'ADD'
    nt.links.new(sep.outputs['X'], add.inputs[0]); nt.links.new(sep.outputs['Y'], add.inputs[1])
    comb = nt.nodes.new('ShaderNodeCombineXYZ')
    nt.links.new(add.outputs[0], comb.inputs['X']); nt.links.new(sep.outputs['Z'], comb.inputs['Y'])
    return comb, sep

def brick_material(name, c1='#9a4a3a', c2='#7a3428', mortar='#b9aa90', scale=2.2, rough=0.85, grime=0.5, bump=0.35):
    if name in _mats:
        return _mats[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
    comb, sep = _tex_coord_world_uv(nt)
    brick = nt.nodes.new('ShaderNodeTexBrick')
    brick.inputs['Color1'].default_value = hexc(c1); brick.inputs['Color2'].default_value = hexc(c2)
    brick.inputs['Mortar'].default_value = hexc(mortar)
    brick.inputs['Scale'].default_value = scale * 3.3; brick.inputs['Mortar Size'].default_value = 0.012
    brick.inputs['Brick Width'].default_value = 0.5; brick.inputs['Row Height'].default_value = 0.14
    brick.inputs['Color Variation'] if False else None
    nt.links.new(comb.outputs[0], brick.inputs['Vector'])
    noise = nt.nodes.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 0.55; noise.inputs['Detail'].default_value = 6
    nt.links.new(comb.outputs[0], noise.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].position = 0.35; ramp.color_ramp.elements[1].position = 0.7
    nt.links.new(noise.outputs['Fac'], ramp.inputs['Fac'])
    mixc = nt.nodes.new('ShaderNodeMix'); mixc.data_type = 'RGBA'; mixc.blend_type = 'MULTIPLY'
    mixc.inputs['Factor'].default_value = grime
    nt.links.new(brick.outputs['Color'], mixc.inputs['A'])
    # grime: oscurecer con ramp
    ramp2 = nt.nodes.new('ShaderNodeValToRGB')
    ramp2.color_ramp.elements[0].color = hexc('#2a2420'); ramp2.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(noise.outputs['Fac'], ramp2.inputs['Fac'])
    nt.links.new(ramp2.outputs['Color'], mixc.inputs['B'])
    nt.links.new(mixc.outputs['Result'], bs.inputs['Base Color'])
    bm = nt.nodes.new('ShaderNodeBump'); bm.inputs['Strength'].default_value = bump; bm.inputs['Distance'].default_value = 0.02
    nt.links.new(brick.outputs['Fac'], bm.inputs['Height'])
    nt.links.new(bm.outputs['Normal'], bs.inputs['Normal'])
    bs.inputs['Roughness'].default_value = rough
    nt.links.new(bs.outputs['BSDF'], out.inputs['Surface'])
    _mats[name] = m
    return m

def noise_material(name, c1, c2, scale=3.0, rough=0.8, bump=0.2, detail=8, metal=0.0):
    """Concreto / asfalto / piedra: ruido fractal mezclado entre dos colores con bump."""
    if name in _mats:
        return _mats[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    noise = nt.nodes.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = scale; noise.inputs['Detail'].default_value = detail
    noise2 = nt.nodes.new('ShaderNodeTexNoise'); noise2.inputs['Scale'].default_value = scale * 14; noise2.inputs['Detail'].default_value = 3
    nt.links.new(geo.outputs['Position'], noise.inputs['Vector']); nt.links.new(geo.outputs['Position'], noise2.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = hexc(c1); ramp.color_ramp.elements[1].color = hexc(c2)
    mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY_ADD'; mul.inputs[1].default_value = 0.5; mul.inputs[2].default_value = 0.25
    nt.links.new(noise2.outputs['Fac'], mul.inputs[0])
    add = nt.nodes.new('ShaderNodeMath'); add.operation = 'ADD'
    nt.links.new(noise.outputs['Fac'], add.inputs[0]); nt.links.new(mul.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bs.inputs['Base Color'])
    bm = nt.nodes.new('ShaderNodeBump'); bm.inputs['Strength'].default_value = bump; bm.inputs['Distance'].default_value = 0.01
    nt.links.new(noise2.outputs['Fac'], bm.inputs['Height']); nt.links.new(bm.outputs['Normal'], bs.inputs['Normal'])
    bs.inputs['Roughness'].default_value = rough; bs.inputs['Metallic'].default_value = metal
    nt.links.new(bs.outputs['BSDF'], out.inputs['Surface'])
    _mats[name] = m
    return m

def gradient_material(name, c_root, c_tip, axis='Z', z0=0.0, z1=1.0, rough=0.5, spec=0.5, coat=0.0):
    """Material con degradé mundo-Z (pelo rubio→magenta, cielo de vitrina, etc.)."""
    if name in _mats:
        return _mats[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
    tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sep.inputs[0])
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = z0; mr.inputs['From Max'].default_value = z1
    nt.links.new(sep.outputs[axis], mr.inputs['Value'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = hexc(c_root); ramp.color_ramp.elements[1].color = hexc(c_tip)
    nt.links.new(mr.outputs['Result'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value = rough
    if 'Coat Weight' in bs.inputs: bs.inputs['Coat Weight'].default_value = coat
    nt.links.new(bs.outputs['BSDF'], out.inputs['Surface'])
    _mats[name] = m
    return m

def emission_material(name, color, strength=8.0):
    if name in _mats:
        return _mats[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); em = nt.nodes.new('ShaderNodeEmission')
    em.inputs['Color'].default_value = hexc(color); em.inputs['Strength'].default_value = strength
    nt.links.new(em.outputs[0], out.inputs['Surface'])
    _mats[name] = m
    return m

class MB:
    """MeshBuilder: acumula cajas/cilindros/esferas por material y los vuelca en 1 objeto por material."""
    def __init__(self, name):
        self.name = name
        self.parts = {}   # mat -> bmesh
    def _bm(self, mat):
        if mat not in self.parts:
            self.parts[mat] = bmesh.new()
        return self.parts[mat]
    def box(self, mat, center, dims, rot_z=0.0, rot=None):
        bm = self._bm(mat)
        M = Matrix.Translation(center) @ (Euler(rot or (0, 0, rot_z)).to_matrix().to_4x4()) @ Matrix.Diagonal((dims[0], dims[1], dims[2], 1))
        bmesh.ops.create_cube(bm, size=1.0, matrix=M, calc_uvs=False)
    def cyl(self, mat, center, r, h, axis='Z', seg=16, r2=None):
        bm = self._bm(mat)
        R = {'Z': Matrix.Identity(4), 'X': Matrix.Rotation(math.pi / 2, 4, 'Y'), 'Y': Matrix.Rotation(math.pi / 2, 4, 'X')}[axis]
        M = Matrix.Translation(center) @ R
        bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=(r if r2 is None else r2), depth=h, matrix=M, calc_uvs=False)
    def sphere(self, mat, center, r, seg=16, sy=1.0, sz=1.0):
        bm = self._bm(mat)
        M = Matrix.Translation(center) @ Matrix.Diagonal((1, sy, sz, 1))
        bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=max(6, seg // 2), radius=r, matrix=M, calc_uvs=False)
    def finish(self, smooth=False, collection=None):
        objs = []
        for mat, bm in self.parts.items():
            me = bpy.data.meshes.new(f"{self.name}_{mat.name}")
            bm.to_mesh(me); bm.free()
            ob = bpy.data.objects.new(f"{self.name}_{mat.name}", me)
            ob.data.materials.append(mat)
            (collection or bpy.context.scene.collection).objects.link(ob)
            if smooth:
                for p in me.polygons: p.use_smooth = True
            objs.append(ob)
        self.parts = {}
        return objs

def add_light_sun(direction_deg=(55, 0, 235), energy=6.0, color='#ffd9a0', angle=0.6):
    ld = bpy.data.lights.new('Sun', 'SUN'); ld.energy = energy; ld.color = hexc(color)[:3]; ld.angle = math.radians(angle)
    ob = bpy.data.objects.new('Sun', ld); ob.rotation_euler = [math.radians(a) for a in direction_deg]
    bpy.context.scene.collection.objects.link(ob)
    return ob

def sky_world(sun_elev=8.0, sun_rot=235.0, strength=1.0, air=1.0, dust=2.5):
    w = bpy.data.worlds.new('World'); w.use_nodes = True
    bpy.context.scene.world = w
    nt = w.node_tree
    sky = nt.nodes.new('ShaderNodeTexSky')
    for t in ('NISHITA', 'MULTIPLE_SCATTERING', 'SINGLE_SCATTERING', 'HOSEK_WILKIE'):
        try:
            sky.sky_type = t; break
        except Exception:
            pass
    try:
        sky.sun_elevation = math.radians(sun_elev); sky.sun_rotation = math.radians(sun_rot)
        sky.air_density = air; sky.dust_density = dust; sky.sun_size = math.radians(1.2); sky.sun_intensity = 1.0
    except Exception as e:
        print('sky params', e)
    bg = nt.nodes.get('Background'); bg.inputs['Strength'].default_value = strength
    nt.links.new(sky.outputs[0], bg.inputs['Color'])
    return w

# ------------------------------------------------------------------ v3: materiales con imagen / mojado / cuero
def image_material(name, path, emission=0.0, rough=0.7, alpha_cut=False, interp='Linear', tint=None, metal=0.0, extension='CLIP'):
    """Material con textura de imagen: emisión (letreros/pantallas) o difuso con recorte alfa (hojas/decals)."""
    key = f"img_{name}"
    if key in _mats: return _mats[key]
    m = bpy.data.materials.new(key); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
    tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = bpy.data.images.load(path); tex.interpolation = interp; tex.extension = extension
    uv = nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(uv.outputs['UV'], tex.inputs['Vector'])
    nt.links.new(tex.outputs['Color'], bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value = rough; bs.inputs['Metallic'].default_value = metal
    if emission > 0:
        nt.links.new(tex.outputs['Color'], bs.inputs['Emission Color']); bs.inputs['Emission Strength'].default_value = emission
    if alpha_cut:
        nt.links.new(tex.outputs['Alpha'], bs.inputs['Alpha'])
        if hasattr(m, 'blend_method'): m.blend_method = 'HASHED'
    nt.links.new(bs.outputs['BSDF'], out.inputs['Surface'])
    _mats[key] = m
    return m

def wet_asphalt(name='wet_asphalt', puddle=0.45, scale=1.4):
    if name in _mats: return _mats[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    n1 = nt.nodes.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = scale; n1.inputs['Detail'].default_value = 8
    n2 = nt.nodes.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 0.35; n2.inputs['Detail'].default_value = 4
    n3 = nt.nodes.new('ShaderNodeTexNoise'); n3.inputs['Scale'].default_value = 60; n3.inputs['Detail'].default_value = 2
    for n in (n1, n2, n3): nt.links.new(geo.outputs['Position'], n.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].color = hexc('#1c1d22'); ramp.color_ramp.elements[1].color = hexc('#4a4a50')
    nt.links.new(n1.outputs['Fac'], ramp.inputs['Fac']); nt.links.new(ramp.outputs['Color'], bs.inputs['Base Color'])
    # charcos: ruido grande -> rugosidad baja
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = puddle - 0.06; mr.inputs['From Max'].default_value = puddle + 0.06
    mr.inputs['To Min'].default_value = 0.70; mr.inputs['To Max'].default_value = 0.06
    nt.links.new(n2.outputs['Fac'], mr.inputs['Value']); nt.links.new(mr.outputs['Result'], bs.inputs['Roughness'])
    bm = nt.nodes.new('ShaderNodeBump'); bm.inputs['Strength'].default_value = 0.3; nt.links.new(n3.outputs['Fac'], bm.inputs['Height']); nt.links.new(bm.outputs['Normal'], bs.inputs['Normal'])
    if 'Specular IOR Level' in bs.inputs: bs.inputs['Specular IOR Level'].default_value = 0.8
    nt.links.new(bs.outputs['BSDF'], out.inputs['Surface'])
    _mats[name] = m
    return m

def leather(name, color='#4a2c18', rough=0.42, bump=0.6):
    if name in _mats: return _mats[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    n1 = nt.nodes.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = 7; n1.inputs['Detail'].default_value = 6          # arrugas anchas
    n2 = nt.nodes.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 220; n2.inputs['Detail'].default_value = 2        # grano de cuero
    for n in (n1, n2): nt.links.new(geo.outputs['Position'], n.inputs['Vector'])
    add = nt.nodes.new('ShaderNodeMath'); add.operation = 'ADD'; nt.links.new(n1.outputs['Fac'], add.inputs[0]); nt.links.new(n2.outputs['Fac'], add.inputs[1]); add.inputs[1].default_value = 0.0
    nt.links.new(n2.outputs['Fac'], add.inputs[1])
    bm = nt.nodes.new('ShaderNodeBump'); bm.inputs['Strength'].default_value = bump; bm.inputs['Distance'].default_value = 0.02
    nt.links.new(add.outputs[0], bm.inputs['Height']); nt.links.new(bm.outputs['Normal'], bs.inputs['Normal'])
    ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].color = hexc(color); ramp.color_ramp.elements[1].color = hexc('#7a5030')
    nt.links.new(n1.outputs['Fac'], ramp.inputs['Fac']); nt.links.new(ramp.outputs['Color'], bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value = rough
    if 'Coat Weight' in bs.inputs: bs.inputs['Coat Weight'].default_value = 0.25
    nt.links.new(bs.outputs['BSDF'], out.inputs['Surface'])
    _mats[name] = m
    return m

def wire_curve(name, pts, radius=0.012, mat=None):
    """Cable como curva con bisel (catenaria entre puntos)."""
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = radius; cu.bevel_resolution = 1
    sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts): sp.points[i].co = (p[0], p[1], p[2], 1.0)
    ob = bpy.data.objects.new(name, cu)
    if mat: ob.data.materials.append(mat)
    bpy.context.scene.collection.objects.link(ob)
    return ob

def catenary(a, b, sag=0.5, n=14):
    pts = []
    for i in range(n + 1):
        t = i / n
        pts.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t - 4 * sag * t * (1 - t)))
    return pts
