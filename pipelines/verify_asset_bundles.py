"""Fail closed for missing or corrupt generated tiles or GLBs."""
import sys, json, hashlib, struct
from pathlib import Path
root=Path(sys.argv[1])
for name in ("mongolia-national-imagery","mongolia-national-terrain"):
    if not (root/name/"report.json").is_file():raise SystemExit("missing "+name)
for d in sorted(root.iterdir()):
    if not d.is_dir():continue
    r=json.loads((d/"report.json").read_text())
    if len(r["files"])!=r["tileCount"] or not r["files"]:raise ValueError(d)
    seen=set()
    for f in r["files"]:
        path=f["path"].removeprefix("/tiles/")
        if path in seen or ".." in Path(path).parts:raise ValueError(path)
        seen.add(path);data=(d/path).read_bytes()
        if len(data)!=f["bytes"] or ("sha256" in f and hashlib.sha256(data).hexdigest()!=f["sha256"]):raise ValueError(path)
    if d.name.startswith("region-"):
        b=(d/"landscape.glb").read_bytes();magic,version,size=struct.unpack_from("<4sII",b)
        meta=json.loads((d/"landscape-report.json").read_text())
        if (magic,version,size)!=(b"glTF",2,len(b)) or hashlib.sha256(b).hexdigest()!=meta["sha256"] or not meta["notMonumentScan"]:raise ValueError("bad landscape GLB")
    print(d.name, r["tileCount"],r["bytes"])
