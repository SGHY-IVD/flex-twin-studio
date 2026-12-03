"""Machine the short-end fitted caddy bridge; positions are assembled glTF millimetres."""
import sys
import subprocess
import tempfile
from copy import deepcopy
from pathlib import Path

import numpy as np
from scipy.spatial import Delaunay

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'heater_shaker_master'/'Sources'))
from shaker_glb import read, write, compact_binary, locate, worlds, values
from widen_indicator import replace_stream
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from lab12.caddies.deck_mount import PLATE_THICKNESS, standard_screw
from lab11.wide.geometry import Faces

FRAME='CADDY_TOP_FRAME_MESH'
RING='CADDY_DECK_COUNTERSINKS_R12'
SCREWS='CADDY_DECK_SOCKET_HEADS_R12'
OPTIONAL='CADDY_DECK_SCREW_POSX_OPTIONAL'
CUT=124.
POST_X=138.90
POST_Z=(.8,-86.8)
ENTRY=-1.55
CUT_X=[124.,126.,128.,130.,132.,134.]


def smooth(t):
    t=np.clip(t,0.,1.)
    return t*t*(3.-2.*t)


def bottom(x):
    return np.full_like(x, -PLATE_THICKNESS, dtype=float)


def arc(cx,cz,rx,rz,start,end,n=15):
    t=np.deg2rad(np.linspace(start,end,n+1))
    return np.column_stack((cx+rx*np.cos(t),cz+rz*np.sin(t)))


def stock_outline():
    # Unmachined short crossbar and retained side strips.
    rails0=[[x,-96.] for x in CUT_X]
    rails1=[[x,10.] for x in CUT_X[::-1]]
    inner0=[[x,3.8] for x in CUT_X if x<132.4]
    inner1=[[x,-89.8] for x in CUT_X[::-1] if x<132.4]
    before=np.vstack((rails0,arc(142.6,-92.6,3.4,3.4,-90,0,18)))
    after=np.vstack((arc(142.6,6.6,3.4,3.4,0,90,18),rails1,inner0,
                     arc(132.40,2.20,1.60,1.60,90,0,13),
                     arc(132.40,-88.20,1.60,1.60,0,-90,13),inner1))
    return np.vstack((before,after))


def circle(cx,cz,r,n=64):
    t=2*np.pi*np.arange(n)/n
    return np.stack((cx+r*np.cos(t),cz+r*np.sin(t)),axis=1)


def norms(path):
    delta=np.roll(path,-1,axis=0)-path
    tang=delta/np.linalg.norm(delta,axis=1)[:,None]
    normal=np.column_stack((tang[:,1],-tang[:,0]))
    tangent=normal+np.roll(normal,1,axis=0)
    return tangent/np.linalg.norm(tangent,axis=1)[:,None]


def inside(pts,loop):
    x,z=pts.T;active=np.zeros(len(pts),bool)
    for (a,b),(c,d) in zip(loop,np.roll(loop,-1,axis=0)):
        if abs(d-b)>1e-12:active^=((z>b)!=(z>d))&(x<(c-a)*(z-b)/(d-b)+a)
    return active


def face_triangles(loops):
    # Constrained rims are checked after triangulation: no cap edge may bridge
    # a bore. Split a long straight contour if unconstrained Delaunay misses it.
    rings=list(loops)
    for _ in range(12):
        pts=np.vstack(rings);tri=Delaunay(pts).simplices
        edges=set(map(tuple,np.sort(np.stack((tri,np.roll(tri,1,axis=1)),axis=2).reshape(-1,2),axis=1)))
        split=[];offset=0
        for loop in rings:
            ids=np.arange(len(loop))+offset;offset+=len(loop)
            split.append([tuple(e) not in edges for e in np.sort(np.stack((ids,np.roll(ids,-1)),axis=1),axis=1)])
        if not any(any(s) for s in split):break
        rings=[np.array([v for i,p in enumerate(r) for v in ([p,(p+r[(i+1)%len(r)])/2] if s[i] else [p])]) for r,s in zip(rings,split)]
    else:raise ValueError('Unresolved aperture perimeter')
    t=pts[tri];mid=t.mean(1);keep=inside(mid,rings[0])
    for r in rings[1:]:keep&=~inside(mid,r)
    return t[keep]


def half(poly,axis,cut):
    d=poly[:,axis]-cut
    if max(d)<=1e-8:return poly,None
    if min(d)>=-1e-8:return None,poly
    a,b=[],[]
    for i,s in enumerate(d):
        j=(i+1)%len(d)
        if s<=1e-9:a.append(poly[i])
        if s>=-1e-9:b.append(poly[i])
        if s*d[j]<0:
            q=poly[i]+(poly[j]-poly[i])*s/(s-d[j]);q[axis]=cut;a.append(q);b.append(q)
    return np.asarray(a),np.asarray(b)


class Solid:
    def __init__(self):
        self.rows=[];self.faces=[];self.cache={}
    def add(self,pos,normal=None,uv=None):
        pos=np.asarray(pos);norm=np.asarray(normal,float)
        if norm.ndim==1:norm=np.tile(norm,(len(pos),1))
        norm=norm/np.linalg.norm(norm,axis=1)[:,None]
        if uv is None:
            ax=abs(norm.mean(0)).argmax();uv=pos[:,[(ax+1)%3,(ax+2)%3]]/16.
        rows=np.column_stack((pos,norm,uv));ids=[]
        for row in rows:
            key=tuple(row.round(8))
            if key not in self.cache:self.cache[key]=len(self.rows);self.rows.append(row)
            ids.append(self.cache[key])
        for i in range(1,len(ids)-1):
            cross=np.cross(pos[i]-pos[0],pos[i+1]-pos[0])
            if np.linalg.norm(cross)<1e-9:continue
            self.faces.append([ids[0],ids[i],ids[i+1]] if cross@norm[[0,i,i+1]].sum(0)>0 else [ids[0],ids[i+1],ids[i]])
    def plane(self,paths,h,sign):
        for t in face_triangles(paths):
            cells=[t]
            if h is None:
                for x in CUT_X[1:]:
                    cells=[v for cell in cells for v in half(cell,0,x) if v is not None and len(v)>2]
            for r in cells:
                y=np.full(len(r),h) if h is not None else bottom(r[:,0])
                xyz=np.column_stack((r[:,0],y,r[:,1]))
                norm=[0,sign,0]
                self.add(xyz,norm)
    def band(self,a,ya,b,yb,na,nb,skip_cut=False):
        for i in range(len(a)):
            j=(i+1)%len(a)
            if skip_cut and max(abs(a[[i,j],0]-CUT))<.0001:continue
            q=np.array([a[i],a[j],b[j],b[i]])
            y=[ya[i],ya[j],yb[j],yb[i]]
            self.add(np.column_stack((q[:,0],y,q[:,1])),[na[i],na[j],nb[j],nb[i]])


def edge(surface,path,stations,sign=1,skip_cut=False):
    n=norms(path)*sign;last=None
    if skip_cut:
        # CUT is an artificial section through each *straight* side strip.
        # Its missing end face must not contribute a 45-degree corner normal.
        joint=abs(path[:,0]-CUT)<.0001
        n[joint,0]=0.
        n[joint,1]=np.sign(n[joint,1])
    fade=smooth((path[:,0]-CUT)/2.) if skip_cut else np.ones(len(path))
    for level,inset,ny in stations:
        xy=path-inset*fade[:,None]*n
        h=bottom(path[:,0]) if level is None else np.full(len(path),level)
        # The bottom fillet of the outer shell follows the same tapered casting.
        if isinstance(level,tuple):h=bottom(path[:,0])+level[0]*fade
        vert=ny*fade
        normal=np.column_stack((n[:,0]*np.sqrt(1-vert**2),vert,n[:,1]*np.sqrt(1-vert**2)))
        if last is not None:surface.band(last[0],last[1],xy,h,last[2],normal,skip_cut)
        last=xy,h,normal
    return last[0]


def wire(surface,xy,spec):
    last=None
    for r,y,nr,ny in spec:
        ring=circle(*xy,r)
        n=(ring-np.asarray(xy))/r
        normals=np.column_stack((nr*n[:,0],np.full(len(n),ny),nr*n[:,1]))
        ys=np.full(len(n),y)
        if last:surface.band(last[0],last[1],ring,ys,last[2],normals)
        last=(ring,ys,normals)


def bridge():
    stock=stock_outline();s=Solid()
    topcap=edge(s,stock,[(ENTRY,0,0),(-.13,0,0),(-.055,.018,.50),(-.015,.065,.866),(0.,.13,1.)],skip_cut=True)
    basecap=edge(s,stock,[(ENTRY,0.,0),((.12,),0.,0),((.05,),.02,-.5),((.018,),.067,-.87),(None,.12,-1.)],skip_cut=True)
    s.plane([topcap,*[circle(POST_X,z,2.50) for z in POST_Z]],0.,1)
    s.plane([basecap,*[circle(POST_X,z,1.61) for z in POST_Z]],None,-1)
    for z in POST_Z:
        wire(s,(POST_X,z),[(2.50,0.,-.707,.707),(2.46,-.07,-1,0),(2.46,-.27,-1,0),
                 (1.53,-1.20,-.707,.707),(1.48,-1.32,-1,0),(1.48,-5.87,-1,0),(1.61,-6.,-.707,-.707)])
    return s


def raw(doc,data,name):
    i=locate(doc,name);node=doc['nodes'][i];mesh=doc['meshes'][node['mesh']];prim,=mesh['primitives']
    a=prim['attributes'];frame=worlds(doc)[i]
    if not np.allclose(frame[:3,:3],np.eye(3)):raise ValueError(name+' requires the installed left GLB frame')
    origin=frame[:3,3]*1000.
    rows=np.column_stack([values(doc,data,a['POSITION'])*1000.+origin,
                          values(doc,data,a['NORMAL']),
                          *[values(doc,data,a[key]) for key in a if key.startswith('TEXCOORD_')]])
    return prim,origin,rows,values(doc,data,prim['indices']).reshape(-1,3)


def commit(doc,data,p,origin,rows,idx):
    rows=np.asarray(rows);tri=np.asarray(idx,dtype=np.int64).reshape(-1,3)
    # Clipped slivers occasionally collapse in the actual binary coordinates.
    # Test float32 local metre positions but measure cross-products in mm².
    stored=((rows[:,:3]-origin)/1000.).astype('<f4').astype(float)*1000.
    q=stored[tri];area=np.linalg.norm(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]),axis=1)*.5
    idx=tri[area>=1e-10].ravel()
    used,flat=np.unique(idx,return_inverse=True)
    rows=rows[used]
    a=p['attributes']
    new={'POSITION':(rows[:,:3]-origin)/1000,'NORMAL':rows[:,3:6]}
    n=6
    for key in a:
        if key.startswith('TEXCOORD_'):
            new[key]=rows[:,n:n+2];n+=2
    for key,stream in new.items():a[key]=replace_stream(doc,data,a[key],stream,'<f4')
    p['indices']=replace_stream(doc,data,p['indices'],flat.reshape(-1,1),'<u4')


def original_stock(doc,data):
    p,origin,rows,idx=raw(doc,data,FRAME)
    # The whole unpocketed casting seats on one datum. Preserve the top
    # features and deepen the straight lower skirt before milling either end.
    top_zone=-1.8
    depth=np.clip((top_zone-rows[:,1])/1.4,0,1)
    rows[:,1]-=(PLATE_THICKNESS-3.2)*depth
    active=(depth>0)&(depth<1)
    rows[active,4]/=3.
    rows[:,3:6]/=np.linalg.norm(rows[:,3:6],axis=1)[:,None]
    x=rows[idx,0]
    keep=x.max(1)<=CUT
    faces=list(idx[keep]);verts=list(rows)
    for face in idx[(x.min(1)<CUT)&~keep]:
        poly,_=half(rows[face],0,CUT)
        if poly is not None:
            start=len(verts);verts.extend(poly)
            faces.extend([start,start+j,start+j+1] for j in range(1,len(poly)-1))
    new=bridge();fresh=np.asarray(new.rows)
    local=fresh[:,:3]-origin
    # Reuse the cast frame's base-colour and physical paint projection charts.
    # In particular, phase and handedness now agree at all four retained edges.
    basis=((1,2),(2,0),(0,1))
    chart=np.argmin([np.linalg.norm(fresh[:,inds]/16-fresh[:,6:8],axis=1) for inds in basis],axis=0)
    tex0=np.zeros((len(fresh),2));tex1=np.zeros_like(tex0)
    for axis,inds in enumerate(basis):
        mask=chart==axis
        tex1[mask]=local[mask][:,inds]/16.
        if axis==1:tex0[mask]=local[mask][:,[0,2]]/32.+[0.,1.]
        else:tex0[mask]=local[mask][:,[2 if axis==0 else 0,1]]*[1/32.,-1/32.]+[0.,1.]
    fresh=np.column_stack((fresh[:,:6],tex0,tex1))
    faces.extend(np.asarray(new.faces)+len(verts));verts.extend(fresh)
    commit(doc,data,p,origin,verts,faces)


def keep_outside_mounts(rows, indices):
    # Remove the old seats and just enough adjacent cast stock for the splice.
    keep=[]
    for face in indices:
        tri=rows[face]
        if (tri[:,2].max()<=-53. or tri[:,2].min()>=-33.
                or (tri[:,0].min()>=-99. and tri[:,0].max()<=128.)):
            keep.append(tri)
            continue
        below,rest=half(tri,2,-53.)
        if below is not None:keep.append(below)
        if rest is None:continue
        middle,above=half(rest,2,-33.)
        if above is not None:keep.append(above)
        if middle is None:continue
        _,right=half(middle,0,-99.)
        if right is not None:
            inside,_=half(right,0,128.)
            if inside is not None:keep.append(inside)
    return keep


def frame_rows(t,origin):
    axis=abs(t[:,3:6].mean(0)).argmax()
    local=t[:,:3]-origin
    tex1=local[:,((1,2),(2,0),(0,1))[axis]]/16.
    if axis==1:tex0=local[:,[0,2]]/32.+[0.,1.]
    else:tex0=local[:,[2 if axis==0 else 0,1]]*[1/32.,-1/32.]+[0.,1.]
    return np.column_stack((t,tex0,tex1))


def fit_mounts(doc,data):
    p,origin,rows,idx=raw(doc,data,FRAME)
    ring,ring_origin,_,_=raw(doc,data,RING)
    polys=keep_outside_mounts(rows,idx)
    liner=[]
    with tempfile.TemporaryDirectory() as tmp:
        output=Path(tmp)/'saddles.npz'
        subprocess.run(['blender','-b','-t','1','--python-exit-code','2','-P',
                        str(Path(__file__).with_name('machine_saddles.py')),'--',str(output)],
                       check=True,stdout=subprocess.DEVNULL)
        with np.load(output) as inserts:
            for name,sign,center in [('negative',-1,-107.),('positive',1,140.)]:
                for t in inserts[name]:
                    # Keep the old independent seat node as the actual left bore wall.
                    bore=(sign<0 and np.max(abs(np.hypot(t[:,0],t[:,2])-3.))<1e-5
                          and np.ptp(t[:,1])>.9)
                    t=t.copy()
                    if sign<0:
                        t=t[::-1].copy()
                        t[:,[0,3]]*=-1
                    t[:,0]+=center
                    t[:,2]-=43.
                    if bore:
                        liner.append(np.column_stack((t,(t[:,[0,2]]-ring_origin[[0,2]])/16.)))
                    else:polys.append(frame_rows(t,origin))
    def store_polygons(primitive,offset,cells):
        vertices=[];triangles=[]
        for poly in cells:
            start=len(vertices);vertices.extend(poly)
            triangles.extend((start,start+i,start+i+1) for i in range(1,len(poly)-1))
        # Preserve exact vertex attributes including the two independent paint UVs.
        vertices,inv=np.unique(np.asarray(vertices).round(8),axis=0,return_inverse=True)
        commit(doc,data,primitive,offset,vertices,inv[np.asarray(triangles)])
    store_polygons(p,origin,polys)
    store_polygons(ring,ring_origin,liner)


def set_deck_screw(doc,data,primitive,origin,x):
    bolt=Faces()
    standard_screw(bolt,x,-43.)
    rows=np.asarray(bolt.vertices)
    rows[:,:3]*=1000.
    commit(doc,data,primitive,origin,rows,bolt.indices)


def apply(doc,data):
    if any(n.get('name')==OPTIONAL for n in doc['nodes']):return doc,data
    data=bytearray(data)
    original_stock(doc,data)
    fit_mounts(doc,data)
    p,origin,_,_=raw(doc,data,SCREWS)
    template=deepcopy(p)
    set_deck_screw(doc,data,p,origin,-107.)
    set_deck_screw(doc,data,template,np.zeros(3),140.)
    parent=locate(doc,'CADDY');doc['nodes'][parent].setdefault('children',[]).append(len(doc['nodes']))
    doc['nodes'].append({'name':OPTIONAL,'mesh':len(doc['meshes']),'extras':{'fdt_role':'removable_deck_screw','showOnBareCaddy':False}})
    doc['meshes'].append({'name':OPTIONAL,'primitives':[template]})
    doc['buffers'][0]['byteLength']=len(data)
    return doc,data


if __name__=='__main__':
    import argparse
    cli=argparse.ArgumentParser(description=__doc__);cli.add_argument('input',type=Path);cli.add_argument('out',type=Path)
    args=cli.parse_args();d,b=apply(*read(args.input));write(args.out,*compact_binary(d,b))
