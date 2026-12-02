"""Finish the removable extension-mount gripper in native glTF metres."""
import math
from collections import defaultdict
import numpy as np

from lab10.enclosure.geometry import accessor, read


ASSET = 'R03/robot/flex_gripper'
HOSTS = {'R05/device/flex', 'room'}
# Native June model measurements in millimetres, after the GRIPPER_FLEX_MESH translation.
FRONT = 32.026
REAR = 0.026
SCREWS = ((62.0, 21.2), (-56.0, 21.2))  # (height, fore-aft); fitted against the two front screw callouts.
SLEEVES = ((61.0, 22.8), (-55.5, 22.8))  # Reconstruction of the opposed locating interface.
PROJECTING_ENDS = ((49.0, 22.8), (-42.7, 22.8))
CONTACT = (-6.7, 22.8)


def oval(y,z,ry,rz,n=20):
    return np.array([(y+ry*math.cos(2*math.pi*i/n),z+rz*math.sin(2*math.pi*i/n)) for i in range(n)])


def rounded_box(y,z,height,width,r):
    shape=[]
    for dy,dz,phase in [(1,1,0),(-1,1,90),(-1,-1,180),(1,-1,270)]:
        for angle in np.linspace(phase,phase+90,4):
            angle=math.radians(angle)
            shape.append((y+dy*(height/2-r)+r*math.cos(angle),z+dz*(width/2-r)+r*math.sin(angle)))
    return np.array(shape)


def shrink(ring,factor):
    center=ring.mean(axis=0)
    return center+(ring-center)*factor


def cross2(edge,point):
    return edge[0]*point[1]-edge[1]*point[0]


def partition(polygon, origin, edge, projection):
    inside=[];outside=[]
    for a,b in zip(polygon,polygon[1:]+polygon[:1]):
        da=cross2(edge,a[projection]-origin)
        db=cross2(edge,b[projection]-origin)
        (inside if da>=0 else outside).append(a)
        if da*db<0:
            cut=a+(b-a)*(da/(da-db));inside.append(cut);outside.append(cut)
        elif da==0:outside.append(a)
    return inside,outside


def clip_apertures(doc,data,primitive,offset,holes):
    """Open only the existing outer paint sheet, interpolating every original attribute."""
    attrs=primitive['attributes'];keys=list(attrs)
    if keys[0]!='POSITION':raise ValueError('Unexpected position layout on gripper')
    cols=[read(doc,data,attrs[k]) for k in keys]
    vertices=np.column_stack(cols)
    faces=read(doc,data,primitive['indices']).reshape(-1,3)
    xyz=vertices[faces,:3]*1000+offset
    retain=np.ones(len(faces),bool)
    fragments=[]
    projection=np.array([1,2])
    pre=[]
    for name,side,ring in holes:
        r=(ring-offset[projection])/1000
        pre.append((name,side,r,r.min(axis=0),r.max(axis=0)))
    punched=set()
    for i,tri in enumerate(xyz):
        face=FRONT if tri[:,0].min()>FRONT-.8 else REAR if tri[:,0].max()<REAR+.8 else None
        if face is None:continue
        allverts=vertices[faces[i]].astype(float)
        low=allverts[:,projection].min(axis=0);high=allverts[:,projection].max(axis=0)
        parts=[list(allverts)];changed=False
        for name,side,ring,lo,hi in pre:
            if (side>0)!=(face==FRONT) or np.any(high<lo) or np.any(low>hi):continue
            nextparts=[]
            for part in parts:
                remaining=part;outer=[]
                for r,s in zip(ring,np.roll(ring,-1,axis=0)):
                    remaining,off=partition(remaining,r,s-r,projection)
                    if len(off)>=3:outer.append(off)
                    if len(remaining)<3:break
                if len(remaining)>=3:
                    nextparts.extend(outer);changed=True;punched.add(name)
                else:nextparts.append(part)
            parts=nextparts
        if changed:
            retain[i]=False
            for part in parts:
                for p in range(1,len(part)-1):
                    a,b,c=part[0],part[p],part[p+1]
                    if np.linalg.norm(np.cross(b[:3]-a[:3],c[:3]-a[:3]))>1e-13:
                        fragments.append([a,b,c])
    expected={k for k,_,_ in holes}
    if punched!=expected:raise ValueError(f'Gripper CAD apertures not found: {expected-punched}')
    arr=np.concatenate(fragments)
    full=np.vstack((vertices,arr))
    ids=np.r_[faces[retain].ravel(),np.arange(len(vertices),len(full))]
    col=0
    for key,array in zip(keys,cols):
        size=array.shape[1];values=full[:,col:col+size]
        if key=='NORMAL':
            values=values/np.maximum(np.linalg.norm(values,axis=1,keepdims=True),1e-10)
        attrs[key]=accessor(doc,data,values)
        col+=size
    primitive['indices']=accessor(doc,data,ids,True)


class Finish:
    def __init__(self,offset):
        self.offset=offset
        self.groups=defaultdict(list)

    def face(self,material,points,want):
        points=np.array(points)
        for i in range(1,len(points)-1):
            tri=points[[0,i,i+1]].copy()
            normal=np.cross(tri[1]-tri[0],tri[2]-tri[0])
            length=np.linalg.norm(normal)
            if length<1e-8:continue
            normal/=length
            if np.dot(normal,want)<0:
                tri=tri[[0,2,1]];normal=-normal
            self.groups[material].extend((tuple((p-self.offset)/1000),tuple(normal)) for p in tri)

    def join(self,mat,a,x,b,y,side,wall=False,exterior=False):
        center=(a.mean(axis=0)+b.mean(axis=0))/2
        for i in range(len(a)):
            j=(i+1)%len(a)
            desired=[0,*(center-(a[i]+a[j])/2)] if wall else [side,0,0]
            if exterior:desired=-np.array(desired)
            self.face(mat,[(x,*a[i]),(x,*a[j]),(y,*b[j]),(y,*b[i])],desired)

    def floor(self,mat,ring,x,side):
        self.face(mat,[(x,*r) for r in ring],[side,0,0])

    def append(self,doc,data,mesh,materials):
        for name,values in self.groups.items():
            unique=list(dict.fromkeys(values));indices={v:i for i,v in enumerate(unique)}
            mesh['primitives'].append({'attributes':{'POSITION':accessor(doc,data,[v[0] for v in unique]),
                                                       'NORMAL':accessor(doc,data,[v[1] for v in unique])},
                                       'indices':accessor(doc,data,[indices[v] for v in values],True),
                                       'material':materials[name]})


def material(doc,name,base,metal,rough):
    idx=len(doc['materials'])
    doc['materials'].append({'name':'R11_GRIPPER_'+name,'pbrMetallicRoughness':{
        'baseColorFactor':[*base,1], 'metallicFactor':metal,'roughnessFactor':rough}})
    return idx


def socket(fin,ring,x,side,depth,metal,lining):
    inner=shrink(ring,.84)
    fin.join(metal,ring,x,inner,x-.42*side,side)
    fin.join(lining,inner,x-.42*side,inner,x-depth*side,side,wall=True)
    return inner,x-depth*side


def make_hardware(fin):
    holes=[]
    for i,(cy,cz) in enumerate(SCREWS):
        ring=oval(cy,cz,3.45,3.45,24);holes.append((f'front screw {i}',1,ring))
        inner,low=socket(fin,ring,FRONT,1,1.45,'lip','dark')
        # A captive head in the counterbore; the hex key is 2.5 mm across flats.
        head=shrink(ring,.70);fin.floor('dark',inner,low,1)
        hexagon=oval(cy,cz,1.443,1.443,6)
        # Subdivide the hex perimeter so the outer head can stay round.
        hex24=np.array([p+(q-p)*(s/4) for p,q in zip(hexagon,np.roll(hexagon,-1,axis=0)) for s in range(4)])
        fin.join('screw',head,low+.38,hex24,low+.38,1)
        fin.join('dark',hex24,low+.38,shrink(hex24,.88),low-.1,1,wall=True)
        fin.floor('dark',shrink(hex24,.88),low-.1,1)
    # The side product image resolves the slim black carrier and its two overhanging metal ends.
    # Two documented receiver bores seat in this interface; their hidden transverse positions are fitted.
    plate=rounded_box(-12.6,22.8,153,11.8,2.0)
    face=REAR-1.8
    fin.join('backplate',plate,REAR+.04,plate,face,-1,wall=True,exterior=True)
    fin.join('backplate',plate,face,shrink(plate,.99),face-.12,-1)
    face-=.12
    bores=[]
    for i,(cy,cz) in enumerate(SLEEVES):
        ring=oval(cy,cz,3.15,3.15,24);bores.append(ring);holes.append((f'rear sleeve {i}',-1,ring))
        inner,low=socket(fin,ring,face,-1,4.2,'sleeve','dark')
        fin.floor('dark',inner,low,-1)
    panels=[list(shrink(plate,.99))]
    for bore in bores:
        result=[]
        for poly in panels:
            remain=poly;outside=[]
            for r,s in zip(bore,np.roll(bore,-1,axis=0)):
                remain,part=partition(remain,r,s-r,np.array([0,1]))
                if len(part)>=3:outside.append(part)
                if len(remain)<3:break
            result.extend(outside if len(remain)>=3 else [poly])
        panels=result
    for poly in panels:
        fin.floor('backplate',poly,face,-1)
    for cy,cz in PROJECTING_ENDS:
        rim=oval(cy,cz,3.05,3.05,20);stem=shrink(rim,.87);tip=shrink(rim,.48)
        fin.join('sleeve',rim,face,stem,face-.52,-1)
        fin.join('screw',stem,face-.52,stem,REAR-11.9,-1,wall=True,exterior=True)
        fin.join('screw',stem,REAR-11.9,tip,REAR-14.7,-1)
        fin.floor('screw',tip,REAR-14.7,-1)
    # Ten gold rows and one broader dark silhouette can be separated in the side view.
    # The front-back photo does not resolve the number of columns or electrical pinout.
    for i in range(11):
        is_contact=i!=1
        cy=CONTACT[0]+(5-i)*1.92
        radius=.40 if is_contact else .72
        rim=oval(cy,CONTACT[1],radius,radius,8)
        tip=shrink(rim,.68)
        mat='contact' if is_contact else 'dark'
        fin.join(mat,rim,face,rim,REAR-5.45,-1,wall=True,exterior=True)
        fin.join(mat,rim,REAR-5.45,tip,REAR-5.70,-1)
        fin.floor(mat,tip,REAR-5.70,-1)
    # The horizontal and vertical hairlines in the front photograph bound the lower cover.
    for tag,cy,cz,h,w in [('long',-45.72,81.05,1.3,101.2),('return',-69.8,29.95,47.8,1.15)]:
        ring=rounded_box(cy,cz,h,w,min(h,w)/2-.05);holes.append(('cover seam '+tag,1,ring))
        inner,low=socket(fin,ring,FRONT,1,.48,'seam','seam')
        fin.floor('seam',inner,low,1)
    return holes


def inspect_geometry(doc,binary,node,primitive):
    pos=read(doc,binary,primitive['attributes']['POSITION'])*1000+np.array(node['translation'])*1000
    return pos,read(doc,binary,primitive['indices']).reshape(-1,3)


def accent_pocket(doc,data,mesh,node,paint,materials):
    pos,faces=inspect_geometry(doc,data,node,paint)
    tri=pos[faces]
    # The original June mesh includes the curved pin recess and machined pin. Only the
    # recessed walls/floor are refinished; the nearby outside face stays painted.
    inside=(tri[:,:,0].min(axis=1)>26.5)&(tri[:,:,0].min(axis=1)<31.1)
    for col,lo,hi in ((1,-85,-68),(2,50,99)):
        inside&=(tri[:,:,col].min(axis=1)>lo)&(tri[:,:,col].max(axis=1)<hi)
    if not inside.any():raise ValueError('No recessed pin storage facets')
    if np.any(~inside):
        paint['indices']=accessor(doc,data,faces[~inside].ravel(),True)
    mesh['primitives'].append({**paint,'indices':accessor(doc,data,faces[inside].ravel(),True),'material':materials['pocket']})


def finish_jaw(doc,data,jaw,side,materials):
    """Low-profile circular retainers on the existing moving fingers; the calibrated pad stays clear."""
    active=side=='NEG'
    outside,inside=(115.08,106.08) if active else (35.08,44.08)
    outward=1 if active else -1
    fin=Finish(np.array(jaw['translation'])*1000)
    def ring_on_z(height,plane,sign,radius):
        center=16.026
        loop=oval(center,height,radius,radius,16)
        middle=shrink(loop,.74);socket=shrink(loop,.40)
        def points(ring,depth):return np.array([(x,y,plane+depth*sign) for x,y in ring])
        for a,da,b,db,mat in [(loop,.045,middle,.24,'jaw-metal'),(middle,.24,socket,.20,'jaw-metal'),
                               (socket,.20,shrink(socket,.82),.06,'dark')]:
            left=points(a,da);right=points(b,db)
            for i in range(len(left)):
                j=(i+1)%len(left)
                fin.face(mat,[left[i],left[j],right[j],right[i]],[0,0,sign])
        fin.face('dark',points(shrink(socket,.82),.065),[0,0,sign])
    ring_on_z(-170.6,outside,outward,2.10)
    ring_on_z(-145.5,inside,-outward,1.6)
    fin.append(doc,data,doc['meshes'][jaw['mesh']],materials)


def apply(doc,binary,asset_id):
    if asset_id not in HOSTS and asset_id!=ASSET:return doc,binary
    nodes=doc['nodes']
    roots=[n for n in nodes if n.get('extras',{}).get('fdt_visual_model_key')=='robot/flex_gripper']
    if len(roots)!=1:raise ValueError(f'Expected exactly one operating gripper in {asset_id}, found {len(roots)}')
    root=roots[0]
    if root.get('extras',{}).get('fdt_r11_gripper_surface'):return doc,binary
    children={};pending=list(root.get('children',[]))
    while pending:
        n=nodes[pending.pop()]
        children[n.get('extras',{}).get('fdt_source_node_name',n['name'])]=n
        pending.extend(n.get('children',[]))
    body=children['GRIPPER_FLEX_MESH']
    mesh=doc['meshes'][body['mesh']]
    if len(mesh['primitives'])!=3:raise ValueError('Unexpected original gripper body mesh')
    data=bytearray(binary)
    recipes={
        'lip':((.44,.46,.45),.58,.35), 'screw':((.49,.51,.50),.76,.32),
        'sleeve':((.20,.22,.22),.66,.40), 'dark':((.022,.026,.026),.14,.52),
        'contact':((.45,.30,.096),.63,.33), 'seam':((.072,.078,.077),.10,.57),
        'backplate':((.045,.047,.046),.28,.49),
        'pocket':((.27,.28,.27),.39,.39), 'pin':((.65,.67,.66),.86,.26),
        'paddle':((.030,.034,.034),0,.76), 'jaw-metal':((.072,.078,.076),.62,.44)
    }
    materials={k:material(doc,k.upper(),*v) for k,v in recipes.items()}
    paint=mesh['primitives'][0]
    mesh['primitives'][2]['material']=materials['pin']
    offset=np.array(body['translation'])*1000
    fin=Finish(offset)
    holes=make_hardware(fin)
    clip_apertures(doc,data,paint,offset,holes)
    accent_pocket(doc,data,mesh,body,paint,materials)
    fin.append(doc,data,mesh,materials)
    for side in ('NEG','POS'):
        jaw=children['JAW_'+side+'_Y_MESH']
        p=doc['meshes'][jaw['mesh']]['primitives']
        contact=[x for x in p if 'BLACK_POLYMER' in doc['materials'][x['material']]['name']]
        if len(contact)!=1:raise ValueError('Expected exactly one replaceable paddle contact strip per jaw')
        contact[0]['material']=materials['paddle']
        finish_jaw(doc,data,jaw,side,materials)
    root['extras']['fdt_r11_gripper_surface']={'front':'native +X','mount':'native -X',
        'mountEvidence':'rear pin holes documented; spacing and central mate are fitted representations',
        'frontScrewCentersYZmm':SCREWS,'rearSleeveCentersYZmm':SLEEVES,
        'projectingEndsYZmm':PROJECTING_ENDS,'sideVisibleRows':11,'contactRegionYZmm':CONTACT,'pin':'existing recessed housing and metal pin, dedicated finishes',
        'pad':'original contact geometry follows each of the two jaw nodes'}
    doc['buffers'][0]['byteLength']=len(data)
    return doc,bytes(data)
