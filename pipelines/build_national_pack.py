"""Real, reproducible national preview data, no credentials or deployment.
NASA Blue Marble original 500 m imagery (2004) + AWS public elevation dataset.
Do not represent the overview as modern 10 m imagery or a building scan."""
import argparse, concurrent.futures as cf, hashlib, io, json, math, time, tempfile
from pathlib import Path
import requests, numpy as np, rasterio
from rasterio.transform import from_bounds
from rasterio.warp import reproject, Resampling
from PIL import Image
from build_raster_tiles import xy,R
BBOX=[87.0,41.0,120.5,52.5]
NASA="https://assets.science.nasa.gov/content/dam/science/esd/eo/images/bmng/bmng-base/august/world.200408.3x21600x21600."
NASA_SOURCE="https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/base-map/"
DEM="https://s3.amazonaws.com/elevation-tiles-prod/terrarium/"
DEM_SOURCE="https://registry.opendata.aws/terrain-tiles/"
def get(url,limit=2*1024*1024):
    for i in range(4):
        try:
            with requests.get(url,stream=True,timeout=(15,90),headers={"User-Agent":"Mongolia3D/0.3 open-data regional pack"}) as r:
                r.raise_for_status(); b=bytearray()
                for block in r.iter_content(65536):
                    b.extend(block)
                    if len(b)>limit: raise ValueError("Source exceeds size bound")
                return bytes(b)
        except (requests.RequestException,ValueError):
            if i==3:raise
            time.sleep(2**i)
def tasks(zmin,zmax):
    w,s,e,n=BBOX
    for z in range(zmin,zmax+1):
        x0,y0=xy(w,n,z);x1,y1=xy(e,s,z)
        for x in range(x0,x1+1):
            for y in range(y0,y1+1):yield (z,x,y)
def bounds(z,x,y):
    s=2*R/2**z;l=-R+x*s;t=R-y*s
    return (l,t-s,l+s,t)
def geo(b):
    lon=lambda x:x/R*180
    lat=lambda y:math.degrees(math.atan(math.sinh(y/R*math.pi)))
    return lon(b[0]),lat(b[1]),lon(b[2]),lat(b[3])
def write(root,kind,z,x,y,buf,ext):
    rel=f"{kind}/{z}/{x}/{y}.{ext}";p=root/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(buf)
    return {"path":"/tiles/"+rel,"bytes":len(buf),"sha256":hashlib.sha256(buf).hexdigest()}
def imagery(root):
    coords=list(tasks(4,8));gs=[geo(bounds(*t)) for t in coords]
    needed=(min(b[0] for b in gs),min(b[1] for b in gs),max(b[2] for b in gs),max(b[3] for b in gs))
    mosaics=[];sources=[]
    # NASA's original source images are 90° x 90° geographic tiles; crop before warping.
    Image.MAX_IMAGE_PIXELS=None
    for name,left in (("C1",0),("D1",90)):
        url=NASA+name+".jpg";raw=get(url,120*1024*1024)
        sources.append({"url":url,"sha256":hashlib.sha256(raw).hexdigest()})
        with Image.open(io.BytesIO(raw)) as im:
            if im.size!=(21600,21600):raise ValueError(f"Unexpected NASA source dimensions {im.size}")
            west=max(left,needed[0]-.1);east=min(left+90,needed[2]+.1)
            if east<=west:continue
            x0=max(0,math.floor((west-left)*240));x1=min(21600,math.ceil((east-left)*240))
            y0=max(0,math.floor((90-needed[3]-.1)*240));y1=min(21600,math.ceil((90-needed[1]+.1)*240))
            arr=np.array(im.crop((x0,y0,x1,y1)).convert("RGB"))
            transform=from_bounds(left+x0/240,90-y1/240,left+x1/240,90-y0/240,x1-x0,y1-y0)
            mosaics.append((arr,transform))
        del raw
    result=[]
    for z,x,y in coords:
        transform=from_bounds(*bounds(z,x,y),256,256)
        target=np.zeros((3,256,256),dtype="float32");valid=np.zeros((256,256),dtype=bool)
        for arr,tr in mosaics:
            tmp=np.full((3,256,256),np.nan,dtype="float32")
            for i in range(3):reproject(arr[:,:,i],tmp[i],src_transform=tr,src_crs="EPSG:4326",dst_transform=transform,dst_crs="EPSG:3857",dst_nodata=np.nan,resampling=Resampling.bilinear)
            mask=np.all(np.isfinite(tmp),axis=0);target[:,mask]=tmp[:,mask];valid|=mask
        if not valid.all():raise RuntimeError(f"NASA coverage gap {z}/{x}/{y}")
        buf=io.BytesIO();Image.fromarray(np.moveaxis(target.clip(0,255).astype("uint8"),0,-1),"RGB").save(buf,format="JPEG",quality=90,subsampling=0)
        result.append(write(root,"imagery",z,x,y,buf.getvalue(),"jpg"))
    return result,sources
def terrain(root,maxzoom):
    coords=list(tasks(4,maxzoom))
    def fetch(t):
        z,x,y=t;url=DEM+f"{z}/{x}/{y}.png";raw=get(url)
        with Image.open(io.BytesIO(raw)) as im:
            if im.size!=(256,256) or im.mode not in ("RGB","RGBA"):raise ValueError(f"Bad DEM tile {t}")
            arr=np.asarray(im.convert("RGB"),dtype="float32");h=arr[:,:,0]*256+arr[:,:,1]+arr[:,:,2]/256-32768
            if np.min(h)<-12000 or np.max(h)>10000:raise ValueError(f"DEM values invalid {t}")
        return write(root,"terrain",z,x,y,raw,"png")
    with cf.ThreadPoolExecutor(max_workers=8) as pool:
        result=list(pool.map(fetch,coords))
    return result
def main():
    p=argparse.ArgumentParser();p.add_argument("--output",default="artifacts/mongolia-national");p.add_argument("--terrain-maxzoom",type=int,choices=[8,9],default=9);p.add_argument("--mode",choices=["all","imagery","terrain"],default="all");a=p.parse_args()
    root=Path(a.output);root.mkdir(parents=True,exist_ok=True)
    if a.mode!="terrain":sat,sources=imagery(root)
    else:sat,sources=[],[]
    dem=terrain(root,a.terrain_maxzoom) if a.mode!="imagery" else []
    files=sat+dem
    report={"bbox":BBOX,"coverage":"complete rectangular coverage at each included layer's zoom; includes border margin","imagery":{"source":NASA_SOURCE,"date":"2004-08","nativeResolutionMetres":500,"maxZoom":8,"credit":"NASA Earth Observatory / Blue Marble Next Generation","sourceFiles":sources,"count":len(sat)},"terrain":{"source":DEM_SOURCE,"encoding":"terrarium","maxZoom":a.terrain_maxzoom,"credit":"Mapzen / AWS Terrain Tiles; source-specific credits at https://github.com/tilezen/joerd/blob/master/docs/attribution.md","count":len(dem)},"tileCount":len(files),"bytes":sum(f["bytes"] for f in files),"files":files}
    (root/"report.json").write_text(json.dumps(report,indent=2))
    manifest={"license":"NASA Blue Marble; AWS Terrain Tiles per-source terms (see report and attribution links)","attribution":"NASA Earth Observatory / Mapzen / AWS Terrain Tiles","tiles":files}
    (root/"offline-manifest.json").write_text(json.dumps(manifest))
    print(json.dumps({k:v for k,v in report.items() if k!="files"},indent=2))
if __name__=="__main__":main()
