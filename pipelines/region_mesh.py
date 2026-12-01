"""Export a real DEM-derived, satellite-textured landscape GLB, not a monument scan.
Coordinates are locally scaled Web Mercator; vertical heights in metres.
No AI reconstruction or synthetic building geometry."""
import argparse, io, json, math, struct, hashlib
from pathlib import Path
import numpy as np
from PIL import Image
R=20037508.342789244
def pad4(b,pad=b"\0"):return b+pad*((-len(b))%4)
def glb(root):
    info=json.loads((root/"report.json").read_text())
    tiles=[Path(x["path"]).parts[-4:] for x in info["files"] if "/terrain/" in x["path"]]
    z=max(int(t[1]) for t in tiles);chosen=[(int(t[2]),int(Path(t[3]).stem)) for t in tiles if int(t[1])==z]
    x0=min(x for x,y in chosen);x1=max(x for x,y in chosen);y0=min(y for x,y in chosen);y1=max(y for x,y in chosen)
    w=(x1-x0+1)*256;h=(y1-y0+1)*256
    if len(chosen)!=(x1-x0+1)*(y1-y0+1) or w*h>8_000_000:raise RuntimeError("Incomplete/excessive mesh atlas")
    dem=Image.new("RGB",(w,h));rgb=Image.new("RGB",(w,h))
    for x,y in chosen:
        for kind,target in (("terrain",dem),("imagery",rgb)):
            with Image.open(root/kind/str(z)/str(x)/(str(y)+".png")) as im:target.paste(im.convert("RGB"),((x-x0)*256,(y-y0)*256))
    # Sample elevation as floating point, not interpolated encoded RGB channels.
    d=np.asarray(dem,dtype=np.float32);heights=d[:,:,0]*256+d[:,:,1]+d[:,:,2]/256-32768
    n=129;ys=np.linspace(0,h-1,n);xs=np.linspace(0,w-1,n)
    samples=np.array([[heights[round(y),round(x)] for x in xs] for y in ys],dtype=np.float32)
    span=2*R/2**z;center_y=R-(y0+y1+1)/2*span;lat=math.atan(math.sinh(center_y/R*math.pi));factor=math.cos(lat)
    width=(x1-x0+1)*span*factor;height=(y1-y0+1)*span*factor;base=float(np.min(samples))
    positions=np.array([[(i/(n-1)-.5)*width,float(samples[j,i])-base,(j/(n-1)-.5)*height] for j in range(n) for i in range(n)],dtype="<f4")
    uv=np.array([[i/(n-1),j/(n-1)] for j in range(n) for i in range(n)],dtype="<f4")
    indices=[]
    for j in range(n-1):
        for i in range(n-1):
            a=j*n+i;b=a+1;c=a+n;d=c+1;indices.extend([a,c,b,b,c,d])
    idx=np.array(indices,dtype="<u4");rgb.thumbnail((2048,2048),Image.Resampling.LANCZOS);jpeg=io.BytesIO();rgb.save(jpeg,format="JPEG",quality=90,subsampling=0)
    payload=bytearray();views=[]
    for data,target in ((positions.tobytes(),34962),(uv.tobytes(),34962),(idx.tobytes(),34963),(jpeg.getvalue(),None)):
        v={"buffer":0,"byteOffset":len(payload),"byteLength":len(data)}
        if target:v["target"]=target
        views.append(v);payload.extend(pad4(data))
    doc={"asset":{"version":"2.0","generator":"Mongolia3D real DEM mesh","extras":{"classification":"DEM-derived landscape; not a building/heritage scan","source":info["terrain"],"imagery":info["imagery"],"verticalDatumBaseMetres":base}},"buffers":[{"byteLength":len(payload)}],"bufferViews":views,"accessors":[{"bufferView":0,"componentType":5126,"count":len(positions),"type":"VEC3","min":positions.min(axis=0).tolist(),"max":positions.max(axis=0).tolist()},{"bufferView":1,"componentType":5126,"count":len(uv),"type":"VEC2"},{"bufferView":2,"componentType":5125,"count":len(idx),"type":"SCALAR"}],"images":[{"bufferView":3,"mimeType":"image/jpeg"}],"textures":[{"source":0}],"materials":[{"pbrMetallicRoughness":{"baseColorTexture":{"index":0},"metallicFactor":0,"roughnessFactor":1},"extensions":{"KHR_materials_unlit":{}},"doubleSided":True}],"extensionsUsed":["KHR_materials_unlit"],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"TEXCOORD_0":1},"indices":2,"material":0}]}],"nodes":[{"mesh":0}],"scenes":[{"nodes":[0]}],"scene":0}
    js=pad4(json.dumps(doc,separators=(",",":")).encode(),b" ");bin=bytes(payload);data=struct.pack("<4sII",b"glTF",2,12+8+len(js)+8+len(bin))+struct.pack("<I4s",len(js),b"JSON")+js+struct.pack("<I4s",len(bin),b"BIN\0")+bin
    path=root/"landscape.glb";path.write_bytes(data)
    record={"kind":"dem-landscape","notMonumentScan":True,"file":path.name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"vertices":len(positions),"triangles":len(idx)//3,"widthMetres":width,"heightMetres":height,"elevationRangeMetres":[base,float(np.max(samples))],"source":info["terrain"],"imagery":info["imagery"]}
    (root/"landscape-report.json").write_text(json.dumps(record,indent=2));print(json.dumps(record,indent=2))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("directory");a=p.parse_args();glb(Path(a.directory))
