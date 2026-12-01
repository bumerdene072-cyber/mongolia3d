"""Stream OSM tourism POIs into a reviewable JSONL file; no automatic publication."""
import argparse, json
import osmium
class Handler(osmium.SimpleHandler):
    def __init__(self, out):
        super().__init__()
        self.out = out
    def node(self, n):
        tags = dict(n.tags)
        if not n.location.valid() or not (tags.get("tourism") or tags.get("historic") or tags.get("natural") in {"peak","waterfall","spring"}):
            return
        names = {l: tags["name:"+l] for l in ("en","ru","zh","ko","ja","kk","de","tr","mn") if "name:"+l in tags}
        if tags.get("name"):
            names.setdefault("und",tags["name"])
        if not names:
            return
        self.out.write(json.dumps({"source_key":"node/"+str(n.id),"lon":n.location.lon,"lat":n.location.lat,"names":names,"tags":tags,"source":"https://www.openstreetmap.org/node/"+str(n.id),"license":"ODbL-1.0","status":"draft"},ensure_ascii=False)+"\n")
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("pbf")
    parser.add_argument("output")
    args=parser.parse_args()
    with open(args.output,"w",encoding="utf-8") as out:
        Handler(out).apply_file(args.pbf)
