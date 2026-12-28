p='kernel_ai/pro3d/escena_blender.py'; s=open(p).read()
def ed(a,b):
    global s
    assert s.count(a)==1,a; s=s.replace(a,b)
ed('torso[~(~brazo)]','torso[brazo]')
ed('tronco = vestir("tronco", torso[~brazo], 0.11)\n','''tronco = vestir("tronco", torso[~brazo], 0.11)
bm = bmesh.new()                                       # al sacar los brazos quedan agujeros: se tapan (la fusión por vóxeles necesita un volumen cerrado)
bm.from_mesh(tronco.data)
bmesh.ops.holes_fill(bm, edges=bm.edges, sides=0)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(tronco.data)
bm.free()
''')
open(p,'w').write(s)
