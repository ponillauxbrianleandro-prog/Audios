"""Code-built low-poly meshes drawn by our own numba rasteriser (no GL, no Blender, no downloaded models).

raster.py  camera, triangle soup, near clipping, visibility buffer (perspective-correct), shadow map, SSAO
geom.py    faceted primitives (icosphere, lofted tube, box, shard blade...) returning triangle soups
paint.py   painterly deferred shading with the GTA VI poster palette, fog, DoF, bloom, grade
cat.py     the cat: skeleton from `forms.animal.cat_pose`, procedural lofted body, head, shard tufts, face
city.py    street canyon, buildings with real relief, palms, sky
"""
