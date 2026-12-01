"""Stage a photographer-authorized original capture set without changing photo bytes.
Input rights declaration is supplied by the operator; this does not grant or independently prove rights."""
import argparse,hashlib,json,shutil
from pathlib import Path
from PIL import Image
def main(src,out,author,evidence,site):
    if not evidence.strip() or not author.strip():raise ValueError("Capture owner/permission evidence required")
    files=sorted(p for p in src.iterdir() if p.is_file() and p.suffix.lower() in (".jpg",".jpeg",".png",".tif",".tiff"))
    if len(files)<20:raise ValueError("Capture at least 20 overlapping original photos; 100–500+ recommended for architecture")
    out.mkdir(parents=True,exist_ok=True);dest=out/"images";dest.mkdir()
    records=[];seen=set()
    for p in files:
        sha=hashlib.sha256(p.read_bytes()).hexdigest()
        if sha in seen:continue
        seen.add(sha)
        with Image.open(p) as im:
            w,h=im.size;im.verify()
        if min(w,h)<1600:raise ValueError("Original high-resolution image required: "+p.name)
        name=f"{len(records)+1:05d}"+p.suffix.lower();shutil.copy2(p,dest/name)
        records.append({"file":name,"originalName":p.name,"author":author,"license":"owned-authorized","permissionEvidence":evidence,"width":w,"height":h,"sha256":sha})
    if len(records)<20:raise ValueError("Too few unique original photos")
    (out/"photos.json").write_text(json.dumps({"site":site,"photos":records,"outputLicense":"Use only within documented authorization","classification":"operator-supplied original multi-view capture; not verified survey"},ensure_ascii=False,indent=2),encoding="utf-8")
    print("Prepared",len(records),"original photos")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source",type=Path);p.add_argument("output",type=Path);p.add_argument("--author",required=True);p.add_argument("--permission-evidence",required=True);p.add_argument("--site",required=True);a=p.parse_args();main(a.source,a.output,a.author,a.permission_evidence,a.site)
