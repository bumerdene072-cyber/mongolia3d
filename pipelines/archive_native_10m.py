"""Bounded, resumable GitHub release archive of original TCI COGs.
No synthetic tiles; only publish after exact inventory and SHA-256 reconciliation."""
import argparse, concurrent.futures, hashlib, json, os, re, shutil, zipfile
from pathlib import Path
from national_10m import COL, PERIOD, CREDIT, SOURCE, BASE, download_one
LIMIT=1_500_000_000
TOTAL_LIMIT=100_000_000_000
def read(p):return json.loads(Path(p).read_text(encoding="utf-8"))
def write(p,obj):Path(p).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf-8")
def digest(p):
    with Path(p).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def prepare(invpath,out):
    inv=read(invpath);items=inv["tiles"]
    if inv["dataset"]!=COL or inv["period"]!=PERIOD or inv.get("uncoveredFootprintFractionDegrees",1)>.005:raise ValueError("Invalid national inventory")
    ids=[x["id"] for x in items]
    if len(ids)<100 or len(ids)!=len(set(ids)) or any(not re.fullmatch(r"[0-9]{2}[A-Z]{3}_"+PERIOD,k) for k in ids):raise ValueError("Invalid IDs")
    if any(not isinstance(x.get("bytes"),int) or not 0<x["bytes"]<LIMIT for x in items):raise ValueError("Missing or oversized native source files")
    total=sum(x["bytes"] for x in items)
    if total>TOTAL_LIMIT:raise ValueError("Source exceeds the 100 GB transfer safety cap")
    out.mkdir(parents=True,exist_ok=True);shards=[]
    # Deterministic geographic ID order; allow margin for metadata and ZIP headers.
    bucket=[];size=0
    for x in sorted(items,key=lambda i:i["id"]):
        if bucket and size+x["bytes"]>LIMIT:
            shards.append(bucket);bucket=[];size=0
        bucket.append(x);size+=x["bytes"]
    if bucket:shards.append(bucket)
    if len(shards)>200:raise ValueError("Too many shards")
    plan={"dataset":COL,"period":PERIOD,"source":SOURCE,"license":"CC BY 4.0","attribution":CREDIT,"tileCount":len(items),"nativeBytes":total,"shards":[{"id":f"{i+1:03d}","tiles":len(b),"nativeBytes":sum(t["bytes"] for t in b),"asset":f"mongolia-10m-part-{i+1:03d}.zip","ids":[t["id"] for t in b]} for i,b in enumerate(shards)]}
    for item,b in zip(plan["shards"],shards):write(out/(item["id"]+".json"),b)
    write(out/"archive-plan.json",plan);shutil.copy2(invpath,out/"inventory.json")
    print(json.dumps({k:v for k,v in plan.items() if k!="shards"},indent=2),flush=True)
    print("SHARDS",len(shards),flush=True)
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"],"a") as f:f.write("matrix="+json.dumps({"shard":[x["id"] for x in plan["shards"]]},separators=(",",":"))+"\n")
def build(plan_dir,shard,out):
    if not re.fullmatch(r"\d{3}",shard):raise ValueError("Invalid shard")
    plan=read(plan_dir/"archive-plan.json")
    spec=next(x for x in plan["shards"] if x["id"]==shard);items=read(plan_dir/(shard+".json"))
    if [i["id"] for i in items]!=spec["ids"]:raise ValueError("Plan mismatch")
    out.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(out).free<spec["nativeBytes"]*2.2+200_000_000:raise ValueError("Insufficient runner disk")
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:receipts=list(pool.map(lambda i:download_one(i,out),items))
    receipt={"shard":shard,"tiles":receipts,"nativeBytes":sum(r["bytes"] for r in receipts),"license":"CC BY 4.0","attribution":CREDIT,"source":SOURCE}
    if receipt["nativeBytes"]!=spec["nativeBytes"]:raise ValueError("Source length drift")
    name=spec["asset"];zip_path=out/name
    write(out/"part-receipt.json",receipt)
    with zipfile.ZipFile(zip_path,"w",compression=zipfile.ZIP_STORED,allowZip64=True) as z:
        for r in receipts:
            d=out/"native"/r["id"]
            for n in ["TCI.tif","scene_metadata.json","receipt.json"]:z.write(d/n,arcname="native/"+r["id"]+"/"+n)
        z.write(out/"part-receipt.json","part-receipt.json")
    if zip_path.stat().st_size>=1_950_000_000:raise ValueError("Release asset exceeds safety limit")
    # Read every ZIP entry once and check original TIFF SHA-256.
    with zipfile.ZipFile(zip_path) as z:
        if z.testzip() is not None:raise ValueError("ZIP CRC failure")
        for r in receipts:
            with z.open("native/"+r["id"]+"/TCI.tif") as f:
                if hashlib.file_digest(f,"sha256").hexdigest()!=r["sha256"]:raise ValueError("Archive content mismatch")
    receipt.update({"asset":name,"archiveBytes":zip_path.stat().st_size,"archiveSha256":digest(zip_path)})
    write(out/"shard-receipt.json",receipt)
    print("VERIFIED SHARD",shard,len(receipts),receipt["archiveBytes"],flush=True)
def reconcile(plan_dir,receipts_dir,assets_file,out):
    plan=read(plan_dir/"archive-plan.json");inv=read(plan_dir/"inventory.json")
    expected={x["id"]:x for x in inv["tiles"]}
    assets={a["name"]:a for a in read(assets_file)}
    found={};parts=[]
    for s in plan["shards"]:
        receipt=read(receipts_dir/("receipt-"+s["id"])/"shard-receipt.json")
        if receipt["shard"]!=s["id"] or receipt["asset"]!=s["asset"] or [x["id"] for x in receipt["tiles"]]!=s["ids"]:raise ValueError("Shard receipt mismatch")
        asset=assets.get(s["asset"])
        if not asset or asset["state"]!="uploaded" or asset["size"]!=receipt["archiveBytes"] or asset.get("digest")!="sha256:"+receipt["archiveSha256"]:raise ValueError("Remote asset missing or checksum mismatch "+s["asset"])
        for r in receipt["tiles"]:
            k=r["id"]
            if k in found or k not in expected or r["bytes"]!=expected[k]["bytes"] or not re.fullmatch("[a-f0-9]{64}",r["sha256"]):raise ValueError("Invalid native receipt")
            found[k]=r
        parts.append({k:receipt[k] for k in ["shard","asset","archiveBytes","archiveSha256","nativeBytes"]})
    if set(found)!=set(expected):raise ValueError("Archive incomplete")
    result={"nationalComplete":True,"dataset":COL,"period":PERIOD,"source":SOURCE,"license":"CC BY 4.0","attribution":CREDIT,"tileCount":len(found),"nativeBytes":sum(x["bytes"] for x in found.values()),"archiveBytes":sum(p["archiveBytes"] for p in parts),"parts":parts,"receipts":list(found.values()),"scope":"All TCI files in the verified national footprint inventory, not optional PIXEL_MAP or raw satellite bands; source native-pixel cloud/nodata quality not guaranteed."}
    out.mkdir(parents=True,exist_ok=True);write(out/"national-completion.json",result);shutil.copy2(plan_dir/"inventory.json",out/"inventory.json");shutil.copy2(plan_dir/"archive-plan.json",out/"archive-plan.json")
    print(json.dumps({k:v for k,v in result.items() if k not in ("receipts","parts")},indent=2),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="mode",required=True)
    a=sub.add_parser("prepare");a.add_argument("inventory",type=Path);a.add_argument("output",type=Path)
    b=sub.add_parser("build");b.add_argument("plan",type=Path);b.add_argument("shard");b.add_argument("output",type=Path)
    c=sub.add_parser("reconcile");c.add_argument("plan",type=Path);c.add_argument("receipts",type=Path);c.add_argument("assets",type=Path);c.add_argument("output",type=Path)
    a=p.parse_args()
    if a.mode=="prepare":prepare(a.inventory,a.output)
    elif a.mode=="build":build(a.plan,a.shard,a.output)
    else:reconcile(a.plan,a.receipts,a.assets,a.output)
