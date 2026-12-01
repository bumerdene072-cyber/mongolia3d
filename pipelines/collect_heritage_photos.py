"""Collect openly licensed original photographs via Wikimedia Commons API.
Candidate photo sets only; copyright licenses do not establish coverage or reconstruction accuracy."""
import argparse,hashlib,html,json,re,time
from pathlib import Path
from urllib.parse import urlparse
import requests
from PIL import Image
API="https://commons.wikimedia.org/w/api.php"
AGENT="Mongolia3D heritage photogrammetry research (https://github.com/bumerdene072-cyber/mongolia3d)"
CATEGORIES={"erdene-eastern":"Eastern Zuu Temple","erdene-western":"Western Zuu Temple","lavrin":"Lavrin Temple"}
def clean(s):return html.unescape(re.sub("<[^>]+>"," ",s or "")).strip()
def api(params):
    r=requests.get(API,params={"format":"json","formatversion":2,**params},headers={"User-Agent":AGENT},timeout=40);r.raise_for_status();d=r.json()
    if "error" in d:raise ValueError(d["error"])
    return d
def collect(site,out):
    out.mkdir(parents=True,exist_ok=True);images=out/"images";images.mkdir(exist_ok=True);all_pages=[];cont={}
    while True:
        d=api({"action":"query","generator":"categorymembers","gcmtitle":"Category:"+CATEGORIES[site],"gcmtype":"file","gcmlimit":50,"prop":"imageinfo","iiprop":"url|size|mime|extmetadata","iiextmetadatafilter":"LicenseShortName|LicenseUrl|Artist|Credit|AttributionRequired|Restrictions|ImageDescription|DateTimeOriginal",**cont})
        all_pages.extend(d.get("query",{}).get("pages",[]))
        cont=d.get("continue")
        if not cont:break
    records=[]
    for p in sorted(all_pages,key=lambda p:p["title"]):
        i=(p.get("imageinfo") or [{}])[0];m=i.get("extmetadata",{})
        def val(k):return clean(m.get(k,{}).get("value",""))
        lic=val("LicenseShortName");licurl=val("LicenseUrl");title=p["title"];desc=val("ImageDescription")
        # Strict 4.0 compatible rights. Avoid interiors and obviously different objects.
        if not (re.fullmatch(r"CC BY(?:-SA)? (?:2\.0|2\.5|3\.0|4\.0)",lic) or lic in ("CC0","Public domain")) or val("Restrictions"):continue
        if re.search(r"interior|inside|altar|buddha|painting|detail|statue",title,re.I):continue
        if i.get("mime")!="image/jpeg" or min(i.get("width",0),i.get("height",0))<1200 or i.get("size",0)>25_000_000:continue
        url=i.get("url","")
        if urlparse(url).hostname!="upload.wikimedia.org":continue
        creator=val("Artist")
        if not creator and lic not in ("CC0","Public domain"):continue
        dest=images/(str(p["pageid"])+".jpg")
        if not dest.exists():
            with requests.get(url,headers={"User-Agent":AGENT},stream=True,timeout=(20,90)) as r:
                if r.status_code==429:
                    print("Rate limited; stop and honor Retry-After",r.headers.get("Retry-After"),flush=True);break
                r.raise_for_status()
                with dest.open("wb") as f:
                    for c in r.iter_content(65536):
                        if f.tell()+len(c)>25_000_000:raise ValueError("Photo exceeds size bound")
                        f.write(c)
            time.sleep(3)
        with Image.open(dest) as im:
            im.verify()
        rec={"file":dest.name,"title":title,"source":i.get("descriptionurl"),"original":url,"author":creator,"license":lic,"licenseUrl":licurl,"description":desc,"width":i["width"],"height":i["height"],"sha256":hashlib.sha256(dest.read_bytes()).hexdigest()}
        records.append(rec)
        if len(records)>=30:break
    manifest={"site":site,"category":CATEGORIES[site],"photos":records,"outputLicense":"CC BY-SA 4.0 if any source is CC BY-SA 4.0; otherwise CC BY 4.0","classification":"candidate exterior photo set; manual overlap and rights review required"}
    (out/"photos.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8");print(site,"PHOTOS",len(records),flush=True)
    if len(records)<5:raise ValueError("Insufficient candidate photos")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--site",required=True,choices=CATEGORIES);p.add_argument("--output",required=True);a=p.parse_args();collect(a.site,Path(a.output))
