"""Install the generated open geographic ZIP assets locally, without cloud credentials.
Usage: python scripts/install_atlas.py --tag data-v0.3-46746134703
Public GitHub release downloads only. Reports and attribution are preserved."""
import argparse, hashlib, io, json, math, re, tempfile, shutil, zipfile
from pathlib import Path
from urllib.request import Request,urlopen
ROOT=Path(__file__).resolve().parents[1]
REPO="bumerdene072-cyber/mongolia3d"
BASE="https://api.github.com/repos/"+REPO+"/releases/tags/"
PATTERN=re.compile(r"(terrain|imagery)/[0-9]+/[0-9]+/[0-9]+\.(png|jpg)")
REGION=re.compile(r"region-([a-z0-9-]+)-satellite-terrain-glb\.zip")
def request(url):
    return urlopen(Request(url,headers={"User-Agent":"Mongolia3D local atlas installer","Accept":"application/vnd.github+json"}),timeout=120)
def sha(b):return hashlib.sha256(b).hexdigest()
def xyz_bounds(paths,z):
    tiles=[p.split("/") for p in paths if int(p.split("/")[1])==z]
    if not tiles:raise ValueError("No tiles at level")
    x0=min(int(t[2]) for t in tiles);x1=max(int(t[2]) for t in tiles)+1
    y0=min(int(Path(t[3]).stem) for t in tiles);y1=max(int(Path(t[3]).stem) for t in tiles)+1
    n=2**z
    lon=lambda x:x/n*360-180
    lat=lambda y:math.degrees(math.atan(math.sinh(math.pi*(1-2*y/n))))
    return [lon(x0),lat(y1),lon(x1),lat(y0)]
def download(a,tmp):
    if a["size"]>250_000_000:raise ValueError("Asset exceeds limit")
    url=a["browser_download_url"]
    if not url.startswith("https://github.com/"+REPO+"/releases/download/"):raise ValueError("Unexpected download origin")
    path=tmp/a["name"];h=hashlib.sha256();n=0
    with request(url) as r,path.open("wb") as f:
        while chunk:=r.read(1024*1024):
            n+=len(chunk)
            if n>a["size"]:raise ValueError("Unexpected length")
            h.update(chunk);f.write(chunk)
    if n!=a["size"] or (a.get("digest","") or "").startswith("sha256:") and a["digest"]!="sha256:"+h.hexdigest():raise ValueError("Asset integrity check failed")
    return path
def install(tag):
    if not re.fullmatch(r"data-v0\.3-[0-9]+",tag):raise ValueError("Invalid release tag")
    with request(BASE+tag) as r:release=json.load(r)
    assets={a["name"]:a for a in release["assets"]}
    names=["mongolia-national-imagery.zip","mongolia-national-terrain.zip"]
    if any(n not in assets for n in names):raise ValueError("Both national packages required")
    names.extend(sorted(n for n in assets if REGION.fullmatch(n)))
    config={"version":1,"release":tag,"national":{},"regions":[]}
    offline=[]
    with tempfile.TemporaryDirectory() as d:
        tmp=Path(d);stage=tmp/"public";stage.mkdir()
        for name in names:
            print("Downloading",name,flush=True)
            archive=download(assets[name],tmp)
            with zipfile.ZipFile(archive) as z:
                if sum(i.file_size for i in z.infolist())>300_000_000:raise ValueError("Uncompressed archive too large")
                report=json.loads(z.read("report.json"));files=report["files"]
                if len(files)!=report["tileCount"] or not files:raise ValueError("Invalid report")
                match=REGION.fullmatch(name);region=match[1] if match else None
                prefix="tiles/regions/"+region+"/" if region else "tiles/"
                seen=set();paths=[]
                for f in files:
                    path=f["path"].removeprefix("/tiles/")
                    if not PATTERN.fullmatch(path) or path in seen:raise ValueError("Invalid tile path")
                    seen.add(path);raw=z.read(path)
                    if len(raw)!=f["bytes"] or ("sha256" in f and sha(raw)!=f["sha256"]):raise ValueError("Tile integrity failure")
                    p=stage/(prefix+path);p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw);paths.append(path)
                    if not region:offline.append({"path":"/"+prefix+path,"bytes":len(raw)})
                if region:
                    model=z.read("landscape.glb");m=json.loads(z.read("landscape-report.json"))
                    if model[:4]!=b"glTF" or sha(model)!=m["sha256"] or not m["notMonumentScan"]:raise ValueError("GLB integrity failure")
                    model_path="atlas-models/"+region+"/landscape.glb";p=stage/model_path;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(model)
                    img=[p for p in paths if p.startswith("imagery/")];maxz=max(int(p.split("/")[1]) for p in img);minz=min(int(p.split("/")[1]) for p in img)
                    config["regions"].append({"id":region,"bounds":xyz_bounds(img,maxz),"minzoom":minz,"maxzoom":maxz,"imagery":"/"+prefix+"imagery/{z}/{x}/{y}.png","model":"/"+model_path,"attribution":report["imagery"]["credit"]+" / "+report["terrain"]["credit"],"source":report["imagery"]["source"],"classification":"dem-landscape","date":report["imagery"]["date"]})
                else:
                    kind=paths[0].split("/")[0];levels=[int(p.split("/")[1]) for p in paths];ext=Path(paths[0]).suffix
                    config["national"][kind]={"url":"/tiles/"+kind+"/{z}/{x}/{y}"+ext,"bounds":xyz_bounds(paths,max(levels)),"minzoom":min(levels),"maxzoom":max(levels),"attribution":report[kind]["credit"],"source":report[kind]["source"]}
                report_path=stage/"atlas-reports"/(region or name.removesuffix(".zip"))/"report.json";report_path.parent.mkdir(parents=True,exist_ok=True);report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
        manifest=stage/"tiles/offline-manifest.json";manifest.write_text(json.dumps({"license":"See atlas-reports; NASA Blue Marble and AWS terrain source terms","attribution":"NASA Earth Observatory / Mapzen / AWS Open Data","tiles":offline}),encoding="utf-8")
        p=stage/"data/local-atlas.json";p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(config,ensure_ascii=False,indent=2),encoding="utf-8")
        # Copy verified assets first; publish manifest last so it never references missing new files.
        for src in stage.rglob("*"):
            if src.is_file() and src!=p:
                dest=ROOT/"public"/src.relative_to(stage);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dest)
        dest=ROOT/"public/data/local-atlas.json";dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest)
    print("Installed",len(offline),"national tiles and",len(config["regions"]),"regional models. npm run dev")
if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--tag",default="data-v0.3-46746134703");args=parser.parse_args();install(args.tag)
