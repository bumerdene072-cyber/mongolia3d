"""Import catalog-listed public CC BY OBJ files and declared textures, never viewer scraping."""
import hashlib,json,shlex,struct,shutil,re
from pathlib import Path,PurePosixPath
from urllib.parse import urljoin,urlparse,quote
import requests,trimesh,numpy as np
ROOT=Path("artifacts/open-heritage")
PUBLIC=Path("public/open-heritage")
def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def get(url,path):
    path.parent.mkdir(parents=True,exist_ok=True)
    with requests.get(url,stream=True,timeout=(15,60),headers={"User-Agent":"Mongolia3D CC BY heritage importer"}) as r:
        r.raise_for_status()
        if urlparse(r.url).hostname!="kompakkt.de" or "html" in r.headers.get("Content-Type","").lower():raise ValueError("Not a public asset")
        with path.open("wb") as f:
            for c in r.iter_content(1024*1024):
                if f.tell()+len(c)>180_000_000:raise ValueError("Size limit")
                f.write(c)
    if not path.stat().st_size:raise ValueError("Empty file")
def dep(base,folder,name):
    p=PurePosixPath(name.replace("\\","/"))
    if p.is_absolute() or ".." in p.parts or not p.parts or any(":" in a for a in p.parts):raise ValueError("Unsafe dependency")
    target=folder/Path(*p.parts)
    if not target.exists():get(urljoin(base,quote(str(p),safe="/")),target)
    return target
def convert(r):
    folder=ROOT/r["id"];orig=folder/"original";orig.mkdir(parents=True,exist_ok=True)
    url=r["original"];base=url.rsplit("/",1)[0]+"/";obj=orig/url.rsplit("/",1)[1]
    get(url,obj)
    with obj.open(encoding="utf-8-sig") as stream:
        mats=[l.split(None,1)[1].strip() for l in stream if l.strip().startswith("mtllib ")]
    for name in mats:
        mtl=dep(base,orig,name)
        for l in mtl.read_text(encoding="utf-8-sig").splitlines():
            if re.match(r"^\s*(map_\w+|bump|disp|decal|norm)\s+",l,re.I):
                parts=shlex.split(l.strip().split(None,1)[1])
                if not parts or parts[0].startswith("-"):raise ValueError("Texture options require manual review")
                dep(base,orig,str(mtl.relative_to(orig).parent/" ".join(parts)))
    scene=trimesh.load(obj,force="scene",process=False)
    faces=sum(len(m.faces) for m in scene.geometry.values() if isinstance(m,trimesh.Trimesh))
    if faces<1000 or not np.isfinite(scene.bounds).all():raise ValueError("Invalid geometry")
    scene.metadata.update({"creator":r["creator"],"license":r["licenseUrl"],"source":r["source"],"changes":"OBJ to GLB, no decimation"})
    data=scene.export(file_type="glb",include_normals=True);path=folder/(r["id"]+".glb");path.write_bytes(data)
    if struct.unpack_from("<4sII",data)!=(b"glTF",2,len(data)):raise ValueError("Invalid GLB")
    n,t=struct.unpack_from("<I4s",data,12);g=json.loads(data[20:20+n])
    if any("uri" in x and not x["uri"].startswith("data:") for x in g.get("images",[])+g.get("buffers",[])):raise ValueError("External dependency")
    loaded=trimesh.load(path,force="scene",process=False)
    if sum(len(m.faces) for m in loaded.geometry.values() if isinstance(m,trimesh.Trimesh))!=faces:raise ValueError("Triangle count changed")
    if any(p.suffix.lower() in (".png",".jpg",".jpeg",".tif",".bmp") for p in orig.rglob("*")) and not g.get("images"):raise ValueError("Texture lost")
    result={**r,"classification":"digitized-archaeological-object","kind":"glb","url":"/open-heritage/"+path.name,"triangles":faces,"embeddedImages":len(g.get("images",[])),"bytes":len(data),"sha256":digest(path),"attribution":r["creator"]+" / Kompakkt / CC BY 4.0","changes":"OBJ to GLB without decimation; no inferred measurement accuracy.","localViewer":len(data)<=25_000_000,"originalFiles":[{"path":str(p.relative_to(orig)),"bytes":p.stat().st_size,"sha256":digest(p)} for p in orig.rglob("*") if p.is_file()]}
    (folder/"provenance.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    if result["localViewer"]:shutil.copy2(path,PUBLIC/path.name)
    print("VERIFIED",r["id"],faces,"triangles",result["embeddedImages"],"images",len(data),"bytes",flush=True)
    return result
def main():
    ROOT.mkdir(parents=True,exist_ok=True);PUBLIC.mkdir(parents=True,exist_ok=True)
    records=[];errors=[]
    for r in json.loads(Path("pipelines/open_heritage_sources.json").read_text(encoding="utf-8")):
        try:records.append(convert(r))
        except Exception as e:
            errors.append({"id":r["id"],"error":str(e)});print("FAILED",r["id"],str(e),flush=True);shutil.rmtree(ROOT/r["id"],ignore_errors=True)
    d={"version":1,"classification":"digitized-archaeological-object","records":records,"failures":errors}
    (ROOT/"report.json").write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding="utf-8")
    (PUBLIC/"manifest.json").write_text(json.dumps({**d,"records":[r for r in records if r["localViewer"]]},ensure_ascii=False,indent=2),encoding="utf-8")
    print("IMPORTED",len(records),"OF 4",flush=True)
    if not records:raise SystemExit("No original public model fetched.")
if __name__=="__main__":main()
