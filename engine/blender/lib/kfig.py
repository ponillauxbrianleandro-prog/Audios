"""kfig: kit de figuras estilizadas del motor (se ejecuta DENTRO de Blender, headless).

* Geometría generada por trayectoria: tubos, cintas (tubo aplanado), esquirlas, anillos.
* `Soup`: acumula varias piezas en UNA malla (materiales por pieza, grupos de vértices por hueso) y admite
  una forma clave («freeze») para tela y pelo que se mueven del pose de salida al congelado.
* Esqueleto humanoide parametrizado y pose por «apuntar huesos»: cinemática directa con direcciones del mundo
  (`aim`), que es como se escribe una pose a mano sin perderse en ángulos.

Convenciones de kb: metros, +Z arriba, el personaje mira a -Y (en Godot mira a +Z).
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

import kb


# ----------------------------------------------------------------------------- curvas
def spline(points, n=8):
    """Catmull-Rom por los puntos dados; devuelve (len(points)-1)*n + 1 puntos."""
    P = [Vector(p) for p in points]
    out = []
    for i in range(len(P) - 1):
        p0, p1, p2, p3 = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
        for k in range(n):
            t = k / n
            out.append(0.5 * ((2 * p1) + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    out.append(P[-1].copy())
    return out


def resample(values, count):
    """Interpola linealmente una lista de números a `count` muestras."""
    if len(values) == count:
        return list(values)
    out = []
    for i in range(count):
        x = i * (len(values) - 1) / max(count - 1, 1)
        a = int(math.floor(x))
        b = min(a + 1, len(values) - 1)
        out.append(values[a] + (values[b] - values[a]) * (x - a))
    return out


def _frames(path, hint, hints=None):
    """(T, N, B) en cada punto: N lo más cercano posible a `hint` (o a hints[i]) y perpendicular a la tangente."""
    n = len(path)
    out = []
    prev_n = None
    for i in range(n):
        a, b = path[max(i - 1, 0)], path[min(i + 1, n - 1)]
        T = (b - a)
        T = T.normalized() if T.length > 1e-9 else Vector((0, 0, 1))
        h = Vector(hints[i] if hints else hint)
        N = h - T * h.dot(T)
        if N.length < 1e-6:
            N = prev_n if prev_n is not None else T.orthogonal()
        N = N.normalized()
        out.append((T, N, T.cross(N).normalized()))
        prev_n = N
    return out


# ----------------------------------------------------------------------------- acumulador de mallas
class Soup:
    """Varias piezas en una sola malla. `add` devuelve el rango de vértices; `build` crea el objeto."""

    def __init__(self):
        self.verts, self.faces, self.fmat, self.groups, self.alt = [], [], [], {}, None

    def add(self, verts, faces, mat=0, group=None, alt=None):
        base = len(self.verts)
        self.verts += [Vector(v) for v in verts]
        self.faces += [tuple(base + i for i in f) for f in faces]
        self.fmat += [mat] * len(faces)
        if group:
            self.groups.setdefault(group, []).extend(range(base, base + len(verts)))
        if alt is not None:  # posiciones de la forma clave «freeze» para estos vértices
            if self.alt is None:
                self.alt = {}
            for i, v in enumerate(alt):
                self.alt[base + i] = Vector(v)
        return base

    def build(self, name, materials=None, smooth=True, key="freeze"):
        """materials: lista de materiales (el índice de `add(mat=int)`), o None si las piezas se añadieron con objetos Material
        (la lista se arma sola en orden de aparición). Si hay ambos, los objetos faltantes se agregan al final."""
        mats = list(materials) if materials else []
        idx = []
        for m in self.fmat:
            if isinstance(m, int):
                idx.append(m)
            else:
                if m not in mats:
                    mats.append(m)
                idx.append(mats.index(m))
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(v) for v in self.verts], [], self.faces)
        me.update()
        for m in mats:
            me.materials.append(m)
        for p, mi in zip(me.polygons, idx):
            p.material_index = mi
            p.use_smooth = smooth
        ob = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(ob)
        if self.alt is not None:
            ob.shape_key_add(name="Basis", from_mix=False)
            sk = ob.shape_key_add(name=key, from_mix=False)
            for i, v in enumerate(self.verts):
                sk.data[i].co = self.alt.get(i, v)
        return ob


def tube_data(path, rw, rt=None, sides=8, hint=(0, 0, 1), hints=None):
    """Tubo (o cinta si rw != rt) a lo largo de `path`. rw: radio en el ancho (B); rt: radio en el grosor (N).
    Si el último radio es ~0 la punta se cierra en un vértice. Devuelve (vértices, caras)."""
    path = [Vector(p) for p in path]
    n = len(path)
    rw = resample(rw, n) if isinstance(rw, (list, tuple)) else [rw] * n
    rt = rw if rt is None else (resample(rt, n) if isinstance(rt, (list, tuple)) else [rt] * n)
    fr = _frames(path, hint, hints)
    verts, faces = [], []
    ring_start = []
    for i in range(n):
        T, N, B = fr[i]
        ring_start.append(len(verts))
        for k in range(sides):
            a = 2 * math.pi * k / sides
            verts.append(path[i] + B * (rw[i] * math.cos(a)) + N * (rt[i] * math.sin(a)))
    for i in range(n - 1):
        a, b = ring_start[i], ring_start[i + 1]
        for k in range(sides):
            k2 = (k + 1) % sides
            faces.append((a + k, a + k2, b + k2, b + k))
    # tapa de la punta (el extremo final); la base queda abierta (se esconde dentro del cuerpo)
    if rw[-1] < 1e-4 and rt[-1] < 1e-4:
        apex = len(verts)
        verts.append(path[-1])
        last = ring_start[-1]
        faces = [f for f in faces if not (f[2] >= last and f[3] >= last)]
        for k in range(sides):
            faces.append((ring_start[-2] + k, ring_start[-2] + (k + 1) % sides, apex))
    return verts, faces


def torus_data(R, r, major=40, minor=10, center=(0, 0, 0), axis=(0, 0, 1)):
    ax = Vector(axis).normalized()
    u = ax.orthogonal().normalized()
    v = ax.cross(u).normalized()
    c = Vector(center)
    verts, faces = [], []
    for i in range(major):
        a = 2 * math.pi * i / major
        d = u * math.cos(a) + v * math.sin(a)
        for j in range(minor):
            b = 2 * math.pi * j / minor
            verts.append(c + d * (R + r * math.cos(b)) + ax * (r * math.sin(b)))
    for i in range(major):
        i2 = (i + 1) % major
        for j in range(minor):
            j2 = (j + 1) % minor
            faces.append((i * minor + j, i2 * minor + j, i2 * minor + j2, i * minor + j2))
    return verts, faces


def shard_data(seed, size=(0.1, 0.07, 0.02), points=9):
    """Esquirla convexa irregular (casco convexo de puntos al azar sobre un elipsoide)."""
    rng = random.Random(seed)
    pts = []
    for _ in range(points):
        v = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1)))
        v = v.normalized() * rng.uniform(0.75, 1.0)
        pts.append(Vector((v.x * size[0], v.y * size[1], v.z * size[2])))
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p)
    bmesh.ops.convex_hull(bm, input=list(bm.verts))
    bm.verts.ensure_lookup_table()
    verts = [v.co.copy() for v in bm.verts]
    faces = [tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()
    return verts, faces


def transform_data(verts, M):
    return [M @ Vector(v) for v in verts]


def object_from(name, verts, faces, material=None, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    if material:
        me.materials.append(material)
    for p in me.polygons:
        p.use_smooth = smooth
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


# ----------------------------------------------------------------------------- esqueleto humanoide
def humanoid_joints(P):
    """Posiciones de articulaciones (reposo, de pie, brazos caídos) a partir de proporciones P (metros)."""
    s = P.get("scale", 1.0)
    z = lambda v: v * s
    sx = z(P.get("shoulder_x", 0.215))
    hx = z(P.get("hip_x", 0.095))
    J = {
        "ankle": z(P.get("ankle", 0.085)), "knee": z(P.get("knee", 0.46)), "hip": z(P.get("hip", 0.86)),
        "waist": z(P.get("waist", 0.99)), "chest": z(P.get("chest", 1.15)), "shoulder": z(P.get("shoulder", 1.30)),
        "neck": z(P.get("neck", 1.37)), "head": z(P.get("head", 1.56)), "head_r": z(P.get("head_r", 0.18)),
        "sx": sx, "hx": hx, "uarm": z(P.get("uarm", 0.27)), "farm": z(P.get("farm", 0.25)), "hand": z(P.get("hand", 0.10)),
        "toe": z(P.get("toe", 0.16)), "s": s,
    }
    J["elbow"] = J["shoulder"] - J["uarm"]
    J["wrist"] = J["elbow"] - J["farm"]
    return J


def humanoid_rig(name, J, extra=()):
    """Esqueleto: root > hips > spine > chest > (neck > head | brazos), hips > piernas. `extra`: huesos adicionales."""
    B = [("root", None, (0, 0, 0), (0, 0, 0.1)),
         ("hips", "root", (0, 0, J["hip"]), (0, 0, J["hip"] + 0.12 * J["s"])),
         ("spine", "hips", (0, 0, J["hip"] + 0.12 * J["s"]), (0, 0, J["waist"] + 0.08 * J["s"])),
         ("chest", "spine", (0, 0, J["waist"] + 0.08 * J["s"]), (0, 0, J["neck"])),
         ("neck", "chest", (0, 0, J["neck"]), (0, 0, J["head"] - J["head_r"] * 0.75)),
         ("head", "neck", (0, 0, J["head"] - J["head_r"] * 0.75), (0, 0, J["head"] + J["head_r"]))]
    for side, sg in ((".L", 1), (".R", -1)):
        B += [("upper_arm" + side, "chest", (sg * J["sx"], 0, J["shoulder"]), (sg * J["sx"], 0, J["elbow"])),
              ("forearm" + side, "upper_arm" + side, (sg * J["sx"], 0, J["elbow"]), (sg * J["sx"], 0, J["wrist"])),
              ("hand" + side, "forearm" + side, (sg * J["sx"], 0, J["wrist"]), (sg * J["sx"], 0, J["wrist"] - J["hand"])),
              ("thigh" + side, "hips", (sg * J["hx"], 0, J["hip"]), (sg * J["hx"], 0, J["knee"])),
              ("shin" + side, "thigh" + side, (sg * J["hx"], 0, J["knee"]), (sg * J["hx"], 0, J["ankle"])),
              ("foot" + side, "shin" + side, (sg * J["hx"], 0, J["ankle"]), (sg * J["hx"], -J["toe"], J["ankle"] * 0.45))]
    B += list(extra)
    arm = kb.make_armature(name, B)
    arm.show_in_front = True
    return arm


# ----------------------------------------------------------------------------- pose por «apuntar huesos»
def _update():
    bpy.context.view_layer.update()


def aim(arm, bone, direction, roll=0.0):
    """Gira el hueso (alrededor de su cabeza) para que apunte hacia `direction` (mundo); `roll` en grados sobre su eje.
    Ordenar de padres a hijos: los hijos heredan el movimiento."""
    pb = arm.pose.bones[bone]
    _update()
    cur = (pb.tail - pb.head).normalized()
    tgt = Vector(direction).normalized()
    q = cur.rotation_difference(tgt)
    T = Matrix.Translation(pb.head.copy())
    pb.matrix = T @ q.to_matrix().to_4x4() @ T.inverted() @ pb.matrix
    _update()
    if roll:
        ax = (pb.tail - pb.head).normalized()
        Rr = Matrix.Rotation(math.radians(roll), 4, ax)
        T = Matrix.Translation(pb.head.copy())
        pb.matrix = T @ Rr @ T.inverted() @ pb.matrix
        _update()


def twist(arm, bone, degrees):
    """Gira el hueso sobre su propio eje (cabeza→cola)."""
    aim(arm, bone, (arm.pose.bones[bone].tail - arm.pose.bones[bone].head), roll=degrees)


def move(arm, bone, delta):
    kb.move_bone_world(arm, bone, delta)


def head_pos(arm, bone):
    _update()
    return arm.pose.bones[bone].head.copy()


def tail_pos(arm, bone):
    _update()
    return arm.pose.bones[bone].tail.copy()


def bone_matrix(arm, bone):
    _update()
    return arm.pose.bones[bone].matrix.copy()


def pose_all(arm, spec):
    """spec: lista ordenada de (hueso, dirección|None, roll). dirección None = solo roll."""
    for item in spec:
        bone, d, r = (list(item) + [0.0, 0.0])[:3] if len(item) < 3 else item
        if d is None:
            if r:
                twist(arm, bone, r)
        else:
            aim(arm, bone, d, r)


# ----------------------------------------------------------------------------- utilidades de escena
def to_object_space(vecs, arm):
    """Convierte puntos del mundo a espacio del objeto armadura (identidad en este kit): se deja por claridad."""
    M = arm.matrix_world.inverted()
    return [M @ Vector(v) for v in vecs]


def smooth_all(ob, angle=None):
    for p in ob.data.polygons:
        p.use_smooth = True


def look_dir(yaw_deg, pitch_deg=0.0):
    """Dirección unitaria; yaw 0 = hacia -Y (el frente del personaje), positivo hacia +X."""
    y, p = math.radians(yaw_deg), math.radians(pitch_deg)
    return Vector((math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p)))
