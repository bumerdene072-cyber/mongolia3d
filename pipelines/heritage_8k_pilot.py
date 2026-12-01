"""Memory-bounded COLMAP -> OpenMVS -> Blender on real licensed photographs.
Partial surfaces are explicitly labelled; never manufacture an unseen surface or upscale textures."""
import argparse,json,os,subprocess,shutil,sqlite3,hashlib
from pathlib import Path
from photogrammetry import verify_photos
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding="utf-8")
def sparse(root):
    import pycolmap
    src=verify_photos(root);work=root/"work";work.mkdir();db=work/"database.db";models_dir=work/"sparse";models_dir.mkdir()
    extraction=pycolmap.FeatureExtractionOptions()
    extraction.use_gpu=False;extraction.num_threads=2;extraction.max_image_size=3200
    extraction.sift.max_num_features=8192;extraction.sift.first_octave=0;extraction.sift.max_num_orientations=1
    matching=pycolmap.FeatureMatchingOptions();matching.use_gpu=False;matching.num_threads=1;matching.guided_matching=False;matching.max_num_matches=8192
    pycolmap.extract_features(db,root/"images",extraction_options=extraction,device=pycolmap.Device.cpu)
    with sqlite3.connect(db) as conn:
        counts=conn.execute("SELECT image_id,rows FROM descriptors").fetchall()
    print("ACTUAL SIFT counts",counts,flush=True)
    pycolmap.match_exhaustive(db,matching_options=matching,device=pycolmap.Device.cpu)
    models=pycolmap.incremental_mapping(db,root/"images",models_dir)
    best=max(models.values(),key=lambda m:(m.num_reg_images(),m.num_points3D())) if models else None
    n=best.num_reg_images() if best else 0;pts=best.num_points3D() if best else 0;err=best.compute_mean_reprojection_error() if best else None
    gate=bool(n>=5 and n/len(src["photos"])>=.6 and pts>=500 and err is not None and err<=2.5)
    partial=bool(n>=4 and pts>=500 and err is not None and err<=2.5)
    result={"inputImages":len(src["photos"]),"registeredImages":n,"sparsePoints":pts,"meanPointReprojectionErrorPx":err,"passesSparseGate":gate,"passesPartialSurfaceGate":partial,"fullExteriorVerified":False,"engine":"COLMAP "+pycolmap.__version__,"featureMaxImageSize":3200,"featureThreads":2,"matchingThreads":1,"maxNumMatches":8192,"classification":"experimental photo-derived exterior surfaces; no complete coverage claim"}
    write(root/"sparse-report.json",result);print(json.dumps(result),flush=True)
    if not partial:raise ValueError("Insufficient actual overlap for even an experimental dense surface")
    selected=work/"selected";selected.mkdir();best.write(selected);best.write_text(selected)
    dense=work/"dense";dense.mkdir()
    # Use original image sizes for undistortion and texturing, independently of sparse feature size.
    pycolmap.undistort_images(dense,selected,root/"images")
    # OpenMVS 2.4 accepts the standard COLMAP undistorted folder, including sparse/*.bin.
    if not (dense/"sparse"/"images.bin").exists():
        raise ValueError("Unexpected COLMAP undistortion layout")
def run(args,cwd):
    print("RUN",[str(a) for a in args],flush=True)
    subprocess.run([str(a) for a in args],cwd=cwd,check=True,env={**os.environ,"OMP_NUM_THREADS":"2","OPENBLAS_NUM_THREADS":"1","QT_QPA_PLATFORM":"offscreen"})
def dense(root):
    report=json.loads((root/"sparse-report.json").read_text())
    if not report["passesPartialSurfaceGate"]:raise ValueError("Sparse overlap gate failed")
    work=root/"work";d=work/"dense";mvs=work/"mvs";mvs.mkdir()
    run(["InterfaceCOLMAP","-i",d,"-o",mvs/"scene.mvs","--image-folder",d/"images","--max-threads","2"],mvs)
    run(["DensifyPointCloud",mvs/"scene.mvs","-o",mvs/"scene_dense.mvs","--max-threads","2","--resolution-level","0","--max-resolution","3200","--number-views","4","--number-views-fuse","2"],mvs)
    run(["ReconstructMesh",mvs/"scene_dense.mvs","-o",mvs/"scene_mesh.mvs","--max-threads","2","--close-holes","0","--decimate","1"],mvs)
    mesh=mvs/"scene_mesh.ply"
    if not mesh.exists():raise ValueError("Mesh reconstruction did not produce PLY")
    # Refinement is optional here: if it fails, preserve the observed reconstructed mesh, not a fabricated substitute.
    refined=False
    try:
        run(["RefineMesh",mvs/"scene_dense.mvs","-m",mesh,"-o",mvs/"scene_refined.mvs","--max-threads","2","--resolution-level","1","--decimate","1","--close-holes","0"],mvs)
        if (mvs/"scene_refined.ply").exists():mesh=mvs/"scene_refined.ply";refined=True
    except subprocess.CalledProcessError as e:print("Optional refinement failed",e.returncode,flush=True)
    run(["TextureMesh",mvs/"scene_dense.mvs","-m",mesh,"-o",mvs/"scene_textured.mvs","--max-threads","2","--export-type","obj","--max-texture-size","8192","--resolution-level","0","--close-holes","0","--decimate","1"],mvs)
    obj=mvs/"scene_textured.obj"
    if not obj.exists():raise ValueError("No textured OBJ")
    run(["blender","-b","--factory-startup","--python-exit-code","1","--python",Path(__file__).with_name("blender_export_photo_glb.py").resolve(),"--",obj,root/"eastern-zuu-observed-surfaces.glb","8192"],mvs)
    out=root/"eastern-zuu-observed-surfaces.json";r=json.loads(out.read_text())
    r.update({"sourcePhotos":json.loads((root/"photos.json").read_text())["photos"],"sparseReport":report,"refinementSucceeded":refined,"classification":"experimental photogrammetry of observed surfaces only","fullExteriorVerified":False,"actual8KAtlas":any(max(s)==8192 for s in r["actualTextureDimensions"]),"notForPublicReleaseUntilLicenseAndVisualReview":True})
    write(out,r);print("GLB RESULT",json.dumps({k:v for k,v in r.items() if k!="sourcePhotos"}),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("--stage",choices=["sparse","dense"],required=True);a=p.parse_args()
    (sparse if a.stage=="sparse" else dense)(a.root.resolve())
