"""Read-only catalog audit; no speculative translations or automatic publication."""
import argparse,json,math,unicodedata,re
from collections import Counter,defaultdict
from pathlib import Path
LANGS=("en","ru","zh","ko","ja","kk","de","tr","mn")
def norm(s):return re.sub(r"\W+","",unicodedata.normalize("NFKC",s).casefold())
def hav(a,b):
    x,y=map(math.radians,(a["lat"],b["lat"]));dl=math.radians(b["lon"]-a["lon"])
    h=math.sin((y-x)/2)**2+math.cos(x)*math.cos(y)*math.sin(dl/2)**2
    return 12742000*math.asin(min(1,math.sqrt(h)))
def main():
    p=argparse.ArgumentParser();p.add_argument("catalog");p.add_argument("output");a=p.parse_args()
    raw=json.loads(Path(a.catalog).read_text());rows=raw["places"];seen=set();invalid=[];langs=Counter();groups=defaultdict(list);categories=Counter();missing=[]
    for r in rows:
        id=r.get("id");ns=r.get("names") or {}
        if not id or id in seen or not isinstance(r.get("lat"),(float,int)) or not isinstance(r.get("lon"),(float,int)) or not 40<=r["lat"]<=53 or not 85<=r["lon"]<=121 or not ns or not r.get("source") or not r.get("license"):
            invalid.append(id);continue
        seen.add(id);categories[r["category"]]+=1
        for l in LANGS:
            if ns.get(l,"").strip():langs[l]+=1
        if any(not ns.get(l,"").strip() for l in LANGS):missing.append(id)
        if r["category"]!="region":
            for n in {norm(s) for s in ns.values() if isinstance(s,str)}-{""}:groups[(r["category"],n)].append(r)
    pairs=set()
    for group in groups.values():
        # Latitude sweep avoids quadratic comparisons over widespread common names.
        group.sort(key=lambda r:r["lat"])
        for i,a0 in enumerate(group):
            for b in group[i+1:]:
                if b["lat"]-a0["lat"]>.003:break
                if hav(a0,b)<=250:pairs.add(tuple(sorted([a0["id"],b["id"]])))
    out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    report={"sourceSha256":raw["meta"]["sha256"],"records":len(rows),"validSchema":len(seen),"invalidRecords":len(invalid),"byCategory":dict(categories),"explicitLocaleNames":{l:langs[l] for l in LANGS},"recordsWithMissingLocales":len(missing),"possibleDuplicatePairs":len(pairs),"reviewStatus":"machine audit only; no field verification; pairs require editor decision"}
    (out/"quality-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    (out/"review-queue.json").write_text(json.dumps({"invalid":invalid,"possibleDuplicates":sorted(pairs),"missingLocales":missing},ensure_ascii=False,separators=(",",":")))
    print(json.dumps(report,ensure_ascii=False,indent=2))
    if invalid:raise SystemExit("Invalid records; audit failed")
if __name__=="__main__":main()
