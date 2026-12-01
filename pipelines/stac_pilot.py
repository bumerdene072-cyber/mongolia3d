"""Create a bounded real satellite + DEM pilot from public Earth Search assets.
No API keys, no Google imagery, no synthetic filling. Output is a regional artifact."""
import argparse, json, math, contextlib
from pathlib import Path
from urllib.parse import urlparse
import requests, numpy as np, rasterio
from rasterio.vrt import WarpedVRT
from rasterio.warp import Resampling
from rasterio.transform import from_bounds
from shapely.geometry import shape, box
from PIL import Image
from build_raster_tiles import xy,R
API="https://earth-search.aws.element84.com/v1/search"
DEM_CREDIT="Produced using the Copernicus WorldDEM™-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved."
SAT_CREDIT="Contains modified Copernicus Sentinel data 2026; processed with Earth Search / Element 84."
def search(collection,bbox,dates=None):
    q={"collections":[collection],"bbox":bbox,"limit":100}
    if dates:q["datetime"]=dates;q["query"]={"eo:cloud_cover":{"lt":20}}
    r=requests.post(API,json=q,timeout=45);r.raise_for_status();return r.json()["features"]
def href(item,key):
    h=item["assets"][key]["href"]
    if h.startswith("s3://"):
        u=urlparse(h);h="https://"+u.netloc+".s3.amazonaws.com"+u.path
    if not h.startswith("https://"):raise ValueError("Unsupported asset URL")
    return h
def bounds(z,x,y):
    s=2*R/2**z;l=-R+x*s;t=R-y*s
    return (l,t-s,l+s,t)
def geographic(b):
    def lon(x):return x/R*180
    def lat(y):return math.degrees(math.atan(math.sinh(y/R*math.pi)))
    return (lon(b[0]),lat(b[1]),lon(b[2]),lat(b[3]))
def main():
    p=argparse.ArgumentParser();p.add_argument("--output",default="artifacts/kharkhorin");p.add_argument("--bbox",nargs=4,type=float,default=[102.825,47.185,102.865,47.225]);p.add_argument("--minzoom",type=int,default=12);p.add_argument("--maxzoom",type=int,default=14);p.add_argument("--dates",default="2026-06-01T00:00:00Z/2026-09-30T23:59:59Z");a=p.parse_args()
    if not 12<=a.minzoom<=a.maxzoom<=15:raise ValueError("Pilot zoom range 12–15 only")
    w,s,e,n=a.bbox
    if not 87<=w<e<=120 or not 41.5<=s<n<=52.3:raise ValueError("Mongolia bounds required")
    tasks=[]
    for z in range(a.minzoom,a.maxzoom+1):
        x0,y0=xy(w,n,z);x1,y1=xy(e,s,z)
        if len(tasks)+(x1-x0+1)*(y1-y0+1)>100:raise ValueError("Pilot limited to 100 tile positions")
        tasks.extend((z,x,y) for x in range(x0,x1+1) for y in range(y0,y1+1))
    gb=[geographic(bounds(*t)) for t in tasks];bbox=[min(b[0] for b in gb),min(b[1] for b in gb),max(b[2] for b in gb),max(b[3] for b in gb)]
    region=box(*bbox)
    dem=search("cop-dem-glo-30",bbox)
    candidates=search("sentinel-2-l2a",bbox,a.dates)
    candidates=[i for i in candidates if "visual" in i["assets"] and shape(i["geometry"]).intersects(region)]
    candidates.sort(key=lambda i:(not shape(i["geometry"]).buffer(.000001).covers(region),i["properties"].get("eo:cloud_cover",100)))
    candidates=candidates[:16]
    if not dem:raise RuntimeError("No DEM source returned")
    if not candidates:raise RuntimeError("No intersecting low-cloud Sentinel scenes; change AOI/date range")
    sat=candidates[0]
    used={}
    root=Path(a.output);root.mkdir(parents=True,exist_ok=True)
    info={"bbox":bbox,"sourceBbox":a.bbox,"terrain":{"source":"https://registry.opendata.aws/copernicus-dem/","resolutionMetres":30,"credit":DEM_CREDIT,"ids":[i["id"] for i in dem]},"imagery":{"source":"https://registry.opendata.aws/sentinel-2-l2a-cogs/","resolutionMetres":10,"credit":SAT_CREDIT,"id":sat["id"],"date":sat["properties"]["datetime"],"sceneCloudPercent":sat["properties"].get("eo:cloud_cover")},"files":[]}
    with rasterio.Env(AWS_NO_SIGN_REQUEST="YES",GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif,.TIF",GDAL_HTTP_TIMEOUT="45",GDAL_HTTP_MAX_RETRY="2"),contextlib.ExitStack() as stack:
        dem_src=[stack.enter_context(rasterio.open(href(i,"data"))) for i in dem]
        rgb_sources={}
        geometries={i["id"]:shape(i["geometry"]) for i in candidates}
        for z,x,y in tasks:
            transform=from_bounds(*bounds(z,x,y),256,256)
            dst=np.full((256,256),np.nan,dtype="float32")
            for src in dem_src:
                with WarpedVRT(src,crs="EPSG:3857",transform=transform,width=256,height=256,dtype="float32",nodata=float("nan"),resampling=Resampling.bilinear) as vrt:
                    band=vrt.read(1,masked=True).filled(np.nan);valid=np.isfinite(band);dst[valid]=band[valid]
            if not np.isfinite(dst).all():raise RuntimeError("DEM has gaps; refusing synthetic elevation")
            enc=np.floor(np.clip(dst+32768,0,65535.996)*256).astype(np.uint32)
            terrain=np.stack((enc>>16,(enc>>8)&255,enc&255),axis=-1).astype(np.uint8)
            rgb=np.zeros((3,256,256),dtype="uint8");covered=np.zeros((256,256),dtype=bool)
            footprint=box(*geographic(bounds(z,x,y)))
            for item in candidates:
                if covered.all():break
                key=item["id"]
                if not geometries[key].intersects(footprint):continue
                if key not in rgb_sources:
                    src=stack.enter_context(rasterio.open(href(item,"visual")))
                    if src.count<3 or any(t!="uint8" for t in src.dtypes[:3]):continue
                    rgb_sources[key]=src
                with WarpedVRT(rgb_sources[key],crs="EPSG:3857",transform=transform,width=256,height=256,dtype="float32",nodata=float("nan"),resampling=Resampling.bilinear) as vrt:
                    values=vrt.read([1,2,3],masked=True).filled(np.nan)
                    valid=np.all(np.isfinite(values),axis=0)&~covered
                    if valid.any():
                        rgb[:,valid]=np.clip(values[:,valid],0,255).astype("uint8");covered|=valid
                        used[key]={"id":key,"date":item["properties"]["datetime"],"sceneCloudPercent":item["properties"].get("eo:cloud_cover")}
            if not covered.all():raise RuntimeError(f"Imagery still has {int((~covered).sum())} gaps after real-scene mosaic at {z}/{x}/{y}")
            rgb=np.moveaxis(rgb,0,-1)
            for kind,arr in (("terrain",terrain),("imagery",rgb)):
                rel=f"{kind}/{z}/{x}/{y}.png";path=root/rel;path.parent.mkdir(parents=True,exist_ok=True);Image.fromarray(arr,"RGB").save(path)
                info["files"].append({"path":"/tiles/"+rel,"bytes":path.stat().st_size})
    info["imagery"]["scenesUsed"]=list(used.values());info["imagery"]["method"]="real scene mosaic; nodata filled from other observed scenes, not synthetic; cloud/shadow pixel masking not applied"
    info["tileCount"]=len(info["files"]);info["bytes"]=sum(f["bytes"] for f in info["files"])
    (root/"report.json").write_text(json.dumps(info,ensure_ascii=False,indent=2))
    (root/"offline-manifest.json").write_text(json.dumps({"license":"Copernicus DEM GLO-30 and Sentinel-2 product terms; see report.json","attribution":DEM_CREDIT+" "+SAT_CREDIT,"tiles":info["files"]},ensure_ascii=False))
    print(json.dumps({k:v for k,v in info.items() if k!="files"},ensure_ascii=False,indent=2))
if __name__=="__main__":main()
