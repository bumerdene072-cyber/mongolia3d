"""Check public model metadata, not viewer payloads. Never infer download rights."""
import json, re, time, requests
from pathlib import Path
API="https://api.sketchfab.com/v3/"
COLLECTION="95657ab5911741b8b1e922fb4b91e012"
KNOWN=["f993e1070d924e36939eae4733660c4b","b8698bb4867244f6bb8eae41adf52fb9"]
def get(url):
    for attempt in range(3):
        try:
            r=requests.get(url,timeout=30);r.raise_for_status();return r.json()
        except requests.RequestException:
            if attempt==2:raise
            time.sleep(2**attempt)
def main():
    ids=set(KNOWN);url=API+"collections/"+COLLECTION+"/models";errors=[]
    for _ in range(10):
        try:
            data=get(url)
            ids.update(x["uid"] for x in data["results"] if re.fullmatch(r"[a-f0-9]{32}",x["uid"]))
            url=data.get("next")
            if not url:break
            if not url.startswith(API):raise ValueError("Unexpected page URL")
        except Exception as e:errors.append({"collection":str(e)});break
    out=[]
    for uid in sorted(ids):
        try:
            m=get(API+"models/"+uid);lic=m.get("license") or {};label=lic.get("label","");name=m.get("name","")
            downloadable=m.get("isDownloadable") is True
            license_url=lic.get("url","")
            open_license=bool(re.fullmatch(r"https?://creativecommons\.org/(?:licenses/(?:by|by-sa)/[0-9.]+|publicdomain/zero/[0-9.]+)/?",license_url))
            out.append({"id":uid,"title":name,"source":m.get("viewerUrl") or "https://sketchfab.com/3d-models/"+uid,"creator":(m.get("user") or {}).get("displayName"),"license":label,"licenseUrl":license_url,"downloadable":downloadable,"status":"official-download-candidate-manual-rights-review" if downloadable and open_license else "view-only-or-restricted","note":"No original binary downloaded; verify actual capture provenance, rights and site consent before import."})
        except Exception as e:errors.append({"id":uid,"error":str(e)})
    p=Path("artifacts/heritage-audit");p.mkdir(parents=True,exist_ok=True)
    r={"collection":COLLECTION,"modelsChecked":len(out),"downloadCandidates":sum(x["status"].startswith("official") for x in out),"errors":errors,"records":out}
    (p/"source-audit.json").write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in r.items() if k!="records"},indent=2))
    if not out:raise SystemExit("No metadata verified")
if __name__=="__main__":main()
