"""Create hard-surface geometry in plate-local millimetres."""
from tile_planar import np,plane,circle,rect,rounded
from interface import stream

class Surfaces:
    def __init__(self):
        self.batches={}
    def tris(self,material,points,normals=None):
        t=np.asarray(points,float).reshape(-1,3,3)
        cross=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
        lengths=np.linalg.norm(cross,axis=1)
        select=lengths>1.e-8
        t=t[select]
        if normals is None:n=np.broadcast_to((cross[select]/lengths[select,None])[:,None,:],t.shape)
        else:n=np.asarray(normals,float).reshape(-1,3,3)[select]
        self.batches.setdefault(material,[]).append(np.concatenate((t,n),axis=2).reshape(-1,6))
    def plane(self,mat,outline,holes,y,up):
        flat=plane(outline,holes)
        t=np.stack((flat[:,:,0],np.full(flat.shape[:2],y),flat[:,:,1]),axis=-1)
        wrong=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])[:,1]*up<0
        t[wrong]=t[wrong][:,[0,2,1]]
        self.tris(mat,t)
    def wall(self,mat,p,y0,y1,inside=False):
        p=np.asarray(p)
        if np.sum(p[:,0]*np.roll(p[:,1],-1)-p[:,1]*np.roll(p[:,0],-1))<0:p=p[::-1]
        e=np.roll(p,-1,axis=0)-p
        n=np.column_stack([e[:,1],np.zeros(len(p)),-e[:,0]])
        n/=np.maximum(1e-12,np.linalg.norm(n,axis=1,keepdims=True))
        n+=np.roll(n,1,axis=0)
        n/=np.maximum(1e-12,np.linalg.norm(n,axis=1,keepdims=True))
        if inside:n=-n
        def layer(y):return np.column_stack([p[:,0],np.full(len(p),y),p[:,1]])
        lo,hi=layer(min(y0,y1)),layer(max(y0,y1));j=np.roll(np.arange(len(p)),-1)
        v=np.stack([lo,hi,hi[j],lo[j]],axis=1);ns=np.stack([n,n,n[j],n[j]],axis=1)
        for f in (([0,2,1],[0,3,2]) if inside else ([0,1,2],[0,2,3])):
            self.tris(mat,v[:,f],ns[:,f])
    def primitives(self,doc,buf,template):
        result=[];a=template['attributes']
        for material,batches in self.batches.items():
            v,ids=np.unique(np.vstack(batches).round(6),axis=0,return_inverse=True)
            pos,n=v[:,:3],v[:,3:];uv=pos[:,[0,2]]/39.58
            attrs={k:stream(doc,buf,a.get(k,a['TEXCOORD_0']),v) for k,v in
                   [('POSITION',pos/1000),('NORMAL',n),('TEXCOORD_0',uv),('TEXCOORD_1',uv)]}
            result.append(dict(material=material,attributes=attrs,indices=stream(doc,buf,template['indices'],ids.reshape(-1,1),indices=True)))
        return result

def fastener(surface,x,z,y,r,h,orientation,metal,dark):
    ang=np.arange(48)*2*np.pi/48
    def layer(rad,offset):return np.column_stack([x+rad*np.cos(ang),np.full(len(ang),y+orientation*offset),z+rad*np.sin(ang)])
    aperture=r*.405*np.cos(np.pi/6)/np.cos((ang+np.pi/6)%(np.pi/3)-np.pi/6)
    rings=[layer(r*.94,0),layer(r,h*.17),layer(r,h*.77),layer(r*.92,h),layer(aperture,h),layer(aperture*.95,h*.35)]
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        j=np.roll(np.arange(len(a)),-1)
        for t in (np.stack([a,b,b[j]],1),np.stack([a,b[j],a[j]],1)):
            surface.tris(dark if i==4 else metal,t if orientation>0 else t[:,[0,2,1]])
    a=rings[-1]
    tri=np.stack([np.broadcast_to(a.mean(0),a.shape),np.roll(a,-1,axis=0),a],axis=1)
    surface.tris(dark,tri if orientation>0 else tri[:,[0,2,1]])

def pockets(col):
    q=rounded([(62.7,-93.1),(62.7,-67.3),(46,-67.3),(42.3,-63.4),(42.3,-44.3),
               (-6.2,-44.3),(-6.2,-52.0),(8,-52),(18.8,-54.5),(31.5,-66.8),(34.5,-73.7),(34.5,-93.1)],4.7)
    voids=[np.column_stack([128-q[:,0] if mx else q[:,0],-86-q[:,1] if mz else q[:,1]])
           for mx in (0,1) for mz in (0,1)]
    if col!=2:
        for x0,x1 in [(-97.7,-55.1),(-52.8,-10.2)]:
            for z0,z1 in [(-93,-72),(-69.8,-44.2),(-41.8,-16.2),(-14,7)]:
                left=x0+(11 if x0<-95 and z0 in (-69.8,-41.8) else 0)
                p=rect(left,x1,z0,z1,3.8)
                if col==3:p[:,0]=128-p[:,0]
                voids.append(p)
    else:
        for x in (-14.2,138.1):
            for z in (-88.,-25.8):voids.append(rect(x,x+3.6,z,z+27,1.5))
    return voids
