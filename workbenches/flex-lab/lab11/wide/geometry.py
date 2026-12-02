"""Small indexed mesh edits that keep CAD attributes and tool-node identities."""
import math
import numpy as np


def values(doc,data,index):
    a=doc['accessors'][index];v=doc['bufferViews'][a['bufferView']]
    dt=np.dtype({5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']])
    width={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]
    return np.ndarray((a['count'],width),dtype=dt,buffer=data,
                      offset=v.get('byteOffset',0)+a.get('byteOffset',0),
                      strides=(v.get('byteStride',dt.itemsize*width),dt.itemsize)).copy()


def accessor(doc,data,vals,indices=False):
    vals=np.asarray(vals,dtype='<u2' if indices and np.max(vals)<65536 else '<u4' if indices else '<f4')
    width=vals.shape[1] if vals.ndim>1 else 1
    data.extend(bytes(-len(data)%4))
    doc['bufferViews'].append({'buffer':0,'byteOffset':len(data),'byteLength':vals.nbytes,
                               'target':34963 if indices else 34962})
    data.extend(vals.tobytes())
    doc['accessors'].append({'bufferView':len(doc['bufferViews'])-1,'componentType':
        (5123 if vals.dtype.itemsize==2 else 5125) if indices else 5126,
        'type':'SCALAR' if width==1 else 'VEC'+str(width),'count':len(vals),
        'min':vals.reshape(-1,width).min(0).tolist(),'max':vals.reshape(-1,width).max(0).tolist()})
    return len(doc['accessors'])-1


def circle(x,y,r,n=24):
    return [(x+r*math.cos(2*math.pi*i/n),y+r*math.sin(2*math.pi*i/n)) for i in range(n)]


def clip(poly,a,b):
    inside,outside=[],[]
    ux,uy=b[0]-a[0],b[1]-a[1]
    for i,pt in enumerate(poly):
        q=poly[(i+1)%len(poly)]
        dp=ux*(pt[1]-a[1])-uy*(pt[0]-a[0])
        dq=ux*(q[1]-a[1])-uy*(q[0]-a[0])
        (inside if dp>=0 else outside).append(pt)
        if dp*dq<0:
            cross=pt+(q-pt)*(dp/(dp-dq));inside.append(cross);outside.append(cross)
        elif dp==0:
            outside.append(pt)
    return inside,outside


def holes(doc,data,p,sites,zmin=-1,zmax=1,cutouts=()):
    cols={k:values(doc,data,i) for k,i in p['attributes'].items()}
    if tuple(cols)[0]!='POSITION':
        raise ValueError('Unsupported vertex attribute order in wide-pipette CAD')
    orig=np.column_stack(list(cols.values()))
    ixs=values(doc,data,p['indices']).reshape(-1,3)
    new_tris=[];points=[];cache={}
    def push(point):
        v=tuple(np.asarray(point,dtype=np.float32))
        if v not in cache:
            cache[v]=len(orig)+len(points);points.append(v)
        return cache[v]
    perimeters=[circle(x,y,r) for x,y,r in sites]+list(cutouts)
    boundaries=[]
    for ring in perimeters:
        xy=np.asarray(ring)
        boundaries.append((*xy.min(0),*xy.max(0),ring))
    for tri in ixs:
        verts=orig[tri].astype(float)
        x0,y0,z0=verts[:,:3].min(0);x1,y1,z1=verts[:,:3].max(0)
        if z0<zmin or z1>zmax:
            new_tris.append(tri);continue
        pending=[verts];touched=False
        for left,low,right,high,ring in boundaries:
            if x1<=left or x0>=right or y1<=low or y0>=high:continue
            remaining=[]
            for polygon in pending:
                inner=list(polygon);outside=[]
                for i,a in enumerate(ring):
                    inner,outer=clip(inner,a,ring[(i+1)%len(ring)])
                    if len(outer)>2:outside.append(outer)
                    if len(inner)<3:break
                if len(inner)>=3:
                    touched=True;remaining.extend(outside)
                else:remaining.append(polygon)
            pending=remaining
        if not touched:
            new_tris.append(tri);continue
        for poly in pending:
            for i in range(1,len(poly)-1):
                a,b,c=poly[0],poly[i],poly[i+1]
                if np.linalg.norm(np.cross(b[:3]-a[:3],c[:3]-a[:3]))>1e-13:
                    new_tris.append((push(a),push(b),push(c)))
    if not points:
        raise ValueError('Expected solid CAD faces at a 96-channel fastener opening')
    allv=np.vstack((orig,points));start=0
    for key,col in cols.items():
        width=col.shape[1];vs=allv[:,start:start+width]
        if key=='NORMAL':vs=vs/np.linalg.norm(vs,axis=1)[:,None]
        p['attributes'][key]=accessor(doc,data,vs);start+=width
    p['indices']=accessor(doc,data,np.asarray(new_tris).ravel(),True)


class Faces:
    def __init__(self,sign=1):
        self.sign=sign;self.vertices=[];self.indices=[];self.lookup={}

    def polygon(self,points):
        pts=list(points) if self.sign==1 else list(reversed(points))
        for i in range(1,len(pts)-1):
            f=np.asarray((pts[0],pts[i],pts[i+1]))
            n=np.cross(f[1]-f[0],f[2]-f[0]);size=np.linalg.norm(n)
            if size<1e-14:continue
            n=tuple(n/size)
            for p in f:
                key=(*p,*n)
                if key not in self.lookup:
                    self.lookup[key]=len(self.vertices);self.vertices.append(key)
                self.indices.append(self.lookup[key])

    def join(self,a,z1,b,z2):
        for i in range(len(a)):
            j=(i+1)%len(a)
            self.polygon([(*a[i],z1),(*a[j],z1),(*b[j],z2),(*b[i],z2)])

    def disk(self,a,z):
        self.polygon([(*p,z) for p in a])

    def emit(self,doc,data,material):
        v=np.asarray(self.vertices)
        return {'attributes':{'POSITION':accessor(doc,data,v[:,:3]),'NORMAL':accessor(doc,data,v[:,3:])},
                'indices':accessor(doc,data,self.indices,True),'material':material}
