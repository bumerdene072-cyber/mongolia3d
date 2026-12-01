"""Produce a reproducible ODbL review snapshot from a Mongolia PBF.
Spatial and schema checks are not human verification of access or safety."""
import argparse, json, hashlib
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter
import osmium
from shapely import wkb
from shapely.geometry import mapping, Point, Polygon, LineString
from shapely.validation import make_valid
LANGS=("en","ru","zh","ko","ja","kk","de","tr","mn")
ICONS={"nature":"△","heritage":"◇","city":"⌂","stay":"⌂","region":"◉","service":"+"}
def category(t):
    if t.get("access") in ("private","no"): return None
    if t.get("boundary")=="administrative" and t.get("admin_level") in ("4","6"): return "region"
    if t.get("tourism") in ("hotel","motel","guest_house","hostel","camp_site","caravan_site","chalet","resort"): return "stay"
    if t.get("historic"): return "heritage"
    if t.get("tourism") in ("attraction","museum","gallery","viewpoint","zoo","theme_park","artwork"): return "heritage"
    if t.get("natural") in ("peak","waterfall","spring","cave_entrance","volcano","water","glacier") or t.get("waterway")=="waterfall" or t.get("boundary")=="national_park": return "nature"
    if t.get("place") in ("city","town","village","hamlet"): return "city"
    if t.get("amenity") in ("fuel","hospital","clinic","pharmacy"): return "service"
def names(t):
    result={l:t["name:"+l].strip() for l in LANGS if t.get("name:"+l,"").strip()}
    if t.get("name","").strip(): result["und"]=t["name"].strip()
    return result
class Handler(osmium.SimpleHandler):
    def __init__(self):
        super().__init__(); self.rows={};self.bounds={};self.country=None;self.rejected=Counter();self.factory=osmium.geom.WKBFactory()
    def add(self,key,t,pt):
        c=category(t); ns=names(t)
        if not c or not ns: return
        if pt.is_empty or not 85<=pt.x<=121 or not 40<=pt.y<=53:
            self.rejected["invalid_or_outside_bbox"]+=1;return
        url="https://www.openstreetmap.org/"+key
        self.rows[key]={"id":"osm-"+key.replace("/","-"),"category":c,"lon":round(pt.x,6),"lat":round(pt.y,6),"names":ns,"icon":ICONS[c],"source":url,"osm":url,"sourceKey":key,"license":"ODbL-1.0","status":"source_checked","adminLevel":t.get("admin_level") if c=="region" else None,"approximate":True}
    def node(self,n):
        t=dict(n.tags)
        if n.location.valid() and category(t): self.add("node/"+str(n.id),t,Point(n.location.lon,n.location.lat))
    def way(self,w):
        t=dict(w.tags)
        if not category(t) or not names(t): return
        try:
            pts=[(n.lon,n.lat) for n in w.nodes if n.location.valid()]
            if len(pts)<2:return
            g=LineString(pts)
            self.add("way/"+str(w.id),t,g.interpolate(.5,normalized=True))
        except Exception: self.rejected["invalid_way"]+=1
    def area(self,a):
        t=dict(a.tags)
        country=t.get("boundary")=="administrative" and t.get("admin_level")=="2" and (t.get("ISO3166-1")=="MN" or t.get("ISO3166-1:alpha2")=="MN" or t.get("name:en")=="Mongolia")
        if not country and (not category(t) or not names(t)):return
        key=("way/" if a.from_way() else "relation/")+str(a.orig_id())
        try:
            g=make_valid(wkb.loads(self.factory.create_multipolygon(a),hex=True))
            if g.is_empty:return
            if country:self.country=g;return
            self.add(key,t,g.representative_point())
            if category(t)=="region":
                simple=g.simplify(.006,preserve_topology=True)
                self.bounds[key]={"type":"Feature","geometry":mapping(simple),"properties":{"sourceKey":key,"adminLevel":t.get("admin_level"),"name":names(t).get("en",names(t).get("und","")),"names":names(t),"source":"https://www.openstreetmap.org/"+key}}
        except Exception:self.rejected["invalid_area"]+=1
def main():
    p=argparse.ArgumentParser();p.add_argument("pbf");p.add_argument("output");args=p.parse_args()
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    h=Handler();h.apply_file(args.pbf,locations=True,idx="flex_mem")
    if h.country is not None:
        country=h.country.buffer(.0001)
        outside=[k for k,r in h.rows.items() if not country.covers(Point(r["lon"],r["lat"]))]
        for k in outside:h.rows.pop(k,None);h.bounds.pop(k,None)
        h.rejected["outside_country"]=len(outside)
    rows=sorted(h.rows.values(),key=lambda r:(r["category"],r["id"]))
    if len(rows)<100:raise RuntimeError("Unexpectedly small extract; refusing to publish")
    counts=Counter(r["category"] for r in rows);levels=Counter(r["adminLevel"] for r in rows if r["category"]=="region")
    with open(args.pbf,"rb") as f: digest=hashlib.file_digest(f,"sha256").hexdigest()
    meta={"generatedAt":datetime.now(timezone.utc).isoformat(),"source":"https://download.geofabrik.de/asia/mongolia.html","license":"ODbL-1.0","attribution":"© OpenStreetMap contributors","sha256":digest,"counts":dict(counts),"adminLevels":dict(levels),"boundaryCounts":dict(Counter(v["properties"]["adminLevel"] for v in h.bounds.values())),"countryPolygonApplied":h.country is not None,"rejected":dict(h.rejected),"review":"Automated geometry/schema checks only; locations, translations, access and completeness require human review."}
    for filename,value in (("catalog.json",{"meta":meta,"places":rows}),("boundaries.geojson",{"type":"FeatureCollection","features":list(h.bounds.values())}),("report.json",meta)):
        (out/filename).write_text(json.dumps(value,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    print(json.dumps(meta,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
