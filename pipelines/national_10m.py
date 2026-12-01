"""Inventory, audit and download the real 2025–2026 Earth Index V7 10 m TCI mosaic.
No cloud credentials. No resampling of native source downloads.
Country outline from existing OSM admin-level-4 polygons (not an official boundary).
"""
import argparse, concurrent.futures as futures, hashlib, json, re, shutil, time
from pathlib import Path
from urllib.parse import urljoin
import requests
import numpy as np
import rasterio
from rasterio.vrt import WarpedVRT
from rasterio.transform import from_bounds
from rasterio.warp import Resampling
from rasterio.features import geometry_mask
from shapely.geometry import shape, mapping
from shapely.ops import unary_union
from PIL import Image
API="https://stac.earthgenome.org"
COL="sentinel2-yearly-mosaics-v7"
BASE="https://data.source.coop/earthgenome/earthindeximagery-v7/"
PERIOD="2025-08-16_2026-08-16"
CREDIT="Earth Genome, Earth Index Imagery V7 (2025-08-16 to 2026-08-16), derived from Copernicus Sentinel-2 L2A; CC BY 4.0."
SOURCE="https://source.coop/earthgenome/earthindeximagery-v7"
def retry(method,url,**kw):
    for i in range(4):
        try:
            r=requests.request(method,url,timeout=(20,120),**kw);r.raise_for_status();return r
        except requests.RequestException:
            if i==3:raise
            time.sleep(2**i)
def country():
    d=json.loads(Path("public/data/boundaries.geojson").read_text(encoding="utf-8"))
    g=unary_union([shape(f["geometry"]).buffer(0) for f in d["features"] if str(f["properties"]["adminLevel"])=="4"])
    if g.is_empty or g.area<100:raise ValueError("Missing national boundary")
    return g
def discover(g):
    url=API+"/search";method="POST";params={"collections":[COL],"bbox":list(g.bounds),"limit":100};items={};visited=set()
    for page in range(30):
        marker=json.dumps([url,method,params],sort_keys=True)
        if marker in visited:raise ValueError("STAC pagination loop")
        visited.add(marker)
        r=retry(method,url,**({"json":params} if method=="POST" else {})).json()
        for i in r["features"]:
            k=i["id"]
            if not re.fullmatch(r"[0-9]{2}[A-Z]{3}_"+PERIOD,k):continue
            geom=shape(i["geometry"]).buffer(0)
            if not geom.intersects(g):continue
            items[k]={"id":k,"geometry":mapping(geom),"bbox":list(geom.bounds),"tci":BASE+k+"/TCI.tif","pixelMap":BASE+k+"/PIXEL_MAP.tif","sceneMetadata":BASE+k+"/scene_metadata.json"}
        nextlink=next((l for l in r.get("links",[]) if l.get("rel")=="next"),None)
        if not nextlink:break
        url=urljoin(url,nextlink["href"])
        if not url.startswith(API+"/"):raise ValueError("Unexpected STAC next link")
        method=nextlink.get("method","GET").upper()
        params={**params,**nextlink.get("body",{})} if nextlink.get("merge") else nextlink.get("body",{})
    else:raise ValueError("Pagination limit")
    if len(items)<100:raise ValueError("Unexpectedly incomplete source catalog")
    return sorted(items.values(),key=lambda i:i["id"])
def env():
    return rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",GDAL_HTTP_TIMEOUT="90",GDAL_HTTP_MAX_RETRY="2",GDAL_HTTP_MULTIRANGE="YES")
def inspect(i):
    with env(),rasterio.open(i["tci"]) as s:
        if s.count!=3 or s.width!=10980 or s.height!=10980 or any(d!="uint8" for d in s.dtypes) or not s.crs or not s.crs.is_projected or any(abs(v-10)>0.01 for v in s.res):raise ValueError("Not a native 10 m TCI "+i["id"])
        size=retry("HEAD",i["tci"]).headers.get("Content-Length")
        i.update({"width":s.width,"height":s.height,"crs":s.crs.to_string(),"resolutionMetres":list(s.res),"bytes":int(size) if size else None,"overviews":s.overviews(1)})
    return i
def inventory(root):
    g=country();items=discover(g)
    with futures.ThreadPoolExecutor(max_workers=6) as pool:items=list(pool.map(inspect,items))
    footprint=unary_union([shape(i["geometry"]) for i in items])
    gap=g.difference(footprint);fraction=gap.area/g.area
    report={"dataset":COL,"period":PERIOD,"nativeResolutionMetres":10,"license":"CC BY 4.0","attribution":CREDIT,"source":SOURCE,"countryBoundary":"OSM admin level 4 union","sourceTileCount":len(items),"sourceBytesKnown":sum(i["bytes"] or 0 for i in items),"unknownSizeCount":sum(i["bytes"] is None for i in items),"uncoveredFootprintFractionDegrees":fraction,"note":"Footprint check in angular coordinates; not a pixel-level coverage or cloud-free guarantee. Source URLs verified for native raster metadata; full files not downloaded by inventory.","tiles":items}
    root.mkdir(parents=True,exist_ok=True);(root/"inventory.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    (root/"coverage.geojson").write_text(json.dumps({"type":"FeatureCollection","features":[{"type":"Feature","geometry":i["geometry"],"properties":{"id":i["id"],"tci":i["tci"]}} for i in items]}))
    print(json.dumps({k:v for k,v in report.items() if k!="tiles"},indent=2),flush=True)
    if fraction>0.005:raise ValueError("Source footprints leave significant national gaps")
    return report,g
def preview(root,report,g):
    # This is an overview only; the original 10 m COGs remain the source archive.
    bounds=g.bounds;w=1400;h=850;tr=from_bounds(*bounds,w,h)
    rgb=np.zeros((3,h,w),dtype=np.uint8);valid=np.zeros((h,w),dtype=bool)
    inside=~geometry_mask([mapping(g)],out_shape=(h,w),transform=tr)
    for i in report["tiles"]:
        with env(),rasterio.open(i["tci"]) as s,WarpedVRT(s,crs="EPSG:4326",transform=tr,width=w,height=h,add_alpha=True,resampling=Resampling.bilinear) as v:
            a=v.read([1,2,3]);m=(v.read(4)>0)&inside&~valid
            rgb[:,m]=a[:,m];valid|=m
    missing=int((inside&~valid).sum());count=int(inside.sum())
    rgba=np.dstack((np.moveaxis(rgb,0,-1),valid.astype("uint8")*255));Image.fromarray(rgba).save(root/"modern-national-preview.png")
    out={"previewPixels":[w,h],"countrySamplePixels":count,"missingSamplePixels":missing,"sampleCoverage":1-missing/max(count,1),"nativeSourceResolutionMetres":10,"previewIsDownsampled":True,"note":"Overview sampling only; native-resolution nodata may remain."}
    (root/"preview-report.json").write_text(json.dumps(out,indent=2));print(json.dumps(out),flush=True)
    if missing/max(count,1)>.01:raise ValueError("Overview sample coverage below 99%")
def load(root):
    r=json.loads((root/"inventory.json").read_text())
    if r["dataset"]!=COL or r["period"]!=PERIOD or not r["tiles"]:raise ValueError("Invalid manifest")
    return r
def download_one(i,root):
    k=i["id"]
    if not re.fullmatch(r"[0-9]{2}[A-Z]{3}_"+PERIOD,k):raise ValueError("Invalid tile ID")
    d=root/"native"/k;d.mkdir(parents=True,exist_ok=True);file=d/"TCI.tif";receipt=d/"receipt.json"
    if receipt.exists() and file.exists():
        rec=json.loads(receipt.read_text())
        with file.open("rb") as f: digest=hashlib.file_digest(f,"sha256").hexdigest()
        if rec["bytes"]==file.stat().st_size and rec["sha256"]==digest:return rec
    part=d/"TCI.tif.part";expected=i.get("bytes")
    n=part.stat().st_size if part.exists() else 0
    headers={"Range":f"bytes={n}-"} if n and (expected is None or n<expected) else {}
    if expected is not None and n==expected:pass
    else:
        with retry("GET",BASE+k+"/TCI.tif",headers=headers,stream=True) as response:
            resume=n and response.status_code==206
            if resume and not response.headers.get("Content-Range","").startswith(f"bytes {n}-"):raise ValueError("Incorrect resume range")
            with part.open("ab" if resume else "wb") as f:
                for chunk in response.iter_content(1024*1024):
                    if chunk:f.write(chunk)
                    if expected and f.tell()>expected:raise ValueError("File too large")
    if expected and part.stat().st_size!=expected:raise ValueError("Incomplete "+k)
    with rasterio.open(part) as s:
        if s.count!=3 or s.width!=10980 or s.height!=10980 or any(abs(v-10)>.01 for v in s.res):raise ValueError("Bad native raster")
        for _,window in s.block_windows(1):s.read([1,2,3],window=window)
    with part.open("rb") as f:digest=hashlib.file_digest(f,"sha256").hexdigest()
    # Source scene metadata preserved separately; pixel-map COG remains linked in inventory.
    scenes=retry("GET",BASE+k+"/scene_metadata.json").json()
    (d/"scene_metadata.json").write_text(json.dumps(scenes,ensure_ascii=False),encoding="utf-8")
    part.replace(file);rec={"id":k,"bytes":file.stat().st_size,"sha256":digest,"source":BASE+k+"/TCI.tif","license":"CC BY 4.0","attribution":CREDIT}
    receipt.write_text(json.dumps(rec,indent=2));print("NATIVE",k,rec["bytes"],flush=True);return rec
def main():
    p=argparse.ArgumentParser();p.add_argument("--output",default="artifacts/mongolia-10m");p.add_argument("--mode",choices=["inventory","preview","pilot","download"],default="inventory");p.add_argument("--tile",action="append",default=[]);p.add_argument("--workers",type=int,default=2);a=p.parse_args();root=Path(a.output)
    if a.mode=="inventory":inventory(root);return
    r=load(root)
    if a.mode=="preview":preview(root,r,country());return
    items=r["tiles"]
    if a.mode=="pilot":
        from shapely.geometry import Point
        pt=Point(102.844,47.202);items=[next(i for i in items if shape(i["geometry"]).covers(pt))]
    elif a.tile:
        items=[i for i in items if i["id"] in a.tile]
        if len(items)!=len(set(a.tile)):raise ValueError("Unknown tile")
    required=sum(i["bytes"] or 400_000_000 for i in items)
    if shutil.disk_usage(root).free<required*1.15:raise ValueError("Insufficient free disk; use larger disk or --tile for partitioned download")
    with futures.ThreadPoolExecutor(max_workers=max(1,min(a.workers,4))) as pool:receipts=list(pool.map(lambda i:download_one(i,root),items))
    result={"selectedTiles":len(items),"downloadedTiles":len(receipts),"nationalComplete":len(receipts)==len(r["tiles"]),"bytes":sum(x["bytes"] for x in receipts),"receipts":receipts}
    (root/"download-report.json").write_text(json.dumps(result,indent=2));print(json.dumps({k:v for k,v in result.items() if k!="receipts"}))
if __name__=="__main__":main()
