"""Independent AI-assisted procedural heritage visualization.
Based on documented exterior characteristics, NOT a scan or survey. No borrowed mesh/photo textures.
All dimensions except explicitly referenced facts are approximate; no interior reconstruction."""
import json, math, hashlib, random
from pathlib import Path
import numpy as np
import trimesh as tm
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals

OUT=Path("public/heritage-reconstructions")
PI=math.pi
COLORS={
 "stone":("#908c80",0,.94),"plaster":("#dfd6bf",0,.92),"red":("#873b2b",0,.82),
 "wood":("#57342b",0,.9),"green":("#40695c",0,.64),"green2":("#547e6e",0,.64),
 "gold":("#c29a41",.55,.44),"blue":("#284a64",0,.75),"ochre":("#b4773e",0,.85),
 "roofred":("#9c6645",0,.78),"roofgold":("#bba054",0,.62),"dark":("#26312c",0,.9),
 "ground":("#9d997d",0,1),"grass":("#888c67",0,1),"silver":("#aeb7bc",.75,.32),
 "granite":("#8e887b",0,.95),"engrave":("#59574e",0,.96),"pale":("#c5c5b6",0,.93)}
def rgb(h):return [int(h[i:i+2],16) for i in (1,3,5)]+[255]
MATS={k:PBRMaterial(name=k,baseColorFactor=rgb(v[0]),metallicFactor=v[1],roughnessFactor=v[2]) for k,v in COLORS.items()}
class Model:
    def __init__(self):self.parts={}
    def add(self,m,mat):
        if len(m.faces):self.parts.setdefault(mat,[]).append(m)
    def box(self,p,d,mat):
        m=tm.creation.box(extents=d);m.apply_translation(p);self.add(m,mat)
    def ell(self,p,r,mat,sub=2):
        m=tm.creation.icosphere(subdivisions=sub);m.apply_scale(r);m.apply_translation(p);self.add(m,mat)
    def rod(self,a,b,r,mat,r2=None,n=12):
        a,b=np.array(a,float),np.array(b,float);v=b-a;h=np.linalg.norm(v)
        if h<1e-6:return
        if r2 is None:r2=r
        angles=np.arange(n)*2*PI/n
        verts=np.vstack([np.c_[r*np.cos(angles),r*np.sin(angles),np.full(n,-h/2)],np.c_[r2*np.cos(angles),r2*np.sin(angles),np.full(n,h/2)],[[0,0,-h/2],[0,0,h/2]]])
        faces=[]
        for i in range(n):
            j=(i+1)%n;faces.extend([[i,j,n+j],[i,n+j,n+i],[2*n,j,i],[2*n+1,n+i,n+j]])
        m=tm.Trimesh(verts,faces,process=False);m.apply_transform(tm.geometry.align_vectors([0,0,1],v/h));m.apply_translation((a+b)/2);self.add(m,mat)
    def lathe(self,x,z,levels,mat,n=32):
        # Y is up; rings at (height,radius)
        verts=[[x+r*math.cos(i*2*PI/n),y,z+r*math.sin(i*2*PI/n)] for y,r in levels for i in range(n)]
        faces=[]
        for l in range(len(levels)-1):
            for i in range(n):
                j=(i+1)%n;a=l*n+i;b=l*n+j;c=(l+1)*n+i;d=(l+1)*n+j;faces.extend([[a,c,b],[b,c,d]])
        verts.extend([[x,levels[0][0],z],[x,levels[-1][0],z]])
        for i in range(n):
            j=(i+1)%n;faces.append([len(verts)-2,i,j]);faces.append([len(verts)-1,(len(levels)-1)*n+j,(len(levels)-1)*n+i])
        self.add(tm.Trimesh(verts,faces,process=False),mat)
    def line(self,points,r,mat,n=8):
        for a,b in zip(points,points[1:]):self.rod(a,b,r,mat,n=n)
    def save(self,path,meta):
        scene=tm.Scene()
        for name,parts in self.parts.items():
            m=tm.util.concatenate(parts)
            m.visual=TextureVisuals(material=MATS[name])
            scene.add_geometry(m,node_name=name,geom_name=name)
        scene.metadata.update(meta)
        data=scene.export(file_type="glb",include_normals=True);path.write_bytes(data)
        loaded=tm.load(path,force="scene")
        vertices=sum(len(m.vertices) for m in loaded.geometry.values());faces=sum(len(m.faces) for m in loaded.geometry.values())
        if vertices<1000 or faces<2000 or not np.isfinite(loaded.bounds).all():raise ValueError("Invalid or empty geometry")
        return {"vertices":vertices,"triangles":faces,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"boundsMetresApprox":loaded.bounds.tolist()}

def roof(m,x,y,z,w,d,h,mat, ridge=.44):
    # Curved hip roof: concentric rectangular rings with upturned corners; tile ribs are original geometry.
    steps=9;N=18;verts=[];faces=[]
    def coord(t,u,side):
        a=w/2*(1-t*(1-ridge));b=d/2*(1-t*.985)
        c=.25*h*(abs(u)**7)*(1-t)**2
        level=y+h*(.35*t+.65*t*t)+c
        if side==0:return (x+u*a,level,z-b)
        if side==1:return (x+a,level,z+u*b)
        if side==2:return (x-u*a,level,z+b)
        return (x-a,level,z-u*b)
    for side in range(4):
        start=len(verts)
        for j in range(steps+1):
            for i in range(N+1):verts.append(coord(j/steps,i/N*2-1,side))
        for j in range(steps):
            for i in range(N):
                a=start+j*(N+1)+i;b=a+1;c=a+N+1;d0=c+1;faces.extend([[a,b,c],[b,d0,c]])
        # tile ribs, eave fascia and rafters
        ribs=max(14,int((w if side in [0,2] else d)*3.1))
        for k in range(ribs+1):
            u=2*k/ribs-1
            pts=[tuple(np.array(coord(t,u,side))+[0,.035,0]) for t in np.linspace(0,1,8)]
            m.line(pts,.028 if w<15 else .043,mat if k%4 else ("green2" if mat=="green" else mat),n=6)
        pts=[coord(0,i/N*2-1,side) for i in range(N+1)]
        m.line(pts,.095,"gold" if mat=="roofgold" else "wood")
    mesh=tm.Trimesh(verts,faces,process=False);mesh.fix_normals();m.add(mesh,mat)
    m.rod((x-w*ridge/2,y+h+.02,z),(x+w*ridge/2,y+h+.02,z),.12,mat)
    for sign in [-1,1]:
        a=(x+sign*w*ridge/2,y+h,z);b=(a[0]+sign*.22,y+h+.32,z)
        m.rod(a,b,.12,"gold",r2=.055);m.ell(b,(.1,.16,.1),"gold",1)
    m.lathe(x,z,[(y+h,.19),(y+h+.17,.13),(y+h+.32,.08),(y+h+.43,0.01)],"gold",12)

def lattice(m,x,y,z,w,h):
    m.box((x,y,z),(w,h,.13),"wood")
    m.box((x,y,z+.08),(w*.91,h*.88,.06),"dark")
    for i in range(1,6):m.box((x-w*.45+i*w*.9/6,y,z+.13),(.035,h*.88,.045),"green2")
    for i in range(1,5):m.box((x,y-h*.44+i*h*.88/5,z+.14),(w*.91,.035,.04),"green2")
    for p in [-1,1]:m.box((x+p*w/2,y,z+.15),(.075,h+.08,.09),"gold")
    for p in [-1,1]:m.box((x,y+p*h/2,z+.15),(w+.08,.075,.09),"gold")

def stairs(m,x,y,z,w,rise,depth):
    for i in range(6):
        h=rise*(i+1)/6;dd=depth*(6-i)/6
        m.box((x,y+h/2,z-(depth-dd)/2),(w,h,dd),"stone")

def temple(m,x,z,w,d,h,roofmat="green",wall="plaster",tier=2,base=.55):
    # entrance faces +Z. Not an exact building plan.
    m.box((x,base/2,z),(w+1.1,base,d+1.1),"stone")
    stairs(m,x,0,z+d/2+1.05,w*.29,base,1.6)
    m.box((x,base+h/2,z),(w*.91,h,d*.79),wall)
    front=z+d*.41;back=z-d*.4
    # pillars, plinth bands and lintels
    for a in np.linspace(-w*.43,w*.43,7):
        for zz in (front,back):
            m.rod((x+a,base,zz),(x+a,base+h,zz),w*.018,"red",n=12)
            m.lathe(x+a,zz,[(base,w*.025),(base+.12,w*.025),(base+.19,w*.018)],"stone",12)
            m.box((x+a,base+h-.17,zz),(w*.062,.31,.42),"green2")
            m.box((x+a,base+h-.4,zz),(w*.042,.18,.3),"blue")
    for s in [-1,1]:
        m.box((x,base+h-.23,z+s*d*.4),(w,.34,.32),"red")
        m.box((x,base+h-.04,z+s*d*.42),(w+.3,.13,.4),"gold")
        m.box((x,base+.18,z+s*d*.399),(w,.21,.16),"red")
        for i in range(13):
            xx=x-w*.45+i*w*.9/12
            m.box((xx,base+h-.5,z+s*d*.422),(w*.06,.16,.16),"blue")
            m.ell((xx,base+h-.5,z+s*d*.43),(w*.016,.065,.09),"gold",1)
    # recessed door & window lattice
    for s in [-1,1]:
        for j in [1,2]:lattice(m,x+s*j*w*.166,base+h*.53,front+.035,w*.13,h*.46)
    m.box((x,base+h*.39,front+.04),(w*.17,h*.74,.16),"wood")
    m.box((x,base+h*.39,front+.135),(w*.12,h*.69,.05),"dark")
    for s in [-1,1]:
        m.box((x+s*w*.085,base+h*.39,front+.2),(.12,h*.76,.12),"red")
        m.box((x+s*w*.05,base+h*.35,front+.21),(.08,.2,.06),"gold")
    for i in range(23):
        xx=x-w*.47+i*w*.94/22
        m.box((xx,base+h-.04,front+.14),(.11,.24,.39),"wood")
    roof(m,x,base+h+.09,z,w*1.13,d*1.14,h*.49,roofmat)
    if tier>=2:
        yy=base+h+h*.45
        m.box((x,yy+h*.22,z),(w*.61,h*.44,d*.49),wall)
        for i in range(5):lattice(m,x+(i-2)*w*.105,yy+h*.22,z+d*.25,w*.09,h*.26)
        m.box((x,yy+h*.43,z),(w*.66,.2,d*.54),"red")
        roof(m,x,yy+h*.45,z,w*.76,d*.72,h*.42,roofmat,.5)
        if tier>=3:
            yy+=h*.8;m.box((x,yy+h*.18,z),(w*.27,h*.36,d*.27),"wood")
            roof(m,x,yy+h*.36,z,w*.39,d*.42,h*.3,roofmat,.45)

def stupa(m,x,z,h):
    for i in range(3):
        s=h*(.65-.11*i);m.box((x,h*.055*(i+.5),z),(s,h*.055,s),"plaster")
    m.lathe(x,z,[(h*.165,h*.27),(h*.25,h*.31),(h*.42,h*.28),(h*.53,h*.19),(h*.57,h*.13)],"plaster")
    m.lathe(x,z,[(h*.57,h*.16),(h*.64,h*.16),(h*.65,h*.115),(h*.95,h*.03),(h*.98,h*.06),(h,.01)],"gold",24)
    for i in range(9):
        y=h*(.65+.03*i);r=h*(.12-.009*i);m.lathe(x,z,[(y,r),(y+.018*h,r)],"gold",20)

def floor(m,w,d):
    m.box((0,-.18,0),(w,.36,d),"ground")
    m.box((0,.012,d*.23),(w*.13,.024,d*.48),"stone")
    # bounded grass strips, original paving texture through geometry
    for x in [-w*.36,w*.36]:m.box((x,.018,0),(w*.17,.035,d*.85),"grass")
    for z in np.arange(-d*.02,d*.47,.95):m.box((0,.028,float(z)),(w*.125,.02,.025),"pale")

def erdene():
    m=Model();floor(m,63,42)
    # three surviving halls in side-by-side composition, central width based on documented floor dimensions (approx.)
    temple(m,0,-4,14.86,11.35,4.4,"green","plaster",2)
    temple(m,-18,-4,10.5,9.5,3.8,"green","plaster",2)
    temple(m,18,-4,10.5,9.5,3.8,"green","plaster",2)
    for x in [-9,9]:stupa(m,x,9,3.8)
    # Representative short enclosure segment, not full monastery perimeter
    for x in [-29,29]:
        m.box((x,1.0,0),(.6,2,35),"plaster")
        for z in np.linspace(-16,16,9):stupa(m,x,float(z),2.0)
    return m
def amar():
    m=Model();floor(m,47,51)
    temple(m,0,-8,23,17,6,"roofred","red",2,1.7)
    # ornamental gold dharma wheel on the front terrace; schematic, not sacred icon replica
    center=(0,8.65,2.0)
    for i in range(24):
        t=i*2*PI/24;t2=(i+1)*2*PI/24
        a=(.75*math.cos(t),center[1]+.75*math.sin(t),center[2]);b=(.75*math.cos(t2),center[1]+.75*math.sin(t2),center[2])
        m.rod(a,b,.055,"gold")
        if i%3==0:m.rod(center,a,.045,"gold")
    m.rod((0,7.4,2.0),(0,8.65,2.0),.12,"gold")
    for x in [-14,14]:temple(m,x,10,6.5,5,2.8,"roofred","red",1,.45)
    m.box((0,.6,-22),(44,1.2,.45),"plaster")
    return m
def choijin():
    m=Model();floor(m,36,36)
    temple(m,0,-3,16,11,4.8,"roofgold","ochre",3,.8)
    for x in [-10.5,10.5]:temple(m,x,-3,5.4,7.5,3.25,"green","ochre",1,.65)
    for x in [-12,12]:
        m.box((x,1.0,10),(10,2,.55),"red")
        roof(m,x,2.03,10,10.5,1.2,.52,"green",.9)
    temple(m,0,12,5.6,3.0,2.8,"green","red",1,.35)
    return m

def deer():
    m=Model();floor(m,8,8)
    rng=random.Random(67)
    # Generic typological model of a carved deer stone, not any individual archaeological find.
    verts=[];faces=[];n=12
    for y,s in [(0,.85),(.22,1),(1.2,.94),(2.3,.92),(3.0,.75),(3.13,.46)]:
        for i in range(n):
            a=2*PI*i/n;r=1+rng.uniform(-.075,.075)
            verts.append([.56*s*r*math.cos(a),y+rng.uniform(-.025,.025),.28*s*r*math.sin(a)])
    for j in range(5):
        for i in range(n):
            a=j*n+i;b=j*n+(i+1)%n;c=a+n;d=b+n;faces.extend([[a,b,c],[b,d,c]])
    faces += [[0,i+1,i] for i in range(1,n-1)]+[[5*n,5*n+i,5*n+i+1] for i in range(1,n-1)]
    m.add(tm.Trimesh(verts,faces,process=False),"granite")
    # Original stylized motifs raised slightly above the surface for educational legibility.
    for y in [.57,1.25,1.93]:
        z=.25;pts=[(-.32,y-.12,z),(-.13,y+.12,z),(.04,y+.12,z),(.23,y+.35,z),(.32,y+.42,z)]
        m.line(pts,.018,"engrave")
        m.line([(-.14,y+.12,z),(-.28,y+.42,z),(-.17,y+.51,z),(-.32,y+.63,z)],.014,"engrave")
        m.line([(.04,y+.12,z),(.16,y-.13,z),(.29,y-.22,z)],.014,"engrave")
        m.line([(.23,y+.35,z),(.16,y+.52,z),(.04,y+.55,z)],.014,"engrave")
    m.lathe(0,0,[(2.68,.47),(2.71,.47)],"engrave",24)
    for i in range(16):
        a=2*PI*i/16;m.ell((2.6*math.cos(a),.11,2.6*math.sin(a)),(.4,.22,.31),"stone",1)
    return m

def statue():
    m=Model();floor(m,64,64)
    m.lathe(0,0,[(0,19),(.45,19),(.8,17.8),(9.0,17.8),(9.5,18.5),(10,18.5)],"pale",72)
    for i in range(36):
        a=2*PI*i/36;x=18*math.cos(a);z=18*math.sin(a)
        m.rod((x,.6,z),(x,9.1,z),.48,"plaster",n=16)
        m.lathe(x,z,[(.5,.74),(.9,.74),(1.15,.49)],"stone",16)
        m.lathe(x,z,[(8.75,.48),(9.0,.74),(9.25,.74)],"stone",16)
    # Educational sculptural approximation, not a reproduction of the actual sculptor's mesh.
    # Horse facing +Z.
    m.ell((0,23,0),(3.4,4.4,7.1),"silver",4)
    m.ell((0,25,4.6),(2.7,4.2,3.1),"silver",3)
    m.rod((0,25,3),(0,31,7),2.65,"silver",r2=1.8,n=32)
    m.ell((0,31.5,8),(1.8,2.25,3.0),"silver",3)
    m.ell((0,30.6,10),(1.35,1.25,1.8),"silver",3)
    for x in [-.86,.86]:
        m.rod((x,32.7,7.2),(x*.95,35,6.95),.48,"silver",r2=.08,n=16)
        m.ell((x*1.67,31.8,8.55),(.15,.22,.31),"dark",2)
    for x in [-2.25,2.25]:
        for z in [-4.2,4.1]:
            knee=(x*.88,16.5,z+(.85 if z<0 else -.2));hoof=(x*.9,10.65,z+(.7 if z<0 else .2))
            m.rod((x,22,z),knee,1.07,"silver",r2=.67,n=24)
            m.ell(knee,(.75,.92,.83),"silver",2)
            m.rod(knee,hoof,.66,"silver",r2=.46,n=20);m.ell(hoof,(.74,.51,.95),"silver",2)
    m.line([(0,23,-6),(0,20,-8),(0,15,-9),(0,12,-8.3)],.8,"silver",16)
    m.ell((0,27.2,-.8),(3.3,.72,3.0),"silver",3)
    # Rider: draped torso, separated arms and legs, head and broad hat; no claimed portrait fidelity.
    m.ell((0,33.0,-1),(2.35,5.0,1.85),"silver",4)
    m.ell((0,38.7,-.8),(1.35,1.75,1.32),"silver",3)
    m.lathe(0,-.8,[(39.2,1.7),(39.6,1.9),(40.1,1.15),(41,0.12)],"silver",32)
    for x in [-2.0,2.0]:
        m.rod((x*.7,30.5,-.6),(x*1.35,26,-.1),1.1,"silver",r2=.8,n=20)
        m.rod((x*1.35,26,-.1),(x*1.5,22.7,1.0),.8,"silver",r2=.57,n=20)
        m.rod((x*.76,35.4,-1),(x*1.35,32.2,.2),.85,"silver",r2=.66,n=20)
        m.rod((x*1.35,32.2,.2),(x*.67,31.4,3.1),.66,"silver",r2=.38,n=20)
    m.line([(-1.4,31.4,3.1),(-1,30,6),(0,30,9),(1,30,6),(1.4,31.4,3.1)],.12,"dark")
    return m

# labels in all supported app languages, generated as human-readable display names.
RECORDS=[
 ("erdene-zuu","Erdene Zuu — Three Temples","Эрдэнэ Зуу — Гурван Зуу",erdene,["https://rubinmuseum.org/projecthimalayanart/essays/erdeni-juu-monastery/","https://www.mdpi.com/2077-1444/15/7/843","https://commons.wikimedia.org/wiki/File:Eastern_Zuu_Temple_01.jpg"],"Three laterally arranged halls, green tiled eaves, white/red wall bands; representative courtyard and stupas. Approximate layout; central temple documented floor dimensions used as reference only."),
 ("amarbayasgalant","Amarbayasgalant — Main hall","Амарбаясгалант — Гол дуган",amar,["https://whc.unesco.org/en/tentativelists/5947","https://www.fgstranslation.org/EBA/searchDisplay.php?entryNum=20043000","https://www.discovermongolia.mn/about-mongolia/destinations/gobi-desert-mongolia/amarbayasgalant-monastery"],"Main hall with two levels, reddish tiles, axial approach, portico and original schematic ornament. Surrounding halls are representative."),
 ("choijin-lama","Choijin Lama — Temple exterior","Чойжин ламын сүм — Гадна төрх",choijin,["https://templemuseum.mn/en/templemuseum?page=musein-tuuh","https://www.wmf.org/monuments/choijin-lama-temple","https://www.discovermongolia.mn/about-mongolia/destinations/ulaanbaatar-capital-city/choijin-lam-monastery"],"Golden/green curved roof, ochre walls, portico and representative gate. Exterior only; precise floor plan and ornament not surveyed."),
 ("deer-stone","Deer stone — typological model","Буган чулуу — Жишиг модель",deer,["https://whc.unesco.org/en/list/1621/","https://mci.si.edu/mongolian-deer-stones"],"Generic typological model inspired by Bronze Age carved monoliths; invented motif arrangement, not a copy of a particular monument or location."),
 ("chinggis","Chinggis Khan — stylized statue study","Чингис хааны хөшөө — Тойм модель",statue,["https://www.guinnessworldrecords.com/world-records/118997-largest-equestrian-statue"],"Stylized horse and rider on circular 36-column pedestal; not an exact sculpture replica or measured model. Contemporary sculpture rights require independent review before public/commercial use.")
]
def main():
    OUT.mkdir(parents=True,exist_ok=True);records=[]
    for k,en,mn,fn,refs,notes in RECORDS:
        model=fn();path=OUT/(k+".glb")
        meta={"classification":"ai-assisted-procedural-reconstruction","notScan":True,"name":en,"sources":refs,"uncertainty":notes}
        stats=model.save(path,meta)
        record={"id":k,"names":{"en":en,"mn":mn},"url":"/heritage-reconstructions/"+path.name,"kind":"glb","classification":"ai-assisted-procedural-reconstruction","notScan":True,"accuracy":"illustrative-not-surveyed","source":refs[0],"sources":refs,"notes":notes,"attribution":"Mongolia3D independent AI-assisted geometry","license":"Original generated geometry; third-party heritage or design rights not cleared","publicReviewRequired":True,"defaultHidden":k=="chinggis",**stats}
        records.append(record);print(k,stats,flush=True)
    (OUT/"manifest.json").write_text(json.dumps({"version":1,"classification":"ai-assisted-procedural-reconstruction","notOriginalScans":True,"records":records},ensure_ascii=False,indent=2),encoding="utf-8")
if __name__=="__main__":main()
