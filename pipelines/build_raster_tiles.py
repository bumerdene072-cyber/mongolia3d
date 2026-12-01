"""Generate XYZ terrain (Terrarium PNG) or imagery (RGB PNG) from licensed GeoTIFF.
Use a local prepared RGB mosaic for imagery, and elevation metres for terrain."""
import argparse, math, json
from pathlib import Path
import numpy as np
import rasterio
from rasterio.warp import reproject, Resampling
from rasterio.transform import from_bounds
from PIL import Image
R=20037508.342789244
def xy(lon,lat,z):
 n=2**z
 return max(0,min(n-1,int((lon+180)/360*n))),max(0,min(n-1,int((1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*n)))
def main():
 p=argparse.ArgumentParser();p.add_argument("input");p.add_argument("output");p.add_argument("--kind",choices=["terrain","imagery"],required=True);p.add_argument("--minzoom",type=int,default=4);p.add_argument("--maxzoom",type=int,default=9);p.add_argument("--bbox",nargs=4,type=float,default=[87,41.5,120,52.3]);p.add_argument("--license",required=True);p.add_argument("--attribution",required=True);p.add_argument("--source",required=True);p.add_argument("--max-tiles",type=int,default=20000);a=p.parse_args()
 if not 0<=a.minzoom<=a.maxzoom<=16:raise ValueError("invalid zoom")
 west,south,east,north=a.bbox
 if not -180<=west<east<=180 or not -85<=south<north<=85:raise ValueError("invalid bbox")
 tasks=[]
 for z in range(a.minzoom,a.maxzoom+1):
  x0,y0=xy(west,north,z);x1,y1=xy(east,south,z)
  if len(tasks)+(x1-x0+1)*(y1-y0+1)>a.max_tiles:raise ValueError("tile limit exceeded")
  tasks.extend((z,x,y) for x in range(x0,x1+1) for y in range(y0,y1+1))
 root=Path(a.output);root.mkdir(parents=True,exist_ok=True);done=[]
 with rasterio.open(a.input) as src:
  if not src.crs:raise ValueError("GeoTIFF must have CRS")
  if a.kind=="imagery" and (src.count<3 or any(t!="uint8" for t in src.dtypes[:3])):raise ValueError("imagery must be 3-band uint8 RGB")
  for z,x,y in tasks:
   s=2*R/2**z;l=-R+x*s;t=R-y*s;transform=from_bounds(l,t-s,l+s,t,256,256)
   n=1 if a.kind=="terrain" else 3;dst=np.full((n,256,256),np.nan,dtype="float32")
   for i in range(n):reproject(rasterio.band(src,i+1),dst[i],src_transform=src.transform,src_crs=src.crs,src_nodata=src.nodata,dst_transform=transform,dst_crs="EPSG:3857",dst_nodata=np.nan,resampling=Resampling.bilinear)
   valid=np.all(np.isfinite(dst),axis=0)
   if not valid.any():continue
   if a.kind=="terrain":
    # Skip partly missing DEM tiles rather than invent elevations. Mosaic/fill DEM beforehand.
    if not valid.all():continue
    value=np.floor(np.clip(dst[0]+32768,0,65535.996)*256).astype(np.uint32)
    rgb=np.stack((value>>16,(value>>8)&255,value&255),axis=-1).astype(np.uint8);im=Image.fromarray(rgb,"RGB")
   else:
    rgb=np.moveaxis(np.nan_to_num(dst).clip(0,255).astype(np.uint8),0,-1);im=Image.fromarray(np.dstack((rgb,valid.astype(np.uint8)*255)),"RGBA")
   rel=f"{z}/{x}/{y}.png";file=root/rel;file.parent.mkdir(parents=True,exist_ok=True);im.save(file);done.append({"path":rel,"bytes":file.stat().st_size})
 (root/"manifest.json").write_text(json.dumps({"kind":a.kind,"license":a.license,"attribution":a.attribution,"source":a.source,"bbox":a.bbox,"tiles":done,"bytes":sum(d["bytes"] for d in done)},ensure_ascii=False))
 print("Generated",len(done),"tiles")
if __name__=="__main__":main()
