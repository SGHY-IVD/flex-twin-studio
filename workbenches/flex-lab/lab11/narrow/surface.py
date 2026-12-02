"""Build the fixed narrow Flex housings in their documented nozzle/mount frame.

Measurements in this authoring file are millimetres, converted once on glTF export.
The existing animated ejectors, nozzles, attachments and authored anchors are retained.
"""
from collections import defaultdict
import functools
import json
import math
from pathlib import Path
import struct

HERE = Path(__file__).resolve().parent
ASSETS = {"R03/robot/flex_pipette_single":1, "R03/robot/flex_pipette_8ch":8}
# Official p1000 bbox offsets (mount origin), and bottom of the front shell fitted to the product view.
BODIES = {1:(-38.,11.5,64.,-177.6), 8:(-38.5,11.5,95.,-244.7)}
TOP = 115.35  # Bare nozzle -259.15 + 374.5 mm nominal catalog instrument height.
TAU = math.tau


def unit(v):
    length=math.sqrt(sum(x*x for x in v))
    return [x/length for x in v]


def srgb(code):
    def linear(v):
        v=v/255
        return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
    return [linear(int(code[i:i+2],16)) for i in (0,2,4)]+[1]


class Geometry:
    """Batch fixed triangles by material while retaining separate feature nodes."""
    def __init__(self):
        self.parts=defaultdict(lambda:[[],[]])

    def face(self,key,points,normal):
        """The intended material normal both fixes winding and remains stable on inset bevels."""
        if len(points)<3: return
        p,q,r=points[:3]
        a=[q[i]-p[i] for i in range(3)];b=[r[i]-p[i] for i in range(3)]
        cross=[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
        if sum(c*v for c,v in zip(cross,normal))<0: points=list(reversed(points))
        verts,ns=self.parts[key]
        for i in range(1,len(points)-1):
            verts.extend((points[0],points[i],points[i+1]))
            ns.extend([unit(normal)]*3)


def rect(g,k,axis,plane,a,b,c,d,sign):
    axes={0:(2,1),1:(0,2),2:(0,1)}[axis]
    pts=[]
    for u,v in ((a,c),(b,c),(b,d),(a,d)):
        p=[0.,0.,0.];p[axis]=plane;p[axes[0]]=u;p[axes[1]]=v;pts.append(p)
    n=[0.,0.,0.];n[axis]=sign
    g.face(k,pts,n)


def shell_cheek(g,x0,x1,y0,y1,z0,z1,radius):
    # A rolled silver edge follows the dark top/front/bottom. End panels are parallel to YZ.
    outline=[]
    for cy,cz,start in ((y0+radius,z0+radius,180),(y1-radius,z0+radius,270),
                        (y1-radius,z1-radius,0),(y0+radius,z1-radius,90)):
        for i in range(6):
            ang=math.radians(start+i*18)
            outline.append((cy+radius*math.cos(ang),cz+radius*math.sin(ang)))
    for x,s in ((x0,-1),(x1,1)):
        g.face("silver",[(x,y,z) for y,z in outline],(s,0,0))
    for (y,z),(yy,zz) in zip(outline,outline[1:]+outline[:1]):
        g.face("silver",[(x0,y,z),(x1,y,z),(x1,yy,zz),(x0,yy,zz)],(0,zz-z,y-yy))


def ring_cell(g,bounds,center,profile,z,sign,face_mat):
    """Cut a true circular aperture in an XY cell. Profile is (radius, depth, surface of next band)."""
    xa,xb,ya,yb=bounds;cx,cy=center
    angles={round(i*TAU/32,9) for i in range(32)}
    angles.update(round(math.atan2(y-cy,x-cx)%TAU,9) for x,y in ((xa,ya),(xb,ya),(xb,yb),(xa,yb)))
    angles=sorted(angles);outer=[]
    for angle in angles:
        a,b=math.cos(angle),math.sin(angle)
        tx=(xb-cx)/a if a>1e-8 else (xa-cx)/a if a< -1e-8 else float("inf")
        ty=(yb-cy)/b if b>1e-8 else (ya-cy)/b if b< -1e-8 else float("inf")
        t=min(tx,ty);outer.append((cx+a*t,cy+b*t,z))
    rings=[[(cx+r*math.cos(a),cy+r*math.sin(a),z-sign*depth) for a in angles] for r,depth,_ in profile]
    for i,angle in enumerate(angles):
        j=(i+1)%len(angles)
        g.face(face_mat,[outer[i],outer[j],rings[0][j],rings[0][i]],(0,0,sign))
        mid=angle+((angles[j]-angle)%TAU)*.5
        for n in range(len(rings)-1):
            r0,d0,mat=profile[n];r1,d1,_=profile[n+1]
            norm=(-(d1-d0)*math.cos(mid),-(d1-d0)*math.sin(mid),sign*(r0-r1))
            g.face(mat,[rings[n][i],rings[n][j],rings[n+1][j],rings[n+1][i]],norm)
    return rings[-1]


def fastener(g,bounds,cx,cy,z):
    # Graphite countersink, bright collar, flush head; central hex drive is a recess.
    rim=ring_cell(g,bounds,(cx,cy),[(2.75,0,"edge"),(2.26,.37,"socket"),
                 (2.26,.93,"socket")],z,1,"graphite")
    g.face("socket",rim,(0,0,1))
    head_z=z-.60
    # The reference shows metal surrounded by a narrow black moat.
    for i in range(30):
        angles=(i*TAU/30,(i+1)*TAU/30)
        outer=[(cx+1.96*math.cos(a),cy+1.96*math.sin(a),head_z-.17) for a in angles]
        middle=[(cx+1.71*math.cos(a),cy+1.71*math.sin(a),head_z) for a in angles]
        def hex_radius(a):
            return .80/math.cos((a%(TAU/6))-TAU/12)
        inner=[(cx+hex_radius(a)*math.cos(a),cy+hex_radius(a)*math.sin(a),head_z) for a in angles]
        well=[(x,y,zz-.30) for x,y,zz in inner]
        mid=sum(angles)*.5
        g.face("steel",[outer[0],outer[1],middle[1],middle[0]],(math.cos(mid),math.sin(mid),1.6))
        g.face("steel",[middle[0],middle[1],inner[1],inner[0]],(0,0,1))
        g.face("socket",[inner[0],inner[1],well[1],well[0]],(-math.cos(mid),-math.sin(mid),0))
        g.face("socket",[well[0],well[1],(cx,cy,head_z-.30)],(0,0,1))


def grille(g,xa,xb,z0,z1,y,channels):
    span=(xb-xa)*.63;cx=(xa+xb)/2
    left,right=cx-span/2,cx+span/2
    near,far=z0+5.0,z1-6.7
    rect(g,"graphite",1,y,xa,left,z0,z1,1);rect(g,"graphite",1,y,right,xb,z0,z1,1)
    rect(g,"graphite",1,y,left,right,z0,near,1);rect(g,"graphite",1,y,left,right,far,z1,1)
    count=11 if channels==1 else 15
    pitch=(far-near)/count
    for i in range(count):
        a=near+i*pitch;b=a+pitch*.61
        rect(g,"graphite",1,y,left,right,a,b,1)
        rect(g,"edge",2,b,left,right,y-1.12,y,1)
        rect(g,"edge",2,a,left,right,y-1.12,y,-1)
    rect(g,"socket",1,y-1.15,left,right,near,far,1)
    rect(g,"edge",0,left,near,far,y-1.15,y,1)
    rect(g,"edge",0,right,near,far,y-1.15,y,-1)


def rear_face(g,xa,xb,ya,yb,z):
    # The 8-channel retail rear photograph resolves this as a continuous silver plane.
    # Register against the photographed screw pair. The lower guide hole sits below
    # the lower fastener, rather than on a symmetric 2x2 drilling grid.
    sx,gx=-32.,-1.2
    a,b=-29.5,-18.7
    for x0,x1,cx,ys,style in ((xa,a,sx,(-85.4,1.5),"bolt"),(b,xb,gx,(-105.,-.2),"pin")):
        mid=sum(ys)/2
        for low,up,cy in ((ya,mid,ys[0]),(mid,yb,ys[1])):
            shape=([(3.70,0,"steelDark"),(3.03,.57,"socket"),(3.03,3.95,"socket")]
                   if style=="pin" else [(2.25,0,"steelDark"),(1.82,.30,"socket"),(1.82,.74,"socket")])
            lip=ring_cell(g,(x0,x1,low,up),(cx,cy),shape,z,-1,"silver")
            g.face("socket",lip,(0,0,-1))
            if style=="bolt":
                for n in range(18):
                    angle=n*TAU/18;other=(n+1)*TAU/18
                    p=lambda r,t,dd:(cx+r*math.cos(t),cy+r*math.sin(t),z+dd)
                    g.face("steel",[p(1.65,angle,.40),p(1.65,other,.40),
                                    p(.68,other,.43),p(.68,angle,.43)],(0,0,-1))
    cx,cy=-24.3,-36.7
    left,right=cx-3.23,cx+3.23
    bottom,top=cy-12.9,cy+12.9
    for lo,hi in ((ya,bottom),(top,yb)):rect(g,"silver",2,z,a,b,lo,hi,-1)
    rect(g,"silver",2,z,a,left,bottom,top,-1);rect(g,"silver",2,z,right,b,bottom,top,-1)
    # Actual inset walls, contact black carrier, and visible contact striping.
    recess=z+1.69
    for x,s in ((left,1),(right,-1)):rect(g,"steelDark",0,x,z,recess,bottom,top,s)
    for y,s in ((bottom,1),(top,-1)):rect(g,"steelDark",1,y,left,right,z,recess,s)
    rect(g,"socket",2,recess,left,right,bottom,top,-1)
    for i in range(11):
        y=bottom+2.05+i*2.08
        g.face("contact",[(left+.99,y,recess-.4),(right-.97,y,recess-.4),
                           (right-.97,y+.68,recess-.7),(left+.99,y+.68,recess-.7)],(0,-.2,-1))
    # The oblong metal insert around the connector is almost flush, with thin
    # score lines that continue into round ends above and below the dark well.
    pts=[]
    for yy,start in ((bottom-4.7,180),(top+4.7,0)):
        for i in range(13):
            ang=math.radians(start+i*15)
            pts.append((cx+3.68*math.cos(ang),yy+3.68*math.sin(ang)))
    for p,q in zip(pts,pts[1:]+pts[:1]):
        dx=q[0]-p[0];dy=q[1]-p[1];l=math.hypot(dx,dy)
        vx=-dy/l*.065;vy=dx/l*.065
        g.face("steelDark",[(p[0]+vx,p[1]+vy,z-.034),(q[0]+vx,q[1]+vy,z-.034),
                            (q[0]-vx,q[1]-vy,z-.034),(p[0]-vx,p[1]-vy,z-.034)],(0,0,-1))

def build_housing(channels):
    xl,xr,d,y0=BODIES[channels]
    x0,x1=xl+1.65,xr-1.65;top=TOP
    g=Geometry()
    shell_cheek(g,xl,x0,y0,top,0.,d,1.8);shell_cheek(g,x1,xr,y0,top,0.,d,1.8)
    z=d-.25
    fastener(g,(x0,x1,-42.,top-.85),-32.,1.5,z)
    fastener(g,(x0,x1,y0+4.1,-42.),-32.,-85.4,z)
    # Distinct lower moulding joins below the nameplate; straight edges carry the reflection.
    rect(g,"edge",2,z-.21,x0,x1,y0+3.65,y0+4.1,1)
    rect(g,"graphite",2,z,x0,x1,y0+.85,y0+3.65,1)
    g.face("graphite",[(x0,top-.85,z),(x1,top-.85,z),(x1,top,z-.85),(x0,top,z-.85)],(0,1,1))
    g.face("graphite",[(x0,y0+.85,z),(x1,y0+.85,z),(x1,y0,z-.85),(x0,y0,z-.85)],(0,-1,1))
    grille(g,x0,x1,.42,z-.85,top,channels)
    rect(g,"graphite",1,y0,x0,x1,.42,z-.85,-1)
    rear_face(g,x0,x1,y0,top,.42)
    return g


class Writer:
    def __init__(self,doc,binary,offset):
        self.doc=doc;self.binary=bytearray(binary);self.offset=offset
        self.materials={}
        images=doc.setdefault("images",[]);textures=doc.setdefault("textures",[])
        images.append({"name":"R11_NARROW_SATIN_GRAIN","mimeType":"image/png",
                       "bufferView":self.view((HERE/"satin-normal.png").read_bytes())})
        samplers=doc.setdefault("samplers",[]);samplers.append({"wrapS":10497,"wrapT":10497,"minFilter":9987,"magFilter":9729})
        textures.append({"source":len(images)-1,"sampler":len(samplers)-1})
        normal=len(textures)-1
        finish={"silver":("D0D2D2",.42,.22),"graphite":("222323",.39,.025),
                "edge":("373A3A",.44,.08),"register":("323638",.48,.14),
                "socket":("191C1E",.64,.012),"steel":("BCC0C1",.29,.86),
                "steelDark":("777F81",.34,.65),"contact":("937C4F",.42,.42),
                "mark":("413F40",.46,.035)}
        for k,(code,r,m) in finish.items():
            mat={"name":"R11_NARROW_"+k.upper(),"pbrMetallicRoughness":{
                     "baseColorFactor":srgb(code),"roughnessFactor":r,"metallicFactor":m}}
            if k in ("silver","graphite"):
                mat["normalTexture"]={"index":normal,"scale":.24 if k=="silver" else .12}
            self.materials[k]=self.material(mat)

    def material(self,mat):
        mats=self.doc["materials"];mats.append(mat);return len(mats)-1

    def view(self,data,target=None):
        buf=self.binary;buf.extend(bytes(-len(buf)%4));v={"buffer":0,"byteOffset":len(buf),"byteLength":len(data)}
        if target:v["target"]=target
        self.doc["bufferViews"].append(v);buf.extend(data);return len(self.doc["bufferViews"])-1

    def accessor(self,rows):
        dims=len(rows[0]);packed=bytearray()
        for row in rows:packed.extend(struct.pack("<"+"f"*dims,*row))
        a={"type":"VEC"+str(dims),"componentType":5126,"count":len(rows),
           "bufferView":self.view(packed,34962),"min":list(map(min,zip(*rows))),"max":list(map(max,zip(*rows)))}
        self.doc["accessors"].append(a);return len(self.doc["accessors"])-1

    def pos(self,coords):
        return [[p[i]*.001-self.offset[i] for i in range(3)] for p in coords]

    def mesh(self,g,name):
        prims=[]
        for mat,(verts,normals) in g.parts.items():
            # Share vertices within each flat or smoothly sampled surface, retaining
            # split normals on edges, recessed profiles and the per-face UV projections.
            unique={};points=[];directions=[];indices=[]
            for point,normal in zip(verts,normals):
                pair=(tuple(point),tuple(normal))
                if pair not in unique:
                    unique[pair]=len(points);points.append(point);directions.append(normal)
                indices.append(unique[pair])
            attrs={"POSITION":self.accessor(self.pos(points)),"NORMAL":self.accessor(directions)}
            if mat in ("silver","graphite"):
                uvs=[]
                for p,n in zip(points,directions):
                    axis=max(range(3),key=lambda i:abs(n[i]))
                    a,b={0:(2,1),1:(0,2),2:(0,1)}[axis]
                    uvs.append((p[a]/9.6,p[b]/9.6))
                attrs["TEXCOORD_0"]=self.accessor(uvs)
            packed=struct.pack("<"+"H"*len(indices),*indices)
            self.doc["accessors"].append({"bufferView":self.view(packed,34963),"componentType":5123,
                "count":len(indices),"type":"SCALAR","min":[0],"max":[len(points)-1]})
            prims.append({"attributes":attrs,"indices":len(self.doc["accessors"])-1,"material":self.materials[mat]})
        return self.prims(prims,name)

    def prims(self,primitives,name):
        self.doc["meshes"].append({"name":name,"primitives":primitives});return len(self.doc["meshes"])-1

    def node(self,parent,name,mesh):
        nodes=self.doc["nodes"]
        for i in nodes[parent].get("children",[]):
            if nodes[i]["name"]==name:
                nodes[i]["mesh"]=mesh;return i
        i=len(nodes);nodes[parent].setdefault("children",[]).append(i);nodes.append({"name":name,"mesh":mesh});return i

    def identity(self,channels,visual):
        xl,xr,d,_=BODIES[channels];cx=(xl+xr)/2;z=d-.19
        # Separate UV geometry keeps the three lines legible without a body-size texture.
        png=(HERE/f"label-{channels}.png").read_bytes();image={"name":f"R11_{channels}CH_NAMEPLATE","mimeType":"image/png",
                                                             "bufferView":self.view(png)}
        images=self.doc.setdefault("images",[]);images.append(image)
        textures=self.doc.setdefault("textures",[]);textures.append({"source":len(images)-1})
        mat=self.material({"name":image["name"],"pbrMetallicRoughness":{"baseColorTexture":{"index":len(textures)-1},
                           "metallicFactor":.025,"roughnessFactor":.401}})
        y=-143.0;w=31.;h=30.6
        p=[(cx-w/2,y+h/2,z),(cx-w/2,y-h/2,z),(cx+w/2,y-h/2,z),(cx+w/2,y+h/2,z)]
        uv=[(0,0),(0,1),(1,1),(1,0)];seq=(0,1,2,0,2,3)
        attrs={"POSITION":self.accessor(self.pos([p[i] for i in seq])),"NORMAL":self.accessor([(0,0,1)]*6),
               "TEXCOORD_0":self.accessor([uv[i] for i in seq])}
        name="R10_EIGHT_CHANNEL_FRONT_LEGEND" if channels==8 else "R11_SINGLE_CHANNEL_FRONT_LEGEND"
        self.node(visual,name,self.prims([{"material":mat,"attributes":attrs}],name))
        # Generic model-label print on the back. The rough position comes from the
        # retail specimen. No donor serial or machine-readable identifier is reproduced.
        tag=(HERE/"rear-label.png").read_bytes()
        images.append({"name":"R11_REAR_ID_FIELD","mimeType":"image/png","bufferView":self.view(tag)})
        textures.append({"source":len(images)-1})
        tagmat=self.material({"name":"R11_REAR_ID_FIELD","pbrMetallicRoughness":{
                  "baseColorTexture":{"index":len(textures)-1},"metallicFactor":.04,"roughnessFactor":.6}})
        tx,ty=-15.7,(-142.0 if channels==8 else -127.0);tw,th=15.4,29.0
        corners=[(tx+tw/2,ty+th/2,.385),(tx+tw/2,ty-th/2,.385),
                 (tx-tw/2,ty-th/2,.385),(tx-tw/2,ty+th/2,.385)]
        tagattrs={"POSITION":self.accessor(self.pos([corners[i] for i in seq])),
                  "TEXCOORD_0":self.accessor([uv[i] for i in seq]),"NORMAL":self.accessor([(0,0,-1)]*6)}
        self.node(visual,"R11_REAR_ID_FIELD",self.prims([{"material":tagmat,"attributes":tagattrs}],"R11_REAR_ID_FIELD"))
        # Use the studio's previously authored open-ring/drop outlines.
        g=Geometry()
        for tri in brand():
            g.face("mark",[(cx+x*14.1,58.9+y*14.1,z) for x,y in tri],(0,0,1))
        name="R10_EIGHT_CHANNEL_BRAND_MARK" if channels==8 else "R11_SINGLE_CHANNEL_BRAND_MARK"
        self.node(visual,name,self.mesh(g,name))


@functools.lru_cache(maxsize=1)
def brand():
    return json.loads((HERE/"brand-shape.json").read_text())


def apply(doc,binary,asset_id):
    channels=ASSETS.get(asset_id)
    if not channels:return doc,binary
    data=doc.setdefault("asset",{}).setdefault("extras",{})
    if data.get("narrowHousingRevision")=="R11":return doc,binary
    key="PIPETTE_SINGLE_CHANNEL_MESH" if channels==1 else "PIPETTE_EIGHT_CHANNEL_MESH"
    owner=next(i for i,n in enumerate(doc["nodes"]) if n.get("name")==key)
    node=doc["nodes"][owner];writer=Writer(doc,binary,node["translation"])
    mesh=doc["meshes"][node["mesh"]]
    remove={"flex_light_coat","flex_black_coat"}
    keep=[p for p in mesh["primitives"] if doc["materials"][p["material"]].get("extras",{}).get("material_key") not in remove]
    if len(mesh["primitives"])-len(keep)!=2:raise ValueError(f"Unexpected enclosure material groups for {key}")
    mesh["primitives"]=keep
    housing=writer.mesh(build_housing(channels),"R11_NARROW_FIXED_HOUSING")
    writer.node(owner,"R11_NARROW_FIXED_HOUSING",housing)
    writer.identity(channels,owner)
    doc["buffers"][0]["byteLength"]=len(writer.binary)
    data["narrowHousingRevision"]="R11"
    return doc,bytes(writer.binary)
