"""Archive all 2,664 original reflectance mosaic COGs as verified release assets.
The separate verified PIXEL_MAP release is not duplicated. No re-encoding or resampling."""
import argparse,concurrent.futures as cf,hashlib,json,os,re,shutil,zipfile
from pathlib import Path
from spectral_archive import BASE,COL,PERIOD,CREDIT,SOURCE,NATIVE,one,sha,write
LIMIT=1_850_000_000
EXPECTED_BYTES=346_550_320_311
MANIFEST_SHA="f0518fca053fad524e552be67eebdbea372d8a2db2e187684974bbf327b99b07"
def read(p):return json.loads(Path(p).read_text(encoding="utf-8"))
def key(a):return a["tile"]+"/"+a["key"]
def validate(invpath):
    if sha(invpath)!=MANIFEST_SHA:raise ValueError("Source inventory checksum mismatch")
    inv=read(invpath);ids={t["id"] for t in inv["tiles"]};items=[a for a in inv["items"] if a["key"] in NATIVE]
    if inv["dataset"]!=COL or inv["period"]!=PERIOD or len(ids)!=222 or len(items)!=2664 or {key(a) for a in items}!={t+"/"+k for t in ids for k in NATIVE}:raise ValueError("Invalid inventory")
    if any(not re.fullmatch(r"[0-9]{2}[A-Z]{3}_"+PERIOD,a["tile"]) or a["url"]!=BASE+a["tile"]+"/"+a["key"]+".tif" or not 0<a["bytes"]<LIMIT for a in items):raise ValueError("Invalid source")
    if sum(a["bytes"] for a in items)!=EXPECTED_BYTES:raise ValueError("Unexpected source byte sum")
    return inv,items
def prepare(invpath,out):
    inv,items=validate(invpath);out.mkdir(parents=True,exist_ok=True)
    # First-fit decreasing packing, deterministic, bounded ZIP size.
    buckets=[];sizes=[]
    for a in sorted(items,key=lambda a:(-a["bytes"],key(a))):
        i=next((i for i,n in enumerate(sizes) if n+a["bytes"]<=LIMIT),None)
        if i is None:i=len(buckets);buckets.append([]);sizes.append(0)
        buckets[i].append(a);sizes[i]+=a["bytes"]
    parts=[]
    for i,(bucket,n) in enumerate(zip(buckets,sizes),1):
        sid=f"{i:03d}";bucket=sorted(bucket,key=key);write(out/(sid+".json"),bucket)
        parts.append({"id":sid,"asset":f"mongolia-spectral-part-{sid}.zip","nativeBytes":n,"keys":[key(a) for a in bucket]})
    # Group four archives per runner, with four runners in parallel, to avoid hundreds of setup jobs.
    batches=[]
    for i in range(0,len(parts),4):
        bid=f"{len(batches)+1:03d}";group=[p["id"] for p in parts[i:i+4]];batches.append({"id":bid,"parts":group})
        (out/("batch-"+bid+".txt")).write_text("\n".join(group)+"\n",encoding="ascii")
    if len(parts)>250 or len(batches)>64:raise ValueError("Plan exceeds explicit resource cap")
    plan={"dataset":COL,"period":PERIOD,"license":"CC BY 4.0","attribution":CREDIT,"source":SOURCE,"tileCount":222,"fileCount":2664,"nativeBytes":EXPECTED_BYTES,"parts":parts,"batches":batches}
    write(out/"plan.json",plan);shutil.copy2(invpath,out/"inventory.json")
    print("PLAN",json.dumps({k:v for k,v in plan.items() if k not in ("parts","batches")}),"PARTS",len(parts),"BATCHES",len(batches),flush=True)
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"],"a") as f:f.write("matrix="+json.dumps({"batch":[b["id"] for b in batches]},separators=(",",":"))+"\n")
def build(plan_dir,sid,out):
    if not re.fullmatch(r"\d{3}",sid):raise ValueError("Bad part ID")
    inv,_=validate(plan_dir/"inventory.json");tiles={t["id"]:t for t in inv["tiles"]}
    plan=read(plan_dir/"plan.json");spec=next(p for p in plan["parts"] if p["id"]==sid);items=read(plan_dir/(sid+".json"))
    if [key(a) for a in items]!=spec["keys"]:raise ValueError("Part plan mismatch")
    out.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(out).free<spec["nativeBytes"]*2.2+300_000_000:raise ValueError("Insufficient runner disk")
    with cf.ThreadPoolExecutor(max_workers=3) as pool:receipts=list(pool.map(lambda a:one(a,out,tiles[a["tile"]]),items))
    if sum(r["bytes"] for r in receipts)!=spec["nativeBytes"]:raise ValueError("Part source size drift")
    report={"part":sid,"asset":spec["asset"],"source":SOURCE,"license":"CC BY 4.0","attribution":CREDIT,"nativeBytes":spec["nativeBytes"],"receipts":receipts}
    write(out/"part-receipt.json",report);zpath=out/spec["asset"]
    with zipfile.ZipFile(zpath,"w",compression=zipfile.ZIP_STORED,allowZip64=True) as z:
        for r in receipts:
            d=out/"native"/r["tile"]
            for n in [r["key"]+".tif",r["key"]+".receipt.json"]:z.write(d/n,"native/"+r["tile"]+"/"+n)
        z.write(out/"part-receipt.json","part-receipt.json")
    if zpath.stat().st_size>=2_000_000_000:raise ValueError("Release asset size limit")
    with zipfile.ZipFile(zpath) as z:
        if z.testzip() is not None:raise ValueError("ZIP CRC failure")
        for r in receipts:
            with z.open("native/"+r["tile"]+"/"+r["key"]+".tif") as f:
                if hashlib.file_digest(f,"sha256").hexdigest()!=r["sha256"]:raise ValueError("ZIP source checksum mismatch")
    report.update({"archiveBytes":zpath.stat().st_size,"archiveSha256":sha(zpath)})
    write(out/"shard-receipt.json",report)
    print("VERIFIED PART",sid,len(receipts),report["archiveBytes"],flush=True)
def reconcile(plan_dir,receipts_dir,assets_file,out):
    inv,items=validate(plan_dir/"inventory.json");expected={key(a):a for a in items};plan=read(plan_dir/"plan.json")
    assets={a["name"]:a for a in read(assets_file)};found={};parts=[];transforms={}
    receipts={p.name:p for p in receipts_dir.rglob("part-*.json")}
    for s in plan["parts"]:
        r=read(receipts["part-"+s["id"]+".json"])
        if r["part"]!=s["id"] or r["asset"]!=s["asset"] or [key(x) for x in r["receipts"]]!=s["keys"] or r["nativeBytes"]!=s["nativeBytes"]:raise ValueError("Bad receipt")
        asset=assets.get(s["asset"])
        if not asset or asset["state"]!="uploaded" or asset["size"]!=r["archiveBytes"] or asset.get("digest")!="sha256:"+r["archiveSha256"]:raise ValueError("Missing or mismatched remote asset "+s["asset"])
        for a in r["receipts"]:
            k=key(a)
            if k in found or k not in expected or a["bytes"]!=expected[k]["bytes"] or a["pixelsRead"]!=10980**2 or a["dtype"]!="uint16" or not re.fullmatch("[a-f0-9]{64}",a["sha256"]):raise ValueError("Bad raster receipt")
            tr=(a["crs"],tuple(a["transform"]))
            if a["tile"] in transforms and transforms[a["tile"]]!=tr:raise ValueError("Band grid alignment mismatch")
            transforms[a["tile"]]=tr;found[k]=a
        parts.append({k:r[k] for k in ("part","asset","nativeBytes","archiveBytes","archiveSha256")})
    if set(found)!=set(expected) or sum(a["bytes"] for a in found.values())!=EXPECTED_BYTES:raise ValueError("Incomplete archive")
    result={"nationalSpectralComplete":True,"fileCount":len(found),"tileCount":222,"nativeBytes":EXPECTED_BYTES,"archiveBytes":sum(p["archiveBytes"] for p in parts),"pixelReads":sum(a["pixelsRead"] for a in found.values()),"maskedPixels":sum(a["maskedPixels"] for a in found.values()),"source":SOURCE,"attribution":CREDIT,"license":"CC BY 4.0","period":PERIOD,"scope":"12 source L2A surface reflectance mosaic bands; original provider bytes and grid; not raw individual acquisitions; no cloud-free guarantee.","pixelMapRelease":"https://github.com/bumerdene072-cyber/mongolia3d/releases/tag/mongolia-pixelmaps-46759122700","parts":parts,"receipts":list(found.values())}
    out.mkdir(parents=True,exist_ok=True);write(out/"spectral-national-completion.json",result);shutil.copy2(plan_dir/"inventory.json",out/"spectral-inventory.json");shutil.copy2(plan_dir/"plan.json",out/"spectral-archive-plan.json")
    print("COMPLETE",json.dumps({k:v for k,v in result.items() if k not in ("parts","receipts")}),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();s=p.add_subparsers(dest="mode",required=True)
    a=s.add_parser("prepare");a.add_argument("inventory",type=Path);a.add_argument("output",type=Path)
    b=s.add_parser("build");b.add_argument("plan",type=Path);b.add_argument("part");b.add_argument("output",type=Path)
    c=s.add_parser("reconcile");c.add_argument("plan",type=Path);c.add_argument("receipts",type=Path);c.add_argument("assets",type=Path);c.add_argument("output",type=Path)
    a=p.parse_args()
    if a.mode=="prepare":prepare(a.inventory,a.output)
    elif a.mode=="build":build(a.plan,a.part,a.output)
    else:reconcile(a.plan,a.receipts,a.assets,a.output)
