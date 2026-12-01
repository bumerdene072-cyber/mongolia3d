"""Read exact V7 pixel values and provenance from original COGs (no interpolation).
The source scene table is preserved verbatim. Scene IDs are never guessed."""
import argparse,json
from pathlib import Path
import rasterio
from rasterio.warp import transform
from rasterio.windows import Window
from shapely.geometry import shape,Point
from spectral_archive import KEYS,BASE,COL,PERIOD,get
def main(inv,lon,lat,out):
    d=json.loads(inv.read_text(encoding="utf-8"))
    if d["dataset"]!=COL or d["period"]!=PERIOD:raise ValueError("Wrong source dataset")
    tiles=[t for t in d["tiles"] if shape(t["geometry"]).covers(Point(lon,lat))]
    if not tiles:raise ValueError("Outside inventory")
    results=[]
    for t in tiles:
        tid=t["id"];values={};grid=None
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",GDAL_HTTP_TIMEOUT="60"):
            for k in KEYS:
                u=BASE+tid+"/"+k+".tif"
                with rasterio.open(u) as ds:
                    x,y=transform("EPSG:4326",ds.crs,[lon],[lat]);row,col=ds.index(x[0],y[0])
                    if not 0<=row<ds.height or not 0<=col<ds.width:raise ValueError("Outside raster")
                    g=(row,col,ds.crs.to_string(),tuple(ds.transform))
                    if grid and grid!=g:raise ValueError("Band grid mismatch")
                    grid=g
                    a=ds.read(1,window=Window(col,row,1,1),masked=True)
                    values[k]={"value":None if bool(a.mask) else int(a[0,0]),"dtype":ds.dtypes[0],"nodata":ds.nodata,"source":u}
        meta=get("GET",BASE+tid+"/scene_metadata.json").json()
        results.append({"tile":tid,"row":grid[0],"column":grid[1],"crs":grid[2],"values":values,"sceneMetadata":meta,"sceneMetadataUrl":BASE+tid+"/scene_metadata.json"})
    result={"longitude":lon,"latitude":lat,"source":d["source"],"license":d["license"],"attribution":d["attribution"],"note":"Direct integer sample; no interpolation. Each overlapping tile retained separately. PIXEL_MAP indexes the original provider scene table; no assumptions about indexing are made.","samples":results}
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({"tileCount":len(results),"samples":[{"tile":r["tile"],"row":r["row"],"column":r["column"],"values":{k:v["value"] for k,v in r["values"].items()}} for r in results]},indent=2),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("inventory",type=Path);p.add_argument("--lon",type=float,required=True);p.add_argument("--lat",type=float,required=True);p.add_argument("--output",type=Path,default=Path("pixel-sample.json"));a=p.parse_args();main(a.inventory,a.lon,a.lat,a.output)
