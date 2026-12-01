"""COLMAP's official Python binding, avoiding broken distro CLI shared libraries."""
import argparse,json,os
from pathlib import Path
from photogrammetry import verify_photos
import pycolmap
def main(root):
    src=verify_photos(root);work=root/"work";work.mkdir(exist_ok=True)
    db=work/"database.db";sparse=work/"sparse";sparse.mkdir()
    if db.exists():raise ValueError("Fresh working directory required")
    extraction=pycolmap.FeatureExtractionOptions();extraction.use_gpu=False;extraction.num_threads=4;extraction.max_image_size=6000;extraction.sift.max_num_features=32000
    matching=pycolmap.FeatureMatchingOptions();matching.use_gpu=False;matching.num_threads=4;matching.guided_matching=True
    pycolmap.extract_features(db,root/"images",extraction_options=extraction,device=pycolmap.Device.cpu)
    pycolmap.match_exhaustive(db,matching_options=matching,device=pycolmap.Device.cpu)
    models=pycolmap.incremental_mapping(db,root/"images",sparse)
    best=max(models.values(),key=lambda m:(m.num_reg_images(),m.num_points3D())) if models else None
    registered=best.num_reg_images() if best else 0;points=best.num_points3D() if best else 0;err=best.compute_mean_reprojection_error() if best else None
    gate=bool(best and registered>=5 and registered/len(src["photos"])>=.6 and points>=500 and err is not None and err<=2.5)
    r={"engine":"COLMAP via pycolmap "+pycolmap.__version__,"inputImages":len(src["photos"]),"registeredImages":registered,"sparsePoints":points,"meanPointReprojectionErrorPx":err,"passesSparseGate":gate,"note":"Sparse points only; not a textured model or complete measured scan."}
    (root/"sparse-report.json").write_text(json.dumps(r,indent=2));print(json.dumps(r),flush=True)
    if not gate:raise ValueError("Not enough overlapping observations for high quality dense reconstruction")
    selected=work/"selected";selected.mkdir();best.write(selected)
    dense=work/"dense";dense.mkdir();pycolmap.undistort_images(dense,selected,root/"images")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);a=p.parse_args();main(a.root.resolve())
