"""Smoke test de bpy: Cycles CPU + OIDN + pasadas + Freestyle + armature. Mide s/frame."""
import bpy, time, sys, os
res=(int(sys.argv[1]),int(sys.argv[2])) if len(sys.argv)>2 else (1280,720)
spp=int(sys.argv[3]) if len(sys.argv)>3 else 48
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.render.engine='CYCLES'; sc.cycles.device='CPU'; sc.cycles.samples=spp
sc.cycles.use_denoising=True
try: sc.cycles.denoiser='OPENIMAGEDENOISE'
except Exception as e: print('denoiser',e)
sc.render.resolution_x,sc.render.resolution_y=res; sc.render.resolution_percentage=100
bpy.ops.mesh.primitive_plane_add(size=40); 
bpy.ops.mesh.primitive_uv_sphere_add(radius=1,location=(0,0,1)); bpy.ops.object.shade_smooth()
bpy.ops.mesh.primitive_cube_add(size=2,location=(3,1,1))
bpy.ops.object.light_add(type='SUN',location=(5,-5,8)); bpy.context.object.data.energy=4
bpy.ops.object.camera_add(location=(8,-9,4),rotation=(1.2,0,0.8)); sc.camera=bpy.context.object
vl=sc.view_layers[0]
vl.use_pass_z=True; vl.use_pass_normal=True; vl.use_pass_ambient_occlusion=True; vl.use_pass_shadow=True if hasattr(vl,'use_pass_shadow') else None
vl.use_pass_diffuse_color=True; vl.use_pass_object_index=True; vl.use_pass_emit=True
sc.render.use_freestyle=True; vl.use_freestyle=True
sc.render.image_settings.file_format='OPEN_EXR'; print([a for a in dir(sc.render.image_settings) if 'layer' in a.lower() or 'exr' in a.lower()])
sc.render.filepath='/tmp/claude-0/b/smoke.exr'
t=time.time(); bpy.ops.render.render(write_still=True); dt=time.time()-t
print('RENDER_OK',res,spp,'spp',round(dt,1),'s', os.path.getsize(sc.render.filepath)//1024,'KB')
print('threads',sc.render.threads, 'version',bpy.app.version_string)
# armature test
bpy.ops.object.armature_add(location=(0,0,0)); print('ARMATURE_OK')
