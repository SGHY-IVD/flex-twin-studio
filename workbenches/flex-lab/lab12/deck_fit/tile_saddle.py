"""Rebuild the six mounting saddles with tangent arcs and a rounded top lip."""
from tile_geometry import np,circle
from tile_planar import plane
from frame_surface import stream, split
from shaker_glb import values
from deck_mount import SADDLE_RADIUS,BORE_RADIUS,MOUTH_FILLET,SHELF_DEPTH

def trim(doc,buf,base,axes):
    attrs=base['attributes'];keys=list(attrs)
    data=[values(doc,buf,attrs[k]).astype(float) for k in keys]
    pos=data[keys.index('POSITION')]*1000
    rows=np.column_stack([pos[:,0],pos[:,2],*data])
    faces=values(doc,buf,base['indices']).reshape(-1,3)
    out=[]
    for tri in rows[faces]:
        parts=[tri]
        for axis,side in zip(axes,(1,-1)):
            kept=[]
            for poly in parts:
                if ((poly[:,0]-axis)*side).min()>6.7 or poly[:,1].max()<-50.5 or poly[:,1].min()>-35.5:
                    kept.append(poly);continue
                pieces=[poly]
                for col,cut in [(0,axis+side*6.7),(1,-50.5),(1,-35.5)]:
                    pieces=[q for p in pieces for q in split(p,col,cut)]
                for q in pieces:
                    x,z=q[:,:2].mean(0)
                    if (x-axis)*side>6.7+1e-8 or abs(z+43)>7.5+1e-8:kept.append(q)
            parts=kept
        for p in parts:
            for i in range(1,len(p)-1):out.append(p[[0,i,i+1],2:])
    flat=np.asarray(out)
    start=sum(a.shape[1] for a in data[:keys.index('POSITION')])
    xyz=flat[:,:,start:start+3]*1000
    good=np.linalg.norm(np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0]),axis=1)>1.e-7
    flat,xyz=flat[good],xyz[good]
    underside=np.max(abs(xyz[:,:,1]+6),axis=1)<.0002
    verts,ids=np.unique(flat[~underside].reshape(-1,flat.shape[-1]).round(12),axis=0,return_inverse=True)
    columns=np.split(verts,np.cumsum([a.shape[1] for a in data])[:-1],axis=1)
    for key,arr in zip(keys,columns):
        if key=='NORMAL':arr=arr/np.maximum(np.linalg.norm(arr,axis=1,keepdims=True),1e-12)
        attrs[key]=stream(doc,buf,attrs[key],arr)
    base['indices']=stream(doc,buf,base['indices'],ids.reshape(-1,1),indices=True)
    return list(xyz[underside][:,:,[0,2]])

def saddle(surf,paint,axis,side,land):
    edge=-land
    def physical(p):
        p=np.array(p,dtype=float)
        return np.column_stack([axis+side*p[:,0],p[:,1]-43])
    def outline(r):
        ends=1.
        left=np.linspace(np.pi,np.pi/2,17)
        arc=np.linspace(-np.pi/2,np.pi/2,65)
        right=np.linspace(-np.pi/2,-np.pi,17)
        return np.concatenate([np.column_stack([edge+ends+ends*np.cos(left),-r-ends+ends*np.sin(left)]),
                               np.column_stack([r*np.cos(arc),r*np.sin(arc)]),
                               np.column_stack([edge+ends+ends*np.cos(right),r+ends+ends*np.sin(right)])])
    def edge_loop(radius):
        return physical(outline(radius))
    def at(p,y):return np.column_stack([p[:,0],np.full(len(p),y),p[:,1]])
    def strip(v,w,n,m):
        for idx in ((0,1,2),(0,2,3)):
            q=np.stack([v[:-1],w[:-1],w[1:],v[1:]],axis=1)[:,idx]
            ns=np.stack([n[:-1],m[:-1],m[1:],n[1:]],axis=1)[:,idx]
            wrong=(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0])*ns.mean(1)).sum(1)<0
            q[wrong]=q[wrong][:,[0,2,1]];ns[wrong]=ns[wrong][:,[0,2,1]]
            surf.tris(paint,q,ns)
    r=SADDLE_RADIUS;lip=.13
    params=[(r,-SHELF_DEPTH,0.)]+[(r+lip*(1-np.cos(t)),-lip+lip*np.sin(t),t) for t in np.linspace(0,np.pi/2,7)]
    prior=None
    for radius,height,theta in params:
        p=edge_loop(radius)
        tangent=np.gradient(p,axis=0)
        tangent/=np.maximum(np.linalg.norm(tangent,axis=1,keepdims=True),1e-10)
        inward=np.column_stack([-side*tangent[:,1],np.zeros(len(p)),side*tangent[:,0]])
        normals=inward*np.cos(theta)+np.array([0,1,0])*np.sin(theta)
        v=at(p,height)
        if prior is not None:strip(prior[0],v,prior[1],normals)
        prior=(v,normals)
    top=physical(np.vstack([[(edge,-7.5)],outline(r+lip),[(edge,7.5),(6.7,7.5),(6.7,-7.5)]]))
    surf.plane(paint,[top],[],0,1)
    bore=circle(axis,-43,BORE_RADIUS,128)
    surf.plane(paint,[edge_loop(r)],[bore],-SHELF_DEPTH,1)
    surf.wall(paint,bore,-6,-SHELF_DEPTH,True)
    # Exterior wall has a low sill across the opening and full-height ends.
    def endwall(z0,z1,w0,w1,h0,h1):
        q=np.array([[axis+side*edge,h0,-43+z0],[axis+side*edge,h0,-43+z1],
                    [axis+side*edge,h1,-43+w1],[axis+side*edge,h1,-43+w0]])
        face=q[[[0,1,2],[0,2,3]]]
        if side<0:face=face[:,[0,2,1]]
        surf.tris(paint,face)
    endwall(-7.5,7.5,-7.5,7.5,-6,-SHELF_DEPTH)
    for (r0,h0,_),(r1,h1,_) in zip(params,params[1:]):
        endwall(-7.5,-r0-1,-7.5,-r1-1,h0,h1)
        endwall(r0+1,7.5,r1+1,7.5,h0,h1)
    rectangle=physical([(edge,-7.5),(6.7,-7.5),(6.7,7.5),(edge,7.5)])
    return list(plane([rectangle],[bore]))
