"""
blender/hero.py -- Héroe "Nico-style" en 3D real (bpy), animado por el esqueleto FK de assets/character.py::Rig.
Cada frame: Rig.solve() -> posiciones de articulaciones (px) -> metros -> vértices de grafos Skin (+Subsurf).
Mundo Blender: +X = dirección de marcha, +Y = hacia las tiendas (izquierda de la cámara), +Z = arriba.
"""
import bpy, bmesh, math, sys, os
from mathutils import Vector, Matrix, Euler, Quaternion
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from blender.common import *
from assets.character import Rig, CHAR_PARAMS

S = 0.0043  # px -> m   (420 px = 1.8 m)

def _dk(hexs, k):
    hexs = hexs.lstrip('#'); c = [int(hexs[i:i + 2], 16) for i in (0, 2, 4)]
    return '#%02x%02x%02x' % tuple(int(v * k) for v in c)

def smoothstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)

def gauss(p, c, r):
    return math.exp(-((p - Vector(c)).length_squared) / (r * r))

def _skin_graph(name, verts, edges, radii, mat, subsurf=2, root=0):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], edges, [])
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    sk = ob.modifiers.new('Skin', 'SKIN')
    sk.branch_smoothing = 0.8
    sk.use_smooth_shade = True
    me.skin_vertices.new() if False else None
    layer = me.skin_vertices[0]
    for i, r in enumerate(radii):
        layer.data[i].radius = (r, r)
        layer.data[i].use_root = (i == root)
    ss = ob.modifiers.new('Subsurf', 'SUBSURF'); ss.levels = subsurf; ss.render_levels = subsurf
    ob.data.materials.append(mat)
    return ob

def _orient(ob, p0, p1, up=Vector((0, 0, 1))):
    d = (p1 - p0)
    ob.location = (p0 + p1) / 2
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = d.to_track_quat('Z', 'Y')

class Hero:
    NODES = ['hem', 'waist', 'chest', 'neck', 'shL', 'shR', 'elbowL', 'elbowR', 'wristL', 'wristR']
    def __init__(self, params=None, tag=''):
        self.tag = tag
        self.rig = Rig(params)
        self.rig.k = 1.0
        self.p = self.rig.p
        P = self.p
        # materiales
        tag = self.tag
        M = {}
        M['skin'] = principled(tag + 'skin', P['skin'], rough=0.52, sss=0.12, spec=0.45)
        M['jacket'] = noise_material(tag + 'jacket', _dk(P['jacket'], 0.72), P['jacket'], scale=40, rough=0.78, bump=0.5, detail=4)
        M['rib'] = principled(tag + 'rib', P['jacket_rib'], rough=0.9)
        M['stripe'] = principled(tag + 'stripe', P['jacket_stripe'], rough=0.8)
        M['lining'] = principled(tag + 'lining', P['jacket_lining'], rough=0.95)
        M['jeans'] = noise_material(tag + 'jeans', _dk(P['jeans'], 0.7), P['jeans'], scale=60, rough=0.85, bump=0.45, detail=3)
        M['boots'] = principled(tag + 'boots', P['boots'], rough=0.45, coat=0.3)
        M['sole'] = principled(tag + 'sole', P['boot_sole'], rough=0.8)
        M['shirt'] = noise_material(tag + 'shirt', _dk(P['shirt'], 0.7), P['shirt'], scale=55, rough=0.9, bump=0.3)
        M['gold'] = principled(tag + 'gold', P['chain'], rough=0.2, metal=1.0)
        M['hair_side'] = principled(tag + 'hair_side', P['hair_side'], rough=0.7)
        M['hair'] = gradient_material(tag + 'hair', P['hair_root'], P['hair_tip'], 'Z', 0.07, 0.19, rough=0.4)
        M['frame'] = principled(tag + 'frame', P['glasses_frame'], rough=0.3, metal=0.4)
        M['lens'] = principled(tag + 'lens', '#0b1e2c', rough=0.05, metal=0.2, spec=1.0, coat=1.0)
        M['brow'] = principled(tag + 'brow', '#2a1a14', rough=0.8)
        self.M = M
        # grafos (posiciones iniciales dummy)
        z = Vector((0, 0, 0))
        n = len(self.NODES)
        idx = {k: i for i, k in enumerate(self.NODES)}
        self.idx = idx
        e = [(idx['hem'], idx['waist']), (idx['waist'], idx['chest']), (idx['chest'], idx['neck']), (idx['chest'], idx['shL']), (idx['chest'], idx['shR']),
             (idx['shL'], idx['elbowL']), (idx['shR'], idx['elbowR']), (idx['elbowL'], idx['wristL']), (idx['elbowR'], idx['wristR'])]
        rad = {'hem': 0.195, 'waist': 0.19, 'chest': 0.215, 'neck': 0.10, 'shL': 0.115, 'shR': 0.115, 'elbowL': 0.098, 'elbowR': 0.098, 'wristL': 0.078, 'wristR': 0.078}
        self.jacket = _skin_graph('jacket', [z] * n, e, [rad[k] for k in self.NODES], M['jacket'], 2, root=idx['waist'])
        # jeans
        self.LN = ['pelvis', 'hipL', 'hipR', 'kneeL', 'kneeR', 'ankleL', 'ankleR']
        li = {k: i for i, k in enumerate(self.LN)}
        le = [(li['pelvis'], li['hipL']), (li['pelvis'], li['hipR']), (li['hipL'], li['kneeL']), (li['hipR'], li['kneeR']),
              (li['kneeL'], li['ankleL']), (li['kneeR'], li['ankleR'])]
        lrad = {'pelvis': 0.14, 'hipL': 0.118, 'hipR': 0.118, 'kneeL': 0.092, 'kneeR': 0.092, 'ankleL': 0.074, 'ankleR': 0.074}
        self.jeans = _skin_graph('jeans', [z] * 7, le, [lrad[k] for k in self.LN], M['jeans'], 2, root=0)
        self.li = li
        # cabeza
        self.head = self._build_head()
        self.hair = self._build_hair()
        self.glasses = self._build_glasses()
        for o in (self.hair, self.glasses):
            o.parent = self.head
        # partes orientables
        mk = MB('hero_small')
        self.parts = {}
        def prim(name, mat, kind, **kw):
            b = MB(name)
            if kind == 'cyl': b.cyl(mat, (0, 0, 0), kw['r'], kw['h'], seg=kw.get('seg', 20), r2=kw.get('r2'))
            elif kind == 'sphere': b.sphere(mat, (0, 0, 0), kw['r'], seg=kw.get('seg', 16), sy=kw.get('sy', 1), sz=kw.get('sz', 1))
            elif kind == 'box': b.box(mat, (0, 0, 0), kw['dims'])
            ob = b.finish(smooth=kw.get('smooth', True))[0]
            return ob
        for s in ('L', 'R'):
            self.parts['cuff' + s] = prim('cuff' + s, M['rib'], 'cyl', r=0.082, h=0.075)
            self.parts['hand' + s] = prim('hand' + s, M['skin'], 'sphere', r=0.052, sy=0.85, sz=1.25)
            self.parts['boot' + s] = prim('boot' + s, M['boots'], 'box', dims=(0.285, 0.115, 0.13), smooth=False)
            self.parts['sole' + s] = prim('sole' + s, M['sole'], 'box', dims=(0.30, 0.122, 0.032), smooth=False)
            self.parts['shaft' + s] = prim('shaft' + s, M['boots'], 'cyl', r=0.082, h=0.19)
            self.parts['cuffj' + s] = prim('cuffj' + s, M['jeans'], 'cyl', r=0.088, h=0.06)
        self.parts['hem'] = prim('hem', M['rib'], 'cyl', r=0.2, h=0.085, seg=32)
        self.parts['collar'] = prim('collar', M['jacket'], 'cyl', r=0.125, h=0.1, seg=24)
        self.parts['collar_in'] = prim('collar_in', M['lining'], 'cyl', r=0.108, h=0.104, seg=24)
        self.parts['neckskin'] = prim('neckskin', M['skin'], 'cyl', r=0.062, h=0.14, seg=20)
        self.parts['shirt'] = prim('shirt', M['shirt'], 'cyl', r=0.19, h=0.08, seg=32)
        # cadena
        bpy.ops.mesh.primitive_torus_add(major_radius=0.115, minor_radius=0.009, major_segments=48, minor_segments=8)
        self.chain = bpy.context.object; self.chain.name = 'chain'; self.chain.data.materials.append(M['gold'])
        bpy.ops.mesh.primitive_torus_add(major_radius=0.16, minor_radius=0.0085, major_segments=48, minor_segments=8)
        self.chain2 = bpy.context.object; self.chain2.name = 'chain2'; self.chain2.data.materials.append(M['gold'])
        pb = MB('pend'); pb.box(M['gold'], (0, 0, 0), (0.028, 0.008, 0.04)); self.pend = pb.finish()[0]
        for ob in (self.chain, self.chain2):
            for p_ in ob.data.polygons: p_.use_smooth = True
        self.objs = [self.jacket, self.jeans, self.head] + list(self.parts.values()) + [self.chain, self.chain2, self.pend]

    # ------------------------------------------------------------ cabeza
    def _build_head(self):
        M = self.M
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=40, radius=1.0)
        R = Vector((0.100, 0.077, 0.118))
        col = bm.verts.layers.float_color.new('stubble') if hasattr(bm.verts.layers, 'float_color') else None
        for v in bm.verts:
            d = v.co.copy()
            p = Vector((R.x * d.x, R.y * d.y, R.z * d.z))
            n = Vector((d.x / R.x, d.y / R.y, d.z / R.z)).normalized()
            z = p.z
            # mandíbula afilada
            jt = smoothstep(-0.02, -0.11, z)
            p.y *= (1 - 0.30 * jt)
            if z < -0.03 and p.x > 0:
                p.x *= (1 - 0.10 * jt)
            # cara más plana adelante
            if p.x > 0.05:
                p.x = 0.05 + (p.x - 0.05) * 0.8
            disp = 0.0
            for sy in (1, -1):
                disp += 0.010 * gauss(p, (0.085, sy * 0.032, 0.030), 0.026)    # arco superciliar
                disp -= 0.0075 * gauss(p, (0.085, sy * 0.032, 0.012), 0.020)   # órbita
                disp += 0.009 * gauss(p, (0.066, sy * 0.056, -0.012), 0.028)   # pómulo
                disp -= 0.006 * gauss(p, (0.07, sy * 0.050, -0.045), 0.022)    # mejilla hundida
                disp += 0.010 * gauss(p, (0.075, sy * 0.016, -0.050), 0.020)   # labio sup
            disp += 0.030 * gauss(p, (0.092, 0, -0.012), 0.022)               # nariz (punta)
            disp += 0.012 * gauss(p, (0.088, 0, 0.012), 0.020)                # puente
            disp += 0.010 * gauss(p, (0.075, 0, -0.058), 0.024)               # labio inf
            disp += 0.016 * gauss(p, (0.070, 0, -0.100), 0.026)               # mentón
            disp += 0.009 * gauss(p, (0.085, 0, 0.040), 0.030)                # frente
            p += n * disp
            # mentón hacia delante
            p.x += 0.01 * gauss(p, (0.07, 0, -0.105), 0.03)
            v.co = p
            if col is not None:
                w = smoothstep(-0.015, -0.075, p.z) * smoothstep(-0.005, 0.03, p.x) * (1 - smoothstep(0.045, 0.075, abs(p.y))) * 0.9
                w += 0.7 * gauss(p, (0.055, 0, -0.045), 0.05) * (p.x > 0)
                w = min(1.0, w)
                v[col] = (w, w, w, 1.0)
        # orejas
        for sy in (1, -1):
            bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=1.0,
                                      matrix=Matrix.Translation((-0.012, sy * 0.080, -0.006)) @ Matrix.Diagonal((0.012, 0.007, 0.030, 1)))
        me = bpy.data.meshes.new('head'); bm.to_mesh(me); bm.free()
        for p_ in me.polygons: p_.use_smooth = True
        ob = bpy.data.objects.new('head', me)
        bpy.context.scene.collection.objects.link(ob)
        # material con barba
        m = bpy.data.materials.new(self.tag + 'skin_head'); m.use_nodes = True
        nt = m.node_tree
        bs = nt.nodes.get('Principled BSDF')
        bs.inputs['Base Color'].default_value = hexc(self.p['skin'])
        bs.inputs['Roughness'].default_value = 0.5
        if 'Subsurface Weight' in bs.inputs: bs.inputs['Subsurface Weight'].default_value = 0.14
        bs.inputs['Subsurface Radius'].default_value = (1.0, 0.35, 0.2) if 'Subsurface Radius' in bs.inputs else None
        attr = nt.nodes.new('ShaderNodeAttribute'); attr.attribute_name = 'stubble'
        mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'
        mix.inputs['B'].default_value = hexc('#2a1a16')
        mix.inputs['A'].default_value = hexc(self.p['skin'])
        sep = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(attr.outputs['Color'], sep.inputs[0])
        mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = 0.8
        nt.links.new(sep.outputs[0], mul.inputs[0])
        nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 900
        gate = nt.nodes.new('ShaderNodeMath'); gate.operation = 'GREATER_THAN'; gate.inputs[1].default_value = 0.52
        nt.links.new(nz.outputs['Fac'], gate.inputs[0])
        f2 = nt.nodes.new('ShaderNodeMath'); f2.operation = 'MULTIPLY'
        nt.links.new(mul.outputs[0], f2.inputs[0]); nt.links.new(gate.outputs[0], f2.inputs[1])
        f3 = nt.nodes.new('ShaderNodeMath'); f3.operation = 'ADD'
        nt.links.new(f2.outputs[0], f3.inputs[0]); nt.links.new(mul.outputs[0], f3.inputs[1]); f3.inputs[1].default_value = 0.0
        nt.links.new(f3.outputs[0], mix.inputs['Factor'])
        nt.links.new(mix.outputs['Result'], bs.inputs['Base Color'])
        ob.data.materials.append(m)
        # cejas
        for sy in (1, -1):
            b = MB('brow'); b.box(self.M['brow'], (0.092, sy * 0.032, 0.0425), (0.012, 0.042, 0.008), rot=(sy * 0.12, 0, 0))
            o = b.finish()[0]; o.parent = ob
        return ob

    def _build_hair(self):
        M = self.M
        bm = bmesh.new()
        # --- fade / cabello corto
        bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=32, radius=1.0)
        R = Vector((0.106, 0.083, 0.124))
        rm = []
        for v in bm.verts:
            p = Vector((R.x * v.co.x, R.y * v.co.y, R.z * v.co.z))
            v.co = p
        for f in list(bm.faces):
            c = f.calc_center_median()
            if c.z < -0.025 or (c.x > 0.03 and c.z < 0.052) or (c.x > 0.0 and abs(c.y) < 0.05 and c.z < 0.075):
                bm.faces.remove(f)
        for v in list(bm.verts):
            if not v.link_faces: bm.verts.remove(v)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new('fade'); bm.to_mesh(me); bm.free()
        for p_ in me.polygons: p_.use_smooth = True
        fade = bpy.data.objects.new('fade', me); bpy.context.scene.collection.objects.link(fade)
        fade.data.materials.append(M['hair_side'])
        # --- jopo (pompadour)
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=56, v_segments=36, radius=1.0)
        for v in bm.verts:
            d = v.co.copy()
            p = Vector((0.118 * d.x + 0.025, 0.080 * d.y, 0.052 * d.z + 0.092))
            fwd = max(0.0, (p.x - 0.0) / 0.15)
            p.z += 0.045 * fwd ** 1.5 + 0.012 * (1 - abs(p.y) / 0.078)       # ola ascendente al frente
            p.x += 0.025 * fwd ** 2
            # ranuras tipo mechón
            p.z += 0.0035 * math.sin(p.y * 170) * (1 if d.z > 0 else 0)
            v.co = p
        me = bpy.data.meshes.new('quiff'); bm.to_mesh(me); bm.free()
        for p_ in me.polygons: p_.use_smooth = True
        q = bpy.data.objects.new('quiff', me); bpy.context.scene.collection.objects.link(q)
        q.data.materials.append(M['hair'])
        q.parent = self.head if hasattr(self, 'head') else None
        # puntas magenta
        tufts = MB('tufts')
        for (y, h) in ((-0.025, 0.0), (0.0, 0.025), (0.026, 0.008)):
            tufts.cyl(principled(self.tag + 'tuft', self.p['hair_tip'], rough=0.4), (0.165, y, 0.165 + h), 0.013, 0.07, axis='X', r2=0.001, seg=10)
        for o in tufts.finish(smooth=True):
            o.parent = q
        fade.parent = q
        fade.location = (0, 0, 0)
        return q

    def _build_glasses(self):
        M = self.M
        b = MB('glasses')
        for sy in (1, -1):
            b.box(M['lens'], (0.100, sy * 0.035, 0.006), (0.006, 0.046, 0.032))
            b.box(M['frame'], (0.1015, sy * 0.035, 0.0225), (0.0075, 0.050, 0.004))
            b.box(M['frame'], (0.1015, sy * 0.035, -0.0105), (0.0075, 0.050, 0.004))
            b.box(M['frame'], (0.1015, sy * 0.059, 0.006), (0.0075, 0.004, 0.036))
            b.box(M['frame'], (0.1015, sy * 0.011, 0.006), (0.0075, 0.004, 0.036))
            b.box(M['frame'], (0.040, sy * 0.0765, 0.016), (0.120, 0.004, 0.006))        # patilla
        b.box(M['frame'], (0.1015, 0, 0.016), (0.0075, 0.016, 0.004))                     # puente
        objs = b.finish()
        # unir en un empty
        root = bpy.data.objects.new('glasses', None); bpy.context.scene.collection.objects.link(root)
        for o in objs: o.parent = root
        return root

    # ------------------------------------------------------------ pose
    def B(self, name, ox=0.0, oy=0.0):
        X, Y, Z = self.rig.J[name]
        return Vector((X * S + ox, -Z * S + oy, Y * S))

    def pose(self, pose, x, y):
        """Actualiza todo el modelo. (x,y) = posición mundo (m) bajo la pelvis."""
        r = self.rig
        r.setup(pose, 0, 0)
        # los brazos del rig usan sF/sR (hombros): ya están en J
        B = lambda n: self.B(n, x, y)
        # chaqueta
        pel = B('pelvis'); chest = B('chest'); neck = B('neck')
        waist = B('waist')
        tw = (chest - waist)
        jv = self.jacket.data.vertices
        pts = {'hem': Vector((waist.x - (chest.x - waist.x) * 0.35, waist.y, pel.z - 0.10)), 'waist': waist + Vector((0, 0, -0.02)), 'chest': chest + Vector((0, 0, 0.0)), 'neck': neck + Vector((0, 0, -0.07)),
               'shL': B('shL') + Vector((0, 0.0, -0.01)), 'shR': B('shR') + Vector((0, 0.0, -0.01)),
               'elbowL': B('elbowL'), 'elbowR': B('elbowR'), 'wristL': B('wristL'), 'wristR': B('wristR')}
        for k, i in self.idx.items():
            jv[i].co = pts[k]
        self.jacket.data.update()
        # jeans
        lv = self.jeans.data.vertices
        lp = {'pelvis': pel + Vector((0, 0, -0.02)), 'hipL': B('hipL'), 'hipR': B('hipR'), 'kneeL': B('kneeL'), 'kneeR': B('kneeR'),
              'ankleL': B('ankleL') + Vector((0, 0, 0.0)), 'ankleR': B('ankleR')}
        for k, i in self.li.items():
            lv[i].co = lp[k]
        self.jeans.data.update()
        # botas
        for s in ('L', 'R'):
            an, heel, toe = B('ankle' + s), B('heel' + s), B('toe' + s)
            d = (toe - heel); d.normalize()
            q = d.to_track_quat('X', 'Z')
            boot = self.parts['boot' + s]; sole = self.parts['sole' + s]; shaft = self.parts['shaft' + s]
            base = (heel + toe) / 2
            for ob, off in ((boot, Vector((0.01, 0, 0.075))), (sole, Vector((0.012, 0, 0.016)))):
                ob.rotation_mode = 'QUATERNION'; ob.rotation_quaternion = q
                ob.location = base + q @ off
            # caña de la bota hacia la rodilla
            kn = B('knee' + s)
            axis = (kn - an); L = axis.length; axis.normalize()
            shaft.rotation_mode = 'QUATERNION'; shaft.rotation_quaternion = axis.to_track_quat('Z', 'Y')
            shaft.location = an + axis * 0.07
            cj = self.parts['cuffj' + s]; cj.rotation_mode = 'QUATERNION'; cj.rotation_quaternion = axis.to_track_quat('Z', 'Y')
            cj.location = an + axis * 0.19
        # puños y manos
        for s in ('L', 'R'):
            el, wr, hd = B('elbow' + s), B('wrist' + s), B('hand' + s)
            ax = (wr - el); ax.normalize()
            cuff = self.parts['cuff' + s]; cuff.rotation_mode = 'QUATERNION'; cuff.rotation_quaternion = ax.to_track_quat('Z', 'Y')
            cuff.location = wr - ax * 0.015
            hand = self.parts['hand' + s]; hand.rotation_mode = 'QUATERNION'
            hax = (hd - wr); hax.normalize(); hand.rotation_quaternion = hax.to_track_quat('Z', 'Y')
            hand.location = wr + hax * 0.06
        # torso: dobladillo, camisa, cuello, collar
        sp = (chest - waist).normalized()
        hem = self.parts['hem']; hem.rotation_mode = 'QUATERNION'
        rotq = Vector((0, 0, 1)).rotation_difference(Vector((sp.x * 0.5, sp.y * 0.5, 1)).normalized())
        yawq = Quaternion((0, 0, 1), math.radians(-0)) 
        th = math.radians(r.pose.get('yaw', 0.0))
        yaw_q = Quaternion((0, 0, 1), th)
        hem.rotation_quaternion = yaw_q @ rotq
        hem.location = Vector((pts['hem'].x, pts['hem'].y, pts['hem'].z + 0.03))
        hem.scale = (1.0, 1.0, 1.0)
        shirt = self.parts['shirt']; shirt.rotation_mode = 'QUATERNION'; shirt.rotation_quaternion = yaw_q @ rotq
        shirt.location = hem.location + Vector((0, 0, -0.065)); shirt.scale = (1.0, 1.0, 1.0)
        # cuello y collar
        nk = self.B('neck', x, y)
        collar = self.parts['collar']; collar.rotation_mode = 'QUATERNION'; collar.rotation_quaternion = yaw_q
        collar.location = nk + Vector((0.0, 0, -0.02))
        collar.scale = (1.0, 1.1, 1.0)
        ci = self.parts['collar_in']; ci.rotation_mode = 'QUATERNION'; ci.rotation_quaternion = yaw_q
        ci.location = nk + Vector((0.0, 0, -0.018)); ci.scale = (1.0, 1.1, 1.0)
        ns = self.parts['neckskin']; ns.location = nk + Vector((0.01 * math.cos(th), 0.01 * math.sin(th), 0.04))
        # cabeza
        hd = self.B('head', x, y)
        hy = math.radians(r.pose.get('head_yaw', r.pose.get('yaw', 0.0)))
        pitch = math.radians(r.pose.get('head_pitch', 0.0))
        self.head.rotation_mode = 'ZYX'
        self.head.rotation_euler = Euler((0, pitch * 0.8, hy), 'XYZ')
        self.head.location = hd + Vector((0, 0, 0.0))
        # cadena
        self.chain.rotation_euler = Euler((0, 0, th), 'XYZ'); self.chain.location = nk + Vector((0.03 * math.cos(th), 0.03 * math.sin(th), -0.075))
        self.chain.scale = (1.0, 1.1, 0.8)
        self.chain2.rotation_euler = Euler((0, 0, th), 'XYZ'); self.chain2.location = nk + Vector((0.05 * math.cos(th), 0.05 * math.sin(th), -0.17))
        self.chain2.scale = (1.0, 1.2, 0.7)
        self.pend.location = nk + Vector((0.25 * math.cos(th), 0.25 * math.sin(th), -0.31)); self.pend.rotation_euler = Euler((0, 0, th), 'XYZ')
        self.pend.location = nk + Vector((0.205 * math.cos(th), 0.205 * math.sin(th), -0.285))

def smoke():
    sc = reset((960, 540), 24)
    sky_world(10, 235, 0.35)
    add_light_sun((62, 0, 235), 3.2)
    sc.view_settings.look = 'None'; sc.view_settings.exposure = -0.3
    fl = principled('floor', '#7a7a80', rough=0.9)
    b = MB('floor'); b.box(fl, (0, 0, -0.05), (40, 40, 0.1)); b.finish()
    h = Hero()
    return sc, h

if __name__ == '__main__':
    import time
    sc, h = smoke()
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.lens = 50
    poses = {
        'walk': (dict(yaw=0, phase=0.7, amp=1, lean=4, shoulder_twist=8), (0.5, -5.2, 1.3)),
        'back': (dict(yaw=75, head_yaw=75, amp=0, stance_w=22, arm_R=-12, elbow_R=50, arm_L=-10, elbow_L=48), (-5.2, -1.6, 1.5)),
        'front': (dict(yaw=-35, head_yaw=-40, amp=0), (3.6, -3.6, 1.3)),
    }
    for name, (ps, cl) in poses.items():
        h.pose(ps, 0, 0)
        cam.location = cl
        tgt = Vector((0, 0, 0.95)); d = tgt - Vector(cl)
        cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = f'/tmp/claude-0/b/hero_{name}.png'
        t = time.time(); bpy.ops.render.render(write_still=True); print(name, round(time.time() - t, 1), 's')
