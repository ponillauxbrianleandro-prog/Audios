#!/usr/bin/env python3
"""Criaturas 3D con pelo en hebras (Blender/Cycles por `bpy`) en lugar del relieve 2.5D de `creature.py`.

Método (todo generado por código, sin IA de imágenes):
  1. El esqueleto de esferas de `creature.build()` (columna, cráneo, mandíbula, cuatro patas con IK, cola) en pose de reposo se convierte en una SUPERFICIE:
     campo de distancia (unión de esferas, suavizado) → marching cubes → malla de topología fija.
  2. Cada cuadro, la pose pedida (`build(spec, **pose)`) mueve la malla por «skinning» de traslación respecto de las esferas vecinas (los tubos de esferas son isótropos,
     por eso la piel sigue la pose sin romperse): músculo y piel se mueven con los huesos; los ojos, dientes y garras son esferas aparte.
  3. Pelo: decenas de miles de hebras (Hair Curves de Blender) con raíz sobre la malla, dirección por campo de flujo en reposo (hacia atrás en el lomo, hacia abajo en
     patas y vientre, hacia atrás desde el hocico en la cabeza), melena más larga en cuello y hombros, mechones, punta oscura, color por zonas (`spec["paint"]`), balanceo suave.
  4. Render con la CÁMARA EXACTA del motor (mismo pinhole + horizonte desplazado → lens shift), recortado al rectángulo del animal, Cycles + OIDN, salida EXR lineal RGBA.

Entorno: `.venv_bpy`.  Uso de prueba:   .venv_bpy/bin/python criatura_3d.py prueba salida.png [px]
"""
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import creature as C  # noqa: E402
from util import smoothstep, lerp  # noqa: E402

C.Builder.FIJO = True       # misma cantidad de esferas en toda pose (en este proceso; el respaldo 2.5D del proceso principal no se toca)
CACHE = AQUI.parent / "assets" / "criatura3d"
VOX = 0.0065                # tamaño de voxel del campo de distancia (unidades de reposo ≈ metros)
LOD = {"cerca": 100000, "medio": 52000, "lejos": 22000}
P_HEBRA = 5                 # puntos por hebra


# =============================================================================================== malla de reposo
def _esferas_reposo(spec):
    c, r, rest, cid = C.build(spec)
    s = spec["scale"]
    return rest, r / s, cid


def malla_reposo(spec, cids=(C.SKIN,), vox=VOX, suave=1.7):
    from scipy.ndimage import gaussian_filter
    from skimage import measure
    rest, R, cid = _esferas_reposo(spec)
    k = np.isin(cid, cids)
    P, Rr = rest[k], R[k]
    lo = (P - Rr[:, None]).min(0) - 0.06
    hi = (P + Rr[:, None]).max(0) + 0.06
    n = np.ceil((hi - lo) / vox).astype(int)
    sdf = np.full(n, 0.5, np.float32)
    for p, rr in zip(P, Rr):
        a = np.maximum(np.floor((p - rr - 0.03 - lo) / vox).astype(int), 0)
        b = np.minimum(np.ceil((p + rr + 0.03 - lo) / vox).astype(int) + 1, n)
        gx = lo[0] + (np.arange(a[0], b[0]) + 0.0) * vox
        gy = lo[1] + (np.arange(a[1], b[1]) + 0.0) * vox
        gz = lo[2] + (np.arange(a[2], b[2]) + 0.0) * vox
        d = np.sqrt((gx[:, None, None] - p[0]) ** 2 + (gy[None, :, None] - p[1]) ** 2 + (gz[None, None, :] - p[2]) ** 2) - rr
        sub = sdf[a[0]:b[0], a[1]:b[1], a[2]:b[2]]
        np.minimum(sub, d.astype(np.float32), out=sub)
    sdf = gaussian_filter(sdf, suave)                                  # funde las uniones entre esferas (el «fuse» del 2.5D)
    v, f, nrm, _ = measure.marching_cubes(sdf, level=0.0012, spacing=(vox, vox, vox))
    v = v + lo
    # suavizado laplaciano suave (quita el escalonado)
    import trimesh
    m = trimesh.Trimesh(v, f, process=False)
    trimesh.smoothing.filter_taubin(m, lamb=0.5, nu=-0.53, iterations=12)
    v, f = np.asarray(m.vertices), np.asarray(m.faces)
    nv = np.asarray(m.vertex_normals)
    return v, f, nv


def _skin_idx(cid):
    return np.nonzero((cid == C.SKIN) | (cid == C.JAW))[0]


def pesos_skin(puntos, spec, K=10, sigma=0.022, grupo=None):
    """Para cada punto en reposo: índices (dentro de las esferas de piel: cuerpo + mandíbula) y pesos normalizados.
    `grupo`: None (todas) | 'cuerpo' | 'mandibula' → solo se pesa contra las esferas de esa malla."""
    from scipy.spatial import cKDTree
    rest, R, cid = _esferas_reposo(spec)
    S = _skin_idx(cid)
    P, Rr, cs = rest[S], R[S], cid[S]
    sel = np.arange(len(S)) if grupo is None else np.nonzero(cs == (C.JAW if grupo == "mandibula" else C.SKIN))[0]
    tree = cKDTree(P[sel])
    d, ii = tree.query(puntos, k=min(K, len(sel)))
    idx = sel[ii]
    sup = np.maximum(d - Rr[idx], 0.0)                                  # distancia a la superficie de cada esfera
    w = np.exp(-(sup / sigma) ** 2) + 1e-6
    w /= w.sum(1, keepdims=True)
    if idx.shape[1] < K:                                                # relleno para que el arreglo sea rectangular
        pad = K - idx.shape[1]
        idx = np.concatenate([idx, np.repeat(idx[:, :1], pad, 1)], 1)
        w = np.concatenate([w, np.zeros((len(w), pad), w.dtype)], 1)
    return idx.astype(np.int32), w.astype(np.float32)


def albedo(spec, v, nrm):
    """Color de reposo por vértice (mismas zonas que el 2.5D: cuello rojizo, hocico claro con antifaz, cola anillada, patas oscuras, vientre claro)."""
    dorsal, flank, ventral = (np.array(spec[q], np.float32) for q in ("dorsal", "flank", "ventral"))
    ny = nrm[:, 1]
    tv = smoothstep(-0.30, 0.60, ny)[:, None]
    tb = smoothstep(0.05, -0.70, ny)[:, None]
    alb = lerp(flank[None], dorsal[None], tv) * np.ones((len(v), 1), np.float32)
    alb = lerp(alb, ventral[None], tb)
    if spec.get("bars"):
        bars = smoothstep(0.50, 0.78, C.n3(v * np.array([1.0, 0.12, 0.3]), 2.6)) * (1 - tb[:, 0]) * (v[:, 0] < 0.5) * (v[:, 1] > 0.2)
        alb = alb * (1 - spec["bars"] * bars[:, None])
    if spec.get("paint"):
        alb = spec["paint"](alb.astype(np.float32), v.astype(np.float32), smoothstep, lerp, C.n3, np.ones(len(v), np.float32))
    if spec.get("fur"):                                                  # como el 2.5D: hocico y mejillas crema, antifaz oscuro alrededor del ojo
        cream = (smoothstep(0.60, 0.70, v[:, 0]) * smoothstep(0.255, 0.185, v[:, 1]))[:, None]
        alb = lerp(alb, ventral[None] * 1.05, 0.75 * cream)
        rest, R, cid = _esferas_reposo(spec)
        ojos = rest[cid == C.EYE]
        if len(ojos):
            from scipy.spatial import cKDTree
            d, _ = cKDTree(ojos).query(v, k=1)
            alb = alb * (1 - 0.70 * np.exp(-(d / 0.030) ** 2))[:, None]
    low = smoothstep(0.16, 0.02, v[:, 1])[:, None]
    alb = lerp(alb, flank[None] * 0.62, low * 0.7)
    snout = (smoothstep(0.80, 0.88, v[:, 0]) * (v[:, 1] > 0.43))[:, None]
    alb = alb * (1 - 0.35 * snout)
    return np.clip(alb, 0.02, 1.0).astype(np.float32)


# =============================================================================================== campo de flujo y pelo
def flujo_reposo(rp):
    """Dirección del pelo (unitaria) en coordenadas de reposo: x adelante, y arriba, z derecha."""
    n = len(rp)
    back = np.tile(np.array([-1.0, -0.12, 0.0]), (n, 1))
    nose = np.array([1.15, 0.10, 0.0])
    head = smoothstep(0.40, 0.56, rp[:, 0])
    rad = rp - nose
    rad /= np.linalg.norm(rad, axis=1, keepdims=True) + 1e-9
    rad[:, 0] -= 0.60
    F = back * (1 - head)[:, None] + rad * head[:, None]
    leg = smoothstep(0.30, 0.17, rp[:, 1]) * (rp[:, 0] > -0.55)           # patas: el pelo cae a lo largo del miembro
    F = F * (1 - leg)[:, None] + np.array([0.0, -1.0, 0.0]) * leg[:, None]
    belly = smoothstep(0.30, 0.22, rp[:, 1]) * (1 - leg)
    F[:, 1] -= 0.5 * belly
    F /= np.linalg.norm(F, axis=1, keepdims=True) + 1e-9
    return F


def largo_pelo(spec, rp):
    fur = spec.get("fur") or {}
    L0 = 0.0215 * fur.get("len", 1.0)
    L = np.full(len(rp), L0, np.float32)
    ruff = smoothstep(0.26, 0.40, rp[:, 0]) * smoothstep(0.58, 0.46, rp[:, 0]) * smoothstep(0.30, 0.42, rp[:, 1])
    L *= 1 + 0.9 * fur.get("ruff", 1.0) * ruff                           # melena de cuello y hombros
    head = smoothstep(0.56, 0.66, rp[:, 0])
    L *= 1 - 0.55 * head                                                 # cara de pelo corto
    leg = smoothstep(0.30, 0.17, rp[:, 1]) * (rp[:, 0] > -0.55)
    L *= 1 - 0.40 * leg
    L *= 1 + 0.25 * smoothstep(0.25, 0.20, rp[:, 1])                      # vientre más largo
    return L


def generar_pelo(spec, v, f, nrm, alb, n_max, gv):
    rng = np.random.default_rng(int(spec.get("seed", 5)) + 11)
    tri = v[f]
    area = 0.5 * np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
    pr = area / area.sum()
    ti = rng.choice(len(f), size=n_max, p=pr)
    u = rng.random((n_max, 2))
    flip = u.sum(1) > 1
    u[flip] = 1 - u[flip]
    bary = np.stack([1 - u.sum(1), u[:, 0], u[:, 1]], 1)
    p0 = np.einsum("ij,ijk->ik", bary, tri[ti])
    n0 = np.einsum("ij,ijk->ik", bary, nrm[f[ti]])
    n0 /= np.linalg.norm(n0, axis=1, keepdims=True) + 1e-9
    col = np.einsum("ij,ijk->ik", bary, alb[f[ti]])
    d = flujo_reposo(p0)
    L = largo_pelo(spec, p0) * rng.uniform(0.75, 1.3, n_max).astype(np.float32)
    # forma de la hebra: sale con un poco de la normal y se tumba hacia el flujo
    pts = np.zeros((n_max, P_HEBRA, 3), np.float32)
    pts[:, 0] = p0
    dirn = n0 * 0.70 + d * 0.55
    dirn /= np.linalg.norm(dirn, axis=1, keepdims=True)
    cur = p0.copy()
    for j in range(1, P_HEBRA):
        t = j / (P_HEBRA - 1)
        dirn = dirn * (1 - 0.40 * t) + d * 0.40 * t + np.array([0, -0.35, 0]) * (L / 0.03)[:, None] * 0.06 * t   # y un poco de caída por peso
        dirn /= np.linalg.norm(dirn, axis=1, keepdims=True)
        cur = cur + dirn * (L / (P_HEBRA - 1))[:, None]
        pts[:, j] = cur
    col = col * rng.uniform(0.90, 1.10, (n_max, 1)).astype(np.float32)
    return dict(grupo=gv[f[ti, 0]].astype(np.int8), pts=pts, col=np.clip(col, 0.02, 1).astype(np.float32), L=L.astype(np.float32), n0=n0.astype(np.float32), fase=rng.random(n_max).astype(np.float32),
                grosor=rng.uniform(0.7, 1.35, n_max).astype(np.float32))


def preparar(spec, nombre, n_pelos=max(LOD.values())):
    """Calcula y guarda (npz) todo lo que no cambia entre cuadros."""
    CACHE.mkdir(parents=True, exist_ok=True)
    f_npz = CACHE / ("reposo_%s_%d_v2.npz" % (nombre, n_pelos))
    if f_npz.exists():
        return dict(np.load(f_npz))
    t0 = time.time()
    _, _, cid0 = _esferas_reposo(spec)
    tiene_mand = bool((cid0 == C.JAW).any())
    vA, fA, nA = malla_reposo(spec, (C.SKIN,))
    if tiene_mand:
        vB, fB, nB = malla_reposo(spec, (C.JAW,), suave=1.0)
        v = np.concatenate([vA, vB]); f = np.concatenate([fA, fB + len(vA)]); nrm = np.concatenate([nA, nB])
        gv = np.concatenate([np.zeros(len(vA), np.int8), np.ones(len(vB), np.int8)])
    else:
        v, f, nrm, gv = vA, fA, nA, np.zeros(len(vA), np.int8)
    alb = albedo(spec, v, nrm)
    idx = np.zeros((len(v), 10), np.int32); w = np.zeros((len(v), 10), np.float32)
    for g, nom in ((0, "cuerpo"), (1, "mandibula")):
        m = gv == g
        if m.any():
            idx[m], w[m] = pesos_skin(v[m], spec, grupo=nom)
    D = dict(v=v.astype(np.float32), f=f.astype(np.int32), nrm=nrm.astype(np.float32), alb=alb, idx=idx, w=w, gv=gv)
    if spec.get("fur"):
        H = generar_pelo(spec, v, f, nrm, alb, n_pelos, gv)
        pi = np.zeros((n_pelos * P_HEBRA, 6), np.int32); pw = np.zeros((n_pelos * P_HEBRA, 6), np.float32)
        gp = np.repeat(H["grupo"], P_HEBRA)
        for g, nom in ((0, "cuerpo"), (1, "mandibula")):
            m = gp == g
            if m.any():
                pi[m], pw[m] = pesos_skin(H["pts"].reshape(-1, 3)[m], spec, K=6, sigma=0.03, grupo=nom)
        D.update(h_pts=H["pts"], h_col=H["col"], h_L=H["L"], h_fase=H["fase"], h_grosor=H["grosor"], h_idx=pi, h_w=pw)
    np.savez_compressed(f_npz, **D)
    print("reposo %s: %d vértices, %d caras, %s hebras (%.0f s)" % (nombre, len(v), len(f), n_pelos if spec.get("fur") else 0, time.time() - t0), flush=True)
    return D


# =============================================================================================== deformación por cuadro
def deformar(spec, D, req, lod_n=None, t=0.0):
    """req: dict con c, r, rest, cid (salida de build), heading, pos.  Devuelve vértices y puntos de pelo en el mundo del motor (x, y arriba, z fondo)."""
    c, r, rest, cid = req["c"], req["r"], req["rest"], req["cid"]
    s = spec["scale"]
    ks = (cid == C.SKIN) | (cid == C.JAW)
    Cp, Rp = c[ks], rest[ks]
    ch, sh = math.cos(req["heading"]), math.sin(req["heading"])
    pos = np.asarray(req["pos"], np.float64)

    def piel(pt0, idx, w):
        off = (pt0[:, None, :] - Rp[idx]) * s                            # vector desde la esfera (reposo, a escala real)
        pp = (Cp[idx] + off) * w[..., None]
        return pp.sum(1)

    def mundo(a):
        return np.column_stack([a[:, 0] * ch - a[:, 2] * sh, a[:, 1], a[:, 0] * sh + a[:, 2] * ch]) + pos

    V = mundo(piel(D["v"].astype(np.float64), D["idx"], D["w"]))
    out = dict(V=V.astype(np.float32))
    if "h_pts" in D:
        n = lod_n or D["h_pts"].shape[0]
        n = min(n, D["h_pts"].shape[0])
        pts0 = D["h_pts"][:n].reshape(-1, 3).astype(np.float64)
        PP = piel(pts0, D["h_idx"][:n * P_HEBRA], D["h_w"][:n * P_HEBRA]).reshape(n, P_HEBRA, 3)
        # balanceo: la mitad exterior de cada hebra ondula con el viento (mismo viento para vecinas = mechones coherentes)
        tj = np.linspace(0, 1, P_HEBRA)[None, :, None] ** 2
        fz = D["h_fase"][:n]
        ph = 2 * math.pi * (0.55 * t + 1.7 * D["h_pts"][:n, 0, 0] + 1.3 * D["h_pts"][:n, 0, 2])
        amp = 0.0045 * (D["h_L"][:n] / 0.025)
        sway = np.stack([np.sin(ph + fz * 1.5), 0.3 * np.sin(1.4 * ph + 2.0), np.cos(ph * 0.8 + fz)], 1) * amp[:, None]
        PP = PP + sway[:, None, :] * tj * s
        out["P"] = np.stack([PP[..., 0] * ch - PP[..., 2] * sh, PP[..., 1], PP[..., 0] * sh + PP[..., 2] * ch], -1).astype(np.float32) + pos.astype(np.float32)
        out["n"] = n
    return out


# =============================================================================================== Blender
class Escena:
    def __init__(self, spec, nombre="VET", muestras=12, lod="medio", n_pelos=None):
        import bpy
        import mathutils as mu
        self.bpy, self.mu = bpy, mu
        self.spec = spec
        self.nombre = nombre
        self.D = preparar(spec, nombre)
        self.muestras = muestras
        global _BPY_INIT
        if not _BPY_INIT:                                                  # la primera especie parte de una escena vacía; las demás, de escenas nuevas (no se pisan)
            bpy.ops.wm.read_factory_settings(use_empty=True)
            sc = bpy.context.scene
            _BPY_INIT = True
        else:
            sc = bpy.data.scenes.new("esc_" + nombre)
        self.sc = sc
        sc.render.engine = "CYCLES"
        cy = sc.cycles
        cy.device = "CPU"; cy.samples = muestras; cy.use_denoising = True; cy.denoiser = "OPENIMAGEDENOISE"
        cy.max_bounces = 4; cy.diffuse_bounces = 2; cy.glossy_bounces = 3; cy.transmission_bounces = 1
        cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.03
        try:
            sc.cycles_curves.shape = "RIBBONS"; sc.cycles_curves.subdivisions = 1; sc.cycles_curves.minimum_width = 0.0
        except Exception:                                                 # noqa: BLE001
            pass
        sc.render.threads_mode = "FIXED"; sc.render.threads = 4
        sc.render.film_transparent = True
        sc.render.image_settings.file_format = "OPEN_EXR"; sc.render.image_settings.color_mode = "RGBA"; sc.render.image_settings.color_depth = "16"
        sc.view_settings.view_transform = "Raw"
        self._materiales()
        self.piel = None
        self.pelo = None
        self.extras = None
        self.eyes = []
        cam = bpy.data.cameras.new("cam")
        self.cam = bpy.data.objects.new("cam", cam)
        sc.collection.objects.link(self.cam); sc.camera = self.cam
        self.sol = bpy.data.objects.new("sol", bpy.data.lights.new("sol", "SUN")); sc.collection.objects.link(self.sol)
        self.sol.data.angle = math.radians(3.0)
        self.suelo = self._malla("suelo", np.array([[-30, -30, 0], [30, -30, 0], [30, 30, 0], [-30, 30, 0]], np.float32), np.array([[0, 1, 2], [0, 2, 3]], np.int32), [], suave=False)
        self.suelo.visible_camera = False                                  # solo rebota luz (verdosa/cálida) sobre el vientre y las patas
        self.mundo = bpy.data.worlds.new("mundo"); self.mundo.use_nodes = True; sc.world = self.mundo
        self.t_render = []

    # -------------------------------------------------------------- materiales
    def _materiales(self):
        bpy = self.bpy
        def mat(nombre):
            m = bpy.data.materials.new(nombre); m.use_nodes = True
            return m, m.node_tree.nodes, m.node_tree.links
        # piel: color por vértice (atributo «alb»), mate
        m, N, L = mat("piel")
        pb = N["Principled BSDF"]
        at = N.new("ShaderNodeAttribute"); at.attribute_name = "alb"; at.attribute_type = "GEOMETRY"
        L.new(at.outputs["Color"], pb.inputs["Base Color"])
        pb.inputs["Roughness"].default_value = 0.78
        pb.inputs["Specular IOR Level"].default_value = 0.25
        ar = N.new("ShaderNodeAttribute"); ar.attribute_name = "rest"; ar.attribute_type = "GEOMETRY"
        nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 160.0; nz.inputs["Detail"].default_value = 4.0; nz.inputs["Roughness"].default_value = 0.6
        L.new(ar.outputs["Vector"], nz.inputs["Vector"])
        bm = N.new("ShaderNodeBump"); bm.inputs["Strength"].default_value = 0.35; bm.inputs["Distance"].default_value = 0.004
        L.new(nz.outputs["Fac"], bm.inputs["Height"])
        L.new(bm.outputs["Normal"], pb.inputs["Normal"])
        self.m_piel = m
        # pelo: Principled Hair, color de la hebra, punta más oscura
        m, N, L = mat("pelo")
        for q in list(N):
            if q.type != "OUTPUT_MATERIAL":
                N.remove(q)
        out = [q for q in N if q.type == "OUTPUT_MATERIAL"][0]
        hb = N.new("ShaderNodeBsdfHairPrincipled")
        hb.parametrization = "COLOR"
        hb.inputs["Roughness"].default_value = 0.42
        hb.inputs["Radial Roughness"].default_value = 0.35
        hb.inputs["Coat"].default_value = 0.06
        hb.inputs["IOR"].default_value = 1.45
        at = N.new("ShaderNodeAttribute"); at.attribute_name = "col"; at.attribute_type = "GEOMETRY"
        hi = N.new("ShaderNodeHairInfo")
        mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"
        mx.inputs[0].default_value = 1.0
        ramp = N.new("ShaderNodeMath"); ramp.operation = "MULTIPLY_ADD"
        ramp.inputs[1].default_value = -0.20; ramp.inputs[2].default_value = 1.0     # 1 en la raíz → 0,80 en la punta
        L.new(hi.outputs["Intercept"], ramp.inputs[0])
        cmb = N.new("ShaderNodeCombineColor")
        for k in ("Red", "Green", "Blue"):
            L.new(ramp.outputs["Value"], cmb.inputs[k])
        L.new(at.outputs["Color"], mx.inputs[6]); L.new(cmb.outputs["Color"], mx.inputs[7])
        L.new(mx.outputs[2], hb.inputs["Color"])
        L.new(hb.outputs["BSDF"], out.inputs["Surface"])
        self.m_pelo = m
        # ojo (negro, brillante), diente, boca, nariz, garra
        def simple(nombre, color, rug, spec=0.5, coat=0.0, metal=0.0):
            m, N, L = mat(nombre)
            pb = N["Principled BSDF"]
            pb.inputs["Base Color"].default_value = (*color, 1.0)
            pb.inputs["Roughness"].default_value = rug
            pb.inputs["Specular IOR Level"].default_value = spec
            pb.inputs["Coat Weight"].default_value = coat
            pb.inputs["Metallic"].default_value = metal
            return m
        self.m_ojo = simple("ojo", (0.006, 0.005, 0.007), 0.04, 1.0, 1.0)
        self.m_diente = simple("diente", (0.62, 0.55, 0.40), 0.35, 0.4)
        self.m_boca = simple("boca", (0.30, 0.09, 0.10), 0.55, 0.4)
        self.m_nariz = simple("nariz", (0.03, 0.022, 0.03), 0.25, 0.6, 0.4)
        self.m_garra = simple("garra", (0.06, 0.05, 0.045), 0.45, 0.5)
        self.mats_extra = {C.TOOTH: 0, C.MOUTH: 1, C.CLAW: 2}

    # -------------------------------------------------------------- objetos
    def _malla(self, nombre, V, F, mats, color=None, suave=True):
        bpy = self.bpy
        me = bpy.data.meshes.new(nombre)
        me.vertices.add(len(V)); me.loops.add(len(F) * 3); me.polygons.add(len(F))
        me.vertices.foreach_set("co", V.astype(np.float32).ravel())
        me.polygons.foreach_set("loop_start", np.arange(0, len(F) * 3, 3, dtype=np.int32))
        me.polygons.foreach_set("loop_total", np.full(len(F), 3, np.int32))
        me.loops.foreach_set("vertex_index", F.astype(np.int32).ravel())
        me.polygons.foreach_set("use_smooth", np.full(len(F), suave))
        me.update(); me.validate()
        for m in mats:
            me.materials.append(m)
        if color is not None:
            a = me.color_attributes.new("alb", "FLOAT_COLOR", "POINT")
            a.data.foreach_set("color", np.concatenate([color, np.ones((len(color), 1), np.float32)], 1).ravel())
        ob = bpy.data.objects.new(nombre, me)
        self.sc.collection.objects.link(ob)
        return ob

    def _asegurar_piel(self):
        if self.piel is None:
            D = self.D
            # en el motor: x der, y arriba, z fondo.  En Blender: X=x, Y=z, Z=y (permutación impar → se invierte el orden de los vértices de cada cara)
            F = D["f"][:, ::-1]
            V0 = np.zeros((len(D["v"]), 3), np.float32)
            self.piel = self._malla("piel", V0, F, [self.m_piel], color=D["alb"])
            a = self.piel.data.attributes.new("rest", "FLOAT_VECTOR", "POINT")
            a.data.foreach_set("vector", D["v"][:, [0, 2, 1]].astype(np.float32).ravel())

    def _poner_piel(self, V):
        self._asegurar_piel()
        P = V[:, [0, 2, 1]]
        self.piel.data.vertices.foreach_set("co", P.astype(np.float32).ravel())
        self.piel.data.update()

    def _poner_pelo(self, P, n):
        bpy = self.bpy
        if self.pelo is not None:
            bpy.data.objects.remove(self.pelo, do_unlink=True)
            bpy.data.hair_curves.remove(self.pelo_data)
        cv = bpy.data.hair_curves.new("pelo")
        cv.add_curves([P_HEBRA] * n)
        pos = P[:, :, [0, 2, 1]].reshape(-1, 3).astype(np.float32)
        cv.attributes["position"].data.foreach_set("vector", pos.ravel())
        rad = (self.D["h_grosor"][:n, None] * np.linspace(1.0, 0.25, P_HEBRA)[None, :] * self.radio_hebra).astype(np.float32)
        try:
            cv.attributes["radius"].data.foreach_set("value", rad.ravel())
        except Exception:                                                  # noqa: BLE001
            a = cv.attributes.new("radius", "FLOAT", "POINT"); a.data.foreach_set("value", rad.ravel())
        c = cv.attributes.new("col", "FLOAT_COLOR", "CURVE")
        col = self.D["h_col"][:n]
        c.data.foreach_set("color", np.concatenate([col, np.ones((n, 1), np.float32)], 1).ravel())
        cv.materials.append(self.m_pelo)
        cv.update_tag()
        ob = bpy.data.objects.new("pelo", cv)
        self.sc.collection.objects.link(ob)
        self.pelo, self.pelo_data = ob, cv

    def _poner_extras(self, req, V_mundo_fun):
        """Ojos, nariz, dientes, garras, interior de la boca: esferas (las del esqueleto que no son piel)."""
        bpy = self.bpy
        c, r, cid = req["c"], req["r"], req["cid"]
        ch, sh = math.cos(req["heading"]), math.sin(req["heading"])
        pos = np.asarray(req["pos"], np.float64)
        W = np.column_stack([c[:, 0] * ch - c[:, 2] * sh, c[:, 1], c[:, 0] * sh + c[:, 2] * ch]) + pos
        W = W[:, [0, 2, 1]]
        # esfera unitaria de baja resolución (diente, garra, boca)
        if not hasattr(self, "_ico"):
            import trimesh
            ico = trimesh.creation.icosphere(subdivisions=1, radius=1.0)
            self._ico = (np.asarray(ico.vertices, np.float32), np.asarray(ico.faces, np.int32)[:, ::-1])
            uv = trimesh.creation.uv_sphere(radius=1.0, count=[28, 18])
            self._uv = (np.asarray(uv.vertices, np.float32), np.asarray(uv.faces, np.int32)[:, ::-1])
        for ob in self.eyes:
            bpy.data.objects.remove(ob, do_unlink=True)
        self.eyes = []
        for i in np.nonzero((cid == C.EYE) | (cid == C.DARK))[0]:
            m = self.m_ojo if cid[i] == C.EYE else self.m_nariz
            sc_ = (1.0, 1.0, 1.0) if cid[i] == C.EYE else (1.25, 1.0, 0.9)
            k_ojo = self.spec.get("eye_boost", 1.5) if cid[i] == C.EYE else 1.0                 # el ojo del 2.5D es diminuto: aquí debe leerse
            ob = self._malla("ojo", self._uv[0] * r[i] * k_ojo * np.array(sc_, np.float32) + W[i].astype(np.float32), self._uv[1], [m])
            self.eyes.append(ob)
        sel = np.nonzero((cid == C.TOOTH) | (cid == C.MOUTH) | (cid == C.CLAW))[0]
        if self.extras is not None:
            bpy.data.objects.remove(self.extras, do_unlink=True)
            self.extras = None
        if len(sel):
            Vi, Fi = self._ico
            nv = len(Vi)
            Vs = (Vi[None] * r[sel][:, None, None].astype(np.float32) + W[sel][:, None, :].astype(np.float32)).reshape(-1, 3)
            Fs = (Fi[None] + (np.arange(len(sel)) * nv)[:, None, None]).reshape(-1, 3)
            self.extras = self._malla("extras", Vs, Fs, [self.m_diente, self.m_boca, self.m_garra], suave=False)
            mi = np.array([self.mats_extra[int(q)] for q in cid[sel]], np.int32)
            self.extras.data.polygons.foreach_set("material_index", np.repeat(mi, len(Fi)))
            self.extras.data.update()

    # -------------------------------------------------------------- cámara, luz
    def _camara(self, cam, W, H):
        mu = self.mu
        yaw = cam["yaw"]
        c_, s_ = math.cos(yaw), math.sin(yaw)
        right = mu.Vector((c_, -s_, 0.0)); fwd = mu.Vector((s_, c_, 0.0)); up = mu.Vector((0, 0, 1.0))
        R = mu.Matrix(((right.x, up.x, -fwd.x), (right.y, up.y, -fwd.y), (right.z, up.z, -fwd.z)))
        p = cam["pos"]
        self.cam.matrix_world = mu.Matrix.Translation((p[0], p[2], p[1])) @ R.to_4x4()
        cd = self.cam.data
        cd.sensor_fit = "HORIZONTAL"; cd.sensor_width = 36.0
        cd.lens = cam["f"] * 36.0 / W
        cd.shift_x = 0.0
        cd.shift_y = (cam["vh"] - H / 2.0) / W
        cd.clip_start = 0.05; cd.clip_end = 400.0
        r = self.sc.render
        r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, 100

    def _luz(self, sol_dir, sol_col, cielo, suelo_col, fuerza_sol=3.3, fuerza_cielo=0.60):
        mu = self.mu
        d = mu.Vector((sol_dir[0], sol_dir[2], sol_dir[1]))               # hacia el sol (Blender)
        self.sol.rotation_euler = d.to_track_quat("Z", "Y").to_euler()    # la luz solar apunta con su −Z hacia la escena: Z hacia el sol
        self.sol.data.color = tuple(float(x) for x in sol_col); self.sol.data.energy = fuerza_sol
        bg = self.mundo.node_tree.nodes["Background"]
        bg.inputs[0].default_value = (*[float(x) for x in cielo], 1.0); bg.inputs[1].default_value = fuerza_cielo
        if not self.suelo.data.materials:
            m = self.bpy.data.materials.new("suelo"); m.use_nodes = True; self.suelo.data.materials.append(m)
        m = self.suelo.data.materials[0]
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*[float(x) for x in suelo_col], 1.0)
        m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1.0

    # -------------------------------------------------------------- render de una petición
    def render(self, req, ruta, W=1280, H=720, lod="medio", t=0.0):
        """req: c, r, rest, cid, heading, pos, cam=dict(pos, yaw, vh, f), luz=dict(sun, sun_col, sky, ground).  Escribe EXR recortado; devuelve (x0, y0, w, h) o None."""
        n_pelos = LOD[lod]
        self.radio_hebra = {"cerca": 0.00042, "medio": 0.00062, "lejos": 0.00105}[lod]
        d = deformar(self.spec, self.D, req, lod_n=n_pelos, t=t)
        self._poner_piel(d["V"])
        if "P" in d:
            self._poner_pelo(d["P"], d["n"])
        self._poner_extras(req, None)
        cam = req["cam"]
        self._camara(cam, W, H)
        L = req["luz"]
        self._luz(L["sun"], L["sun_col"], L["sky"], L["ground"])
        self.suelo.location.z = float(req["pos"][1])
        # rectángulo del animal (margen para el pelo)
        P = np.concatenate([d["V"], d["P"].reshape(-1, 3) if "P" in d else d["V"][:0]])
        rel = P - np.asarray(cam["pos"])
        yaw = cam["yaw"]
        xc = rel[:, 0] * math.cos(yaw) - rel[:, 2] * math.sin(yaw)
        zc = rel[:, 0] * math.sin(yaw) + rel[:, 2] * math.cos(yaw)
        ok = zc > 0.15
        if not ok.any():
            return None
        u = W / 2 + cam["f"] * xc[ok] / zc[ok]
        v = cam["vh"] - cam["f"] * rel[ok, 1] / zc[ok]
        mg = 6
        x0, x1 = int(max(0, math.floor(u.min()) - mg)), int(min(W, math.ceil(u.max()) + mg))
        y0, y1 = int(max(0, math.floor(v.min()) - mg)), int(min(H, math.ceil(v.max()) + mg))
        if x1 - x0 < 4 or y1 - y0 < 4:
            return None
        r_ = self.sc.render
        r_.use_border = True; r_.use_crop_to_border = True
        r_.border_min_x, r_.border_max_x = x0 / W, x1 / W
        r_.border_min_y, r_.border_max_y = 1 - y1 / H, 1 - y0 / H
        self.sc.cycles.samples = self.muestras
        r_.filepath = str(ruta)
        t0 = time.time()
        self.bpy.ops.render.render(write_still=True, scene=self.sc.name)
        self.t_render.append(time.time() - t0)
        return x0, y0, x1 - x0, y1 - y0


def leer_exr(ruta):
    """EXR → float32 (alto, ancho, 4) RGBA lineal, fila 0 arriba (cv2 de este entorno no trae OpenEXR)."""
    import bpy
    im = bpy.data.images.load(str(ruta))
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(h, w, 4)[::-1].copy()


# =============================================================================================== interfaz con el motor (sprite RGBA como `creature.render`)
_ESCENAS = {}
_BPY_INIT = False
GAIN_RGB = np.array([1.38, 1.28, 1.15], np.float32)
GAIN_LOD = {"cerca": 1.35, "medio": 1.0, "lejos": 1.0}
MUESTRAS = {"cerca": 8, "medio": 12, "lejos": 16}
SIZE_LOD = (900.0, 330.0)         # px de largo del animal en pantalla: > 900 «cerca», > 330 «medio», si no «lejos»
ANCHO_REF = 1.9                   # largo aproximado (m, a escala 1) para estimar el tamaño en pantalla


def nombre_de(spec):
    for k, v in vars(C).items():
        if v is spec and k.isupper():
            return k
    return "X%d" % int(spec.get("seed", 0))


def escena_de(spec, muestras=12):
    n = nombre_de(spec)
    if n not in _ESCENAS:
        _ESCENAS[n] = Escena(spec, n, muestras=muestras)
    return _ESCENAS[n]


def fijar_luz(shot):
    """Misma luz que `engine.frame` (sol, cielo, niebla del bioma/clima de ese plano)."""
    import biomes
    import engine
    import world
    B = biomes.BIOMES[shot["biome"]]
    wx = dict(B.get("wx", {}))
    wx.update(shot.get("wx", {}))
    L = dict(engine.DEF_LIGHT)
    L.update(wx.get("light", {}))
    world.SUN_COL = np.array(L["sun"], np.float32)
    world.SKY_AMB = np.array(L["amb"], np.float32)
    world.FOG_COL = np.array(L["fog"], np.float32)
    return wx


def luz_actual():
    import world
    amb = np.asarray(world.SKY_AMB, np.float64)
    return dict(sun=np.asarray(world.SUN, np.float64), sun_col=np.asarray(world.SUN_COL, np.float64), sky=amb, ground=np.array([0.42, 0.37, 0.31]) * (0.5 + 0.5 * amb.mean()))


def mundo_esferas(c, heading, pos):
    ch, sh = math.cos(heading), math.sin(heading)
    return np.column_stack([c[:, 0] * ch - c[:, 2] * sh, c[:, 1], c[:, 0] * sh + c[:, 2] * ch]) + np.asarray(pos)


def ancla(spec, cam, pos, heading, pose):
    """Píxel (u, v) del centro del cuerpo: sirve para desplazar el sprite de un cuadro «en doses» al cuadro impar."""
    c, r, rest, cid = spec.get("builder", C.build)(spec, **pose)
    Wd = mundo_esferas(c, heading, pos)[(cid == C.SKIN) | (cid == C.JAW)]
    u, v, _ = cam.project(Wd.mean(0))
    return float(u), float(v)


def sprite(spec, cam, pos, heading, pose, lod=None, muestras=None, t=0.0, ruta_tmp="/tmp/sprite3d.exr"):
    """Sprite del animal con la misma interfaz que `creature.render`: dict(rgb premult, a, kind, x0, y0, zc, shadow, base_y, anc)."""
    c, r, rest, cid = spec.get("builder", C.build)(spec, **pose)
    Wd = mundo_esferas(c, heading, pos)
    rel = Wd - cam.pos
    zc = rel[:, 0] * cam.s + rel[:, 2] * cam.c
    z0 = float(np.median(zc))
    if z0 < 0.45:
        return None
    esc = escena_de(spec)
    if lod is None:
        px = cam.f * ANCHO_REF * spec["scale"] / z0
        lod = "cerca" if px > SIZE_LOD[0] else ("medio" if px > SIZE_LOD[1] else "lejos")
    esc.muestras = muestras or MUESTRAS[lod]
    req = dict(c=c, r=r, rest=rest, cid=cid, heading=heading, pos=pos, cam=dict(pos=cam.pos, yaw=cam.yaw, vh=cam.vh, f=cam.f), luz=luz_actual())
    box = esc.render(req, ruta_tmp, int(cam.W), int(cam.H), lod=lod, t=t)
    if box is None:
        return None
    im = leer_exr(ruta_tmp)
    rgb, a = im[..., :3] * (GAIN_RGB * GAIN_LOD[lod]), im[..., 3]        # calibración de exposición/calidez frente al 2.5D (ver cr3d_cal en el cuaderno de trabajo)
    sel = r > 0.012 * spec["scale"]
    h, w = a.shape
    return dict(rgb=rgb.astype(np.float32), a=a.astype(np.float32), kind=np.full((h, w), 255, np.uint8), x0=float(box[0]), y0=float(box[1]), zc=z0,
                shadow=(Wd[sel][::2], r[sel][::2]), base_y=cam.vh + cam.f * cam.pos[1] / z0, anc=ancla(spec, cam, pos, heading, pose), lod=lod)


# =============================================================================================== prueba de forma
def _req_prueba(spec, pose, heading, pos, cam_pos, yaw, f=2600.0, W=1280, H=720, pitch=0.02):
    c, r, rest, cid = C.build(spec, **pose)
    vh = H / 2 - f * math.tan(pitch)
    return dict(c=c, r=r, rest=rest, cid=cid, heading=heading, pos=pos, cam=dict(pos=cam_pos, yaw=yaw, vh=vh, f=f),
                luz=dict(sun=(-0.50, 0.62, -0.42) / np.linalg.norm((-0.50, 0.62, -0.42)), sun_col=(1.0, 0.95, 0.86), sky=(0.62, 0.72, 0.86), ground=(0.42, 0.37, 0.31)))


def prueba(salida, px=1280, muestras=10, lod="medio"):
    os.environ["OPENCV_IO_ENABLE_OPENEXR"] = "1"
    import cv2
    spec = C.VETUSODON
    esc = Escena(spec, "VET", muestras=muestras)
    W, H = px, int(px * 9 / 16)
    vistas = [("perfil", dict(), 0.0, 3.2, 0.55 * 0 + 0.0), ("3/4", dict(), 0.0, 3.0, 0.55), ("olfateando", dict(phase=0.3, walk=0.0, head_pitch=0.5, head_dy=-0.12, drop=0.04), 0.4, 3.0, 0.2)]
    tiles = []
    for nombre, pose, hd, dist, yawoff in vistas:
        pos = np.array([0.0, 0.0, 0.0])
        yaw = -hd * 0 + yawoff
        cam_pos = np.array([-math.sin(yaw) * 0 + 0.0, 0.55, -dist])
        req = _req_prueba(spec, pose, hd, pos, cam_pos, yaw=0.0, f=2200.0 * W / 1280, W=W, H=H)
        out = Path("/tmp") / ("cr3d_%s.exr" % nombre.replace("/", ""))
        t0 = time.time()
        box = esc.render(req, out, W, H, lod=lod, t=0.3)
        dt = time.time() - t0
        im = leer_exr(out)
        rgb = np.clip(im[..., :3], 0, 1) ** (1 / 2.2)
        a = im[..., 3:4]
        fondo = np.array([0.55, 0.62, 0.50], np.float32)
        comp = rgb * 1.0 + fondo * (1 - a) ** 1.0
        tile = np.zeros((H, W, 3), np.float32) + fondo
        tile[box[1]:box[1] + box[3], box[0]:box[0] + box[2]] = np.clip(comp, 0, 1)
        tile = (tile[..., ::-1] * 255).astype(np.uint8).copy()
        cv2.putText(tile, "%s  %.1fs  box %s" % (nombre, dt, box), (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (20, 20, 20), 2, cv2.LINE_AA)
        tiles.append(tile)
    cv2.imwrite(str(salida), np.vstack(tiles))
    print("hoja:", salida)


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "prueba":
        prueba(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 960)
