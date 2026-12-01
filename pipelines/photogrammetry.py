"""COLMAP sparse SfM + OpenMVS dense reconstruction/refine/texture + Blender GLB.
Preserve originals; do not invent missing surfaces or label a partial model as complete."""
import argparse,hashlib,json,os,re,shutil,subprocess,sys
from pathlib import Path
def run(args,cwd):
    print("RUN",args,flush=True)
    subprocess.run([str(x) for x in args],cwd=cwd,check=True,env={**os.environ,"QT_QPA_PLATFORM":"offscreen","OMP_NUM_THREADS":"4"})
def helptext(tool,sub=None):
    r=subprocess.run([tool]+([sub] if sub else [])+["-h"],capture_output=True,text=True,env={**os.environ,"QT_QPA_PLATFORM":"offscreen"});return r.stdout+"\n"+r.stderr
def opt(text,*choices):
    for c in choices:
        if c in text:return c
    raise ValueError("Unsupported CLI version; expected "+str(choices))
def verify_photos(root):
    data=json.loads((root/"photos.json").read_text(encoding="utf-8"));allowed={"CC BY 4.0","CC BY-SA 4.0","CC BY 3.0","CC BY-SA 3.0","CC BY 2.5","CC BY-SA 2.5","CC BY 2.0","CC BY-SA 2.0","CC0","Public domain","owned-authorized"}
    if len(data["photos"])<5:raise ValueError("Too few source images")
    names=set()
    for p in data["photos"]:
        if p["license"] not in allowed or Path(p["file"]).name!=p["file"] or p["file"] in names:raise ValueError("Invalid source provenance")
        names.add(p["file"])
        if hashlib.sha256((root/"images"/p["file"]).read_bytes()).hexdigest()!=p["sha256"]:raise ValueError("Source photo changed")
    if set(x.name for x in (root/"images").iterdir() if x.is_file())!=names:raise ValueError("Unlisted input image")
    return data
def metrics(textdir):
    images=0;points=0;errors=[]
    lines=[l.strip() for l in (textdir/"images.txt").read_text().splitlines() if not l.startswith("#")]
    # COLMAP text is two lines per registered image (second may be empty).
    images=len(lines)//2
    for l in (textdir/"points3D.txt").read_text().splitlines():
        if not l or l.startswith("#"):continue
        a=l.split();points+=1;errors.append(float(a[7]))
    return {"registeredImages":images,"sparsePoints":points,"meanPointReprojectionErrorPx":sum(errors)/max(1,len(errors))}
def sparse(root,quality,gpu):
    source=verify_photos(root);work=root/"work";work.mkdir(exist_ok=True);db=work/"database.db"
    if db.exists():raise ValueError("Use a fresh work directory to avoid mixing photo sets")
    ext=helptext("colmap","feature_extractor");mat=helptext("colmap","exhaustive_matcher")
    eg=opt(ext,"--FeatureExtraction.use_gpu","--SiftExtraction.use_gpu");mg=opt(mat,"--FeatureMatching.use_gpu","--SiftMatching.use_gpu")
    es=opt(ext,"--FeatureExtraction.max_image_size","--SiftExtraction.max_image_size")
    run(["colmap","feature_extractor","--database_path",db,"--image_path",root/"images",eg,str(int(gpu)),es,str(quality),"--SiftExtraction.max_num_features","16000"],work)
    run(["colmap","exhaustive_matcher","--database_path",db,mg,str(int(gpu))],work)
    models=work/"sparse";models.mkdir()
    run(["colmap","mapper","--database_path",db,"--image_path",root/"images","--output_path",models],work)
    scored=[]
    for m in models.iterdir():
        if not m.is_dir() or not (m/"images.bin").exists():continue
        dest=work/("txt-"+m.name);dest.mkdir()
        run(["colmap","model_converter","--input_path",m,"--output_path",dest,"--output_type","TXT"],work)
        scored.append((metrics(dest),m))
    best,model=max(scored,key=lambda x:(x[0]["registeredImages"],x[0]["sparsePoints"])) if scored else ({"registeredImages":0,"sparsePoints":0},None)
    n=len(source["photos"]);best.update({"inputImages":n,"registeredFraction":best["registeredImages"]/n,"model":str(model) if model else None,"passesSparseGate":bool(model and best["registeredImages"]>=5 and best["registeredImages"]/n>=.6 and best["sparsePoints"]>=500 and best.get("meanPointReprojectionErrorPx",99)<=2.5),"note":"Sparse gate is not proof of surface completeness, scale or 4K detail."})
    (root/"sparse-report.json").write_text(json.dumps(best,indent=2));print(json.dumps(best),flush=True)
    if not best["passesSparseGate"]:raise ValueError("Insufficient image overlap / sparse quality. Capture new overlapping photos.")
    dense=work/"dense";dense.mkdir()
    run(["colmap","image_undistorter","--image_path",root/"images","--input_path",model,"--output_path",dense,"--output_type","COLMAP","--max_image_size",str(quality)],work)
def dense(root,atlas,refine):
    work=root/"work";d=work/"dense";report=json.loads((root/"sparse-report.json").read_text())
    if not report["passesSparseGate"]:raise ValueError("Sparse stage did not pass")
    for tool in ["InterfaceCOLMAP","DensifyPointCloud","ReconstructMesh","TextureMesh","blender"]+(["RefineMesh"] if refine else []):
        if not shutil.which(tool):raise ValueError("Missing executable "+tool)
    run(["InterfaceCOLMAP","-i",d,"-o","scene.mvs","--image-folder",d/"images"],work)
    run(["DensifyPointCloud","scene.mvs","-o","scene_dense.mvs","--resolution-level","0","--max-resolution","6000"],work)
    run(["ReconstructMesh","scene_dense.mvs","-o","scene_mesh.mvs"],work)
    mesh=work/"scene_mesh.ply"
    if not mesh.exists():raise ValueError("OpenMVS mesh output missing")
    if refine:
        run(["RefineMesh","scene_dense.mvs","-m",mesh,"-o","scene_refined.mvs"],work);mesh=work/"scene_refined.ply"
    run(["TextureMesh","scene_dense.mvs","-m",mesh,"-o","scene_textured.mvs","--export-type","obj","--max-texture-size",str(atlas),"--resolution-level","0"],work)
    obj=work/"scene_textured.obj"
    if not obj.exists():raise ValueError("Textured OBJ not produced")
    script=Path(__file__).with_name("blender_export_photo_glb.py").resolve()
    run(["blender","-b","--factory-startup","--python",script,"--",obj,root/"heritage-master.glb",str(atlas)],work)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("--stage",choices=["sparse","dense","all"],default="all");p.add_argument("--image-size",type=int,default=6000);p.add_argument("--texture",type=int,choices=[4096,8192],default=8192);p.add_argument("--gpu",action="store_true");p.add_argument("--refine",action="store_true");a=p.parse_args();root=a.root.resolve()
    if a.stage in ("sparse","all"):sparse(root,a.image_size,a.gpu)
    if a.stage in ("dense","all"):dense(root,a.texture,a.refine)
