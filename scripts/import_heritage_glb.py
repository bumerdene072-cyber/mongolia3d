"""Validate authorized original monument GLB; never generate a substitute or scrape a viewer."""
import argparse, hashlib, json, re, shutil, struct
from pathlib import Path
ALLOWED={"CC0-1.0","CC-BY-4.0","CC-BY-SA-4.0","written-permission"}
def verify(file):
    b=file.read_bytes()
    if len(b)<20 or len(b)>250_000_000:raise ValueError("GLB size")
    if struct.unpack_from("<4sII",b)!=(b"glTF",2,len(b)):raise ValueError("Not GLB v2")
    n,t=struct.unpack_from("<I4s",b,12)
    if t!=b"JSON" or n%4 or 20+n>len(b):raise ValueError("Invalid GLB JSON")
    d=json.loads(b[20:20+n])
    if not d.get("meshes") or not d.get("nodes") or not any(p.get("attributes",{}).get("POSITION") is not None for m in d["meshes"] for p in m.get("primitives",[])):raise ValueError("No mesh geometry")
    if any("uri" in x and not x["uri"].startswith("data:") for k in ("images","buffers") for x in d.get(k,[])):raise ValueError("External dependencies not allowed")
    return hashlib.sha256(b).hexdigest()
def main():
    p=argparse.ArgumentParser();p.add_argument("glb");p.add_argument("provenance");p.add_argument("--output",default="artifacts/heritage-originals");a=p.parse_args()
    src=Path(a.glb);meta=json.loads(Path(a.provenance).read_text())
    fields=["id","title","creator","source","license","licenseEvidence","captureMethod","captureDate","siteConsentEvidence","publicDisplayAllowed","redistributionAllowed","commercialUseAllowed"]
    if any(k not in meta or not meta[k] for k in fields):raise ValueError("Rights and provenance fields are required")
    if not re.fullmatch(r"[a-z0-9-]{1,80}",meta["id"]) or not meta["source"].startswith("https://") or meta["license"] not in ALLOWED or meta["captureMethod"] not in ("photogrammetry","terrestrial-lidar","structured-light","laser-scanning"):raise ValueError("Invalid provenance")
    if any(meta[k] is not True for k in ("publicDisplayAllowed","redistributionAllowed","commercialUseAllowed")):raise ValueError("Insufficient publication rights")
    digest=verify(src);dest=Path(a.output)/meta["id"];dest.mkdir(parents=True,exist_ok=True)
    shutil.copy2(src,dest/"original.glb");meta.update({"sha256":digest,"bytes":src.stat().st_size,"classification":"measured-monument-scan","reviewStatus":"provenance supplied by importer; legal and visual review still required"})
    (dest/"provenance.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding="utf-8");print(dest)
if __name__=="__main__":main()
