"""Exact V7 source reflectance and per-pixel provenance archive.
All bands are stored on the supplier's 10 m grid; 20/60 m native bands were resampled upstream.
No change to downloaded TIFF bytes. Audit every raster block and retain source scene metadata."""
import argparse, concurrent.futures as cf, hashlib, json, os, re, shutil, time
from pathlib import Path
from urllib.parse import urlparse
import numpy as np
import rasterio
import requests
from national_10m import BASE, COL, PERIOD, CREDIT, SOURCE
NATIVE={"B01":60,"B02":10,"B03":10,"B04":10,"B05":20,"B06":20,"B07":20,"B08":10,"B8A":20,"B09":60,"B11":20,"B12":20}
KEYS=list(NATIVE)+["PIXEL_MAP"]
INV="https://github.com/bumerdene072-cyber/mongolia3d/releases/download/mongolia-native-10m-46752847294/inventory.json"
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def get(method,url,**kwargs):
    for n in range(4):
        try:
            r=requests.request(method,url,timeout=(20,120),**kwargs);r.raise_for_status();return r
        except requests.RequestException:
            if n==3:raise
            time.sleep(2**n)
def write(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding="utf-8")
def load_inventory():
    i=get("GET",INV).json()
    if i["dataset"]!=COL or i["period"]!=PERIOD or len(i["tiles"])!=222:raise ValueError("Unexpected national source inventory")
    return i
def audit_head(args):
    tile,key=args;url=BASE+tile["id"]+"/"+key+".tif"
    with get("HEAD",url) as r:
        size=int(r.headers["Content-Length"])
        if size<=0 or "html" in r.headers.get("Content-Type","").lower():raise ValueError("Not a source TIFF")
        return {"tile":tile["id"],"key":key,"url":url,"bytes":size,"etag":r.headers.get("ETag"),"nativeSensorMetres":NATIVE.get(key),"sourceGridMetres":10}
def inventory(root):
    inv=load_inventory()
    with cf.ThreadPoolExecutor(max_workers=10) as pool:items=list(pool.map(audit_head,[(t,k) for t in inv["tiles"] for k in KEYS]))
    totals={k:sum(a["bytes"] for a in items if a["key"]==k) for k in KEYS}
    info={"dataset":COL,"period":PERIOD,"license":"CC BY 4.0","attribution":CREDIT,"source":SOURCE,"scope":"Source reflectance mosaics, not all original satellite acquisitions; no B10 in L2A","tileCount":len(inv["tiles"]),"fileCount":len(items),"totalBytes":sum(totals.values()),"byBandBytes":totals,"originalSensorResolutionMetres":NATIVE,"supplierGridMetres":10,"items":items,"tiles":inv["tiles"]}
    write(root/"spectral-inventory.json",info);print(json.dumps({k:v for k,v in info.items() if k not in ("items","tiles")},indent=2),flush=True)
    return info
def download(url,p,expected=None,etag=None):
    p.parent.mkdir(parents=True,exist_ok=True);part=p.with_suffix(p.suffix+".part")
    if p.exists() and expected==p.stat().st_size:return
    for attempt in range(4):
        try:
            n=part.stat().st_size if part.exists() else 0
            if expected and n>expected:part.unlink();n=0
            if expected and n==expected:part.replace(p);return
            headers={"Range":f"bytes={n}-"} if n else {}
            if etag:headers["If-Match"]=etag
            with get("GET",url,stream=True,headers=headers) as r:
                resume=n>0 and r.status_code==206
                if resume and not r.headers.get("Content-Range","").startswith(f"bytes {n}-"):raise ValueError("Range mismatch")
                with part.open("ab" if resume else "wb") as f:
                    for chunk in r.iter_content(1024*1024):
                        if chunk:f.write(chunk)
                        if expected and f.tell()>expected:raise ValueError("Source length changed")
            if expected and part.stat().st_size!=expected:raise IOError("Incomplete download")
            part.replace(p);return
        except (OSError,requests.RequestException):
            if attempt==3:raise
            time.sleep(2**attempt)
def audit_raster(p,asset,tile):
    with rasterio.open(p) as ds:
        if ds.count!=1 or ds.width!=10980 or ds.height!=10980 or any(abs(v-10)>.01 for v in ds.res) or ds.crs.to_string()!=tile["crs"]:raise ValueError("Source grid mismatch "+str(p))
        if asset["key"]!="PIXEL_MAP" and ds.dtypes[0]!="uint16":raise ValueError("Reflectance must be uint16")
        if asset["key"]=="PIXEL_MAP" and np.dtype(ds.dtypes[0]).kind not in "iu":raise ValueError("Invalid pixel map type")
        count=0;invalid=0;low=None;high=None;indices=set()
        for _,w in ds.block_windows(1):
            a=ds.read(1,window=w,masked=True);count+=a.size;invalid+=int(np.ma.getmaskarray(a).sum())
            v=a.compressed()
            if v.size:
                low=int(v.min()) if low is None else min(low,int(v.min()));high=int(v.max()) if high is None else max(high,int(v.max()))
                if asset["key"]=="PIXEL_MAP":indices.update(int(x) for x in np.unique(v))
        if count!=ds.width*ds.height:raise ValueError("Incomplete full raster read")
        return {"width":ds.width,"height":ds.height,"crs":ds.crs.to_string(),"transform":list(ds.transform)[:6],"dtype":ds.dtypes[0],"nodata":ds.nodata,"pixelsRead":count,"maskedPixels":invalid,"min":low,"max":high,"sceneIndices":sorted(indices) if asset["key"]=="PIXEL_MAP" else None}
def one(asset,root,tile):
    key=asset["key"];d=root/"native"/asset["tile"];p=d/(key+".tif");receipt=d/(key+".receipt.json")
    if receipt.exists() and p.exists():
        r=json.loads(receipt.read_text())
        if r["bytes"]==p.stat().st_size==asset["bytes"] and r["sha256"]==sha(p):return r
        p.unlink();receipt.unlink()
    download(asset["url"],p,asset["bytes"],asset.get("etag"))
    report={**asset,"sha256":sha(p),**audit_raster(p,asset,tile)}
    write(receipt,report);print("VERIFIED",asset["tile"],key,asset["bytes"],report["maskedPixels"],flush=True)
    return report
def run(root,mode,tile_filter,workers,keys):
    info=json.loads((root/"spectral-inventory.json").read_text())
    if info["dataset"]!=COL or info["fileCount"]!=222*13:raise ValueError("Incomplete spectral inventory")
    tiles={t["id"]:t for t in info["tiles"]};allowed=set(keys or KEYS)
    if not allowed<=set(KEYS):raise ValueError("Unknown band")
    if mode=="pilot":
        from shapely.geometry import Point,shape
        tile_filter=[next(t["id"] for t in info["tiles"] if shape(t["geometry"]).covers(Point(102.844,47.202)))]
    selected=set(tile_filter or tiles)
    if not selected<=set(tiles):raise ValueError("Unknown tile")
    items=[a for a in info["items"] if a["tile"] in selected and a["key"] in allowed]
    required=sum(a["bytes"] for a in items if not (root/"native"/a["tile"]/(a["key"]+".tif")).exists())
    if shutil.disk_usage(root).free<required*1.1+200_000_000:raise ValueError("Not enough free disk; use --tile or --band to partition.")
    with cf.ThreadPoolExecutor(max_workers=max(1,min(workers,5))) as pool:
        receipts=list(pool.map(lambda a:one(a,root,tiles[a["tile"]]),items))
    for t in sorted(selected):
        p=root/"native"/t/"scene_metadata.json"
        if not p.exists():download(BASE+t+"/scene_metadata.json",p)
        json.loads(p.read_text(encoding="utf-8"))
    # Verify all selected bands are co-registered within each source tile.
    for t in selected:
        group=[r for r in receipts if r["tile"]==t]
        if len({tuple(r["transform"]) for r in group})!=1:raise ValueError("Band alignment mismatch "+t)
    result={"selectedFiles":len(items),"verifiedFiles":len(receipts),"nationalComplete":len(receipts)==info["fileCount"],"bytes":sum(r["bytes"] for r in receipts),"pixelReads":sum(r["pixelsRead"] for r in receipts),"maskedPixels":sum(r["maskedPixels"] for r in receipts),"receipts":receipts,"note":"Masked counts include source tile margins outside national boundary; not national cloud percentage. Pixel-map scene indices recorded, not interpreted as cloud mask."}
    write(root/"spectral-download-report.json",result);print(json.dumps({k:v for k,v in result.items() if k!="receipts"},indent=2),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",default="artifacts/mongolia-spectral");p.add_argument("--mode",choices=["inventory","pilot","download"],default="inventory");p.add_argument("--tile",action="append");p.add_argument("--band",action="append",choices=KEYS);p.add_argument("--workers",type=int,default=3);a=p.parse_args();root=Path(a.output);root.mkdir(parents=True,exist_ok=True)
    if a.mode=="inventory":inventory(root)
    else:run(root,a.mode,a.tile,a.workers,a.band)
