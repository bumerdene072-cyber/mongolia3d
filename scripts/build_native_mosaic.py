"""Build a native archive index and a single virtual 10 m mosaic from fully downloaded COGs.
Requires GDAL command-line programs (e.g. QGIS OSGeo4W shell).
The virtual raster references local source data and is not self-contained."""
import argparse, json, subprocess, shutil
from collections import defaultdict
from pathlib import Path
CRS="+proj=lcc +lat_1=42 +lat_2=52 +lat_0=47 +lon_0=103.5 +datum=WGS84 +units=m +no_defs"
def run(args):subprocess.run(args,check=True)
def main():
    p=argparse.ArgumentParser();p.add_argument("root");a=p.parse_args();root=Path(a.root).resolve()
    inv=json.loads((root/"inventory.json").read_text())
    for tool in ("gdalbuildvrt","gdalwarp"):
        if not shutil.which(tool):raise SystemExit("Run in a GDAL/QGIS shell: "+tool+" unavailable")
    groups=defaultdict(list);missing=[]
    for item in inv["tiles"]:
        d=root/"native"/item["id"];t=d/"TCI.tif"
        if not t.is_file() or not (d/"receipt.json").is_file():missing.append(item["id"]);continue
        groups[item["crs"]].append(t)
    if missing:raise SystemExit("Native mosaic incomplete; missing "+str(len(missing))+" source tiles.")
    dest=root/"mosaic";dest.mkdir(exist_ok=True);warped=[]
    for crs,files in sorted(groups.items()):
        key=crs.replace(":","-");lst=dest/(key+".txt");lst.write_text("\n".join(str(f) for f in files)+"\n",encoding="utf-8")
        native=dest/(key+"-native.vrt");run(["gdalbuildvrt","-overwrite","-resolution","user","-tr","10","10","-input_file_list",str(lst),str(native)])
        target=dest/(key+"-lcc.vrt");run(["gdalwarp","-overwrite","-of","VRT","-t_srs",CRS,"-tr","10","10","-tap","-r","bilinear","-dstalpha",str(native),str(target)]);warped.append(target)
    final=dest/"mongolia-10m.vrt"
    run(["gdalbuildvrt","-overwrite","-resolution","user","-tr","10","10","-tap",str(final),*[str(x) for x in warped]])
    (dest/"README.json").write_text(json.dumps({"source":inv["source"],"license":inv["license"],"attribution":inv["attribution"],"period":inv["period"],"sourceTiles":sum(map(len,groups.values())),"projectedGridMetres":10,"note":"Reprojected virtual mosaic; original COGs retained; depends on all source files. Overlap selection uses GDAL input order. No new cloud masking or independent native pixel coverage verification."},indent=2))
    print(final)
if __name__=="__main__":main()
