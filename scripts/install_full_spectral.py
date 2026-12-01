"""Install all 2,886 supplementary national COGs on the user's own disk.
Uses immutable, verified manifest and the original public source; no production service.
The complete report is written only after all file receipts match the manifest."""
import argparse,hashlib,json,shutil,sys,zipfile
from pathlib import Path,PurePosixPath
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"pipelines"))
from spectral_archive import get,download,run,KEYS,COL,PERIOD,BASE,sha
RELEASE="https://github.com/bumerdene072-cyber/mongolia3d/releases/download/mongolia-pixelmaps-46759122700/"
MANIFEST_SHA="f0518fca053fad524e552be67eebdbea372d8a2db2e187684974bbf327b99b07"
PIXEL_ZIP_SHA="4025ddfb9b8be14bbca207629bb8383acf9deb314b23391dfd43a39d063156c8"
def main(root,workers,only_tile=None):
    root.mkdir(parents=True,exist_ok=True)
    manifest=root/"spectral-inventory.json"
    if not manifest.exists() or sha(manifest)!=MANIFEST_SHA:
        response=get("GET",RELEASE+"spectral-inventory.json")
        if hashlib.sha256(response.content).hexdigest()!=MANIFEST_SHA:raise ValueError("Manifest checksum mismatch")
        manifest.write_bytes(response.content)
    d=json.loads(manifest.read_text(encoding="utf-8"))
    expected={(a["tile"],a["key"]):a for a in d["items"]}
    ids={t["id"] for t in d["tiles"]}
    if d["dataset"]!=COL or d["period"]!=PERIOD or len(ids)!=222 or set(expected)!={(t,k) for t in ids for k in KEYS} or sum(a["bytes"] for a in expected.values())!=346727094842:raise ValueError("Unexpected inventory")
    if any(a["url"]!=BASE+t+"/"+k+".tif" for (t,k),a in expected.items()):raise ValueError("Unexpected source URL")
    selected={only_tile} if only_tile else ids
    if not selected<=ids:raise ValueError("Unknown tile")
    missing=sum(a["bytes"] for (t,k),a in expected.items() if t in selected and not ((p:=root/"native"/t/(k+".tif")).exists() and p.stat().st_size==a["bytes"]))
    print("REMAINING ESTIMATED BYTES",missing,flush=True)
    if shutil.disk_usage(root).free<missing*1.10+1_000_000_000:raise ValueError("Insufficient local space")
    # Seed the exact verified PIXEL_MAP archive, including original scene metadata and receipts.
    if any(not (root/"native"/t/"PIXEL_MAP.tif").exists() for t in ids):
        archive=root/"mongolia-all-pixelmaps.zip"
        download(RELEASE+archive.name,archive,181597830)
        if sha(archive)!=PIXEL_ZIP_SHA:raise ValueError("Pixel map ZIP checksum mismatch")
        with zipfile.ZipFile(archive) as z:
            if z.testzip():raise ValueError("ZIP corruption")
            for info in z.infolist():
                p=PurePosixPath(info.filename)
                if len(p.parts)!=3 or p.parts[0]!="native":continue
                if p.parts[1] not in ids or p.parts[2] not in ("PIXEL_MAP.tif","PIXEL_MAP.receipt.json","scene_metadata.json"):raise ValueError("Invalid archive path")
                dest=root.joinpath(*p.parts);dest.parent.mkdir(parents=True,exist_ok=True)
                with z.open(info) as src,dest.open("wb") as dst:shutil.copyfileobj(src,dst)
    # Process one tile at a time, saving an independent full report after every tile.
    out=root/"tile-reports";out.mkdir(exist_ok=True)
    complete=root/"national-spectral-completion.json"
    if not only_tile and complete.exists():complete.unlink()
    for i,t in enumerate(sorted(selected),1):
        print(f"TILE {i}/{len(selected)} {t}",flush=True)
        run(root,"download",[t],workers,KEYS)
        report=root/"spectral-download-report.json";report.replace(out/(t+".json"))
    receipts=[]
    for t in sorted(selected):
        r=json.loads((out/(t+".json")).read_text(encoding="utf-8"))
        if r["verifiedFiles"]!=13:raise ValueError("Incomplete tile "+t)
        receipts.extend(r["receipts"])
    found={(r["tile"],r["key"]):r for r in receipts}
    if len(receipts)!=len(selected)*13 or set(found)!={(t,k) for t in selected for k in KEYS}:raise ValueError("Missing or duplicate file")
    for key,r in found.items():
        p=root/"native"/key[0]/(key[1]+".tif")
        if r["bytes"]!=expected[key]["bytes"] or p.stat().st_size!=r["bytes"] or sha(p)!=r["sha256"] or r["pixelsRead"]!=10980**2:raise ValueError("Final checksum or pixel audit failed")
    summary={"nationalComplete":not bool(only_tile),"files":len(receipts),"tiles":len(selected),"bytes":sum(r["bytes"] for r in receipts),"pixelReads":sum(r["pixelsRead"] for r in receipts),"maskedPixels":sum(r["maskedPixels"] for r in receipts),"source":d["source"],"attribution":d["attribution"],"license":d["license"],"scope":"Supplementary 12 reflectance mosaic bands and PIXEL_MAP; native supplier grid, not raw individual acquisitions.","receipts":receipts}
    if only_tile:complete=root/("pilot-completion-"+only_tile+".json")
    temp=complete.with_suffix(".tmp");temp.write_text(json.dumps(summary,indent=2),encoding="utf-8");temp.replace(complete)
    print("COMPLETE",summary["files"],summary["bytes"],flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("destination",type=Path);p.add_argument("--workers",type=int,default=3);p.add_argument("--only-tile",help="Single tile test, never sets nationalComplete");a=p.parse_args();main(a.destination.resolve(),a.workers,a.only_tile)
