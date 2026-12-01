"""Blender 4.x CLI: export original textured mesh, no decimation or upscaling."""
import bpy,sys,json,hashlib,struct
from pathlib import Path
obj,out,atlas=sys.argv[sys.argv.index("--")+1:];obj=Path(obj);out=Path(out);atlas=int(atlas)
bpy.ops.object.select_all(action="SELECT");bpy.ops.object.delete(use_global=False)
bpy.ops.wm.obj_import(filepath=str(obj))
meshes=[o for o in bpy.context.scene.objects if o.type=="MESH"]
if not meshes or any(not o.data.uv_layers for o in meshes):raise ValueError("No UV mesh")
textures=[i for i in bpy.data.images if i.source=="FILE" and i.size[0]>0 and i.size[1]>0]
if not textures:raise ValueError("Missing actual source texture atlas")
if any(max(i.size)>atlas for i in textures):raise ValueError("Atlas exceeds target")
triangles=0
for o in meshes:
    o.data.calc_loop_triangles();triangles+=len(o.data.loop_triangles)
if triangles<1000:raise ValueError("Insufficient dense geometry")
sizes=[list(i.size) for i in textures]
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out.with_suffix(".blend")))
bpy.ops.export_scene.gltf(filepath=str(out),export_format="GLB",export_texcoords=True,export_normals=True,export_materials="EXPORT")
b=out.read_bytes()
if struct.unpack_from("<4sII",b)!=(b"glTF",2,len(b)):raise ValueError("Invalid GLB")
n,t=struct.unpack_from("<I4s",b,12);g=json.loads(b[20:20+n])
if not g.get("images") or any("uri" in x and not x["uri"].startswith("data:") for x in g.get("images",[])+g.get("buffers",[])):raise ValueError("Missing embedded textures")
r={"classification":"image-based photogrammetry; unscaled unless independently calibrated","triangles":triangles,"atlasCap":atlas,"actualTextureDimensions":sizes,"sha256":hashlib.sha256(b).hexdigest(),"bytes":len(b),"visualReviewRequired":True,"note":"Atlas dimensions are not proof of spatial resolution, metric accuracy or complete surface coverage."}
out.with_suffix(".json").write_text(json.dumps(r,indent=2));print(json.dumps(r))
