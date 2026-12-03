"""Form the Heater-Shaker's indicator return from the connector fascia in both LODs."""
from pathlib import Path
import argparse
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from widen_indicator import bisect, replace_stream
from shaker_glb import compact_binary, locate, read, values, worlds, write

TOP = 9.65
FRONT = -15.70
THICK = 1.20
RADIUS = 2.30
BEND_Y = TOP-RADIUS
BEND_X = FRONT+RADIUS
JOIN_Y = 6.30
LIGHT_X, LIGHT_Z = -10.35, -43.
HOLE_R, STRAIGHT_HALF = 2.45, 5.60
LENS_Y = 8.95


def attributes(doc, data, origin, primitive):
    attr = primitive['attributes']
    pos = values(doc,data,attr['POSITION']).astype(float)*1000+origin
    normal = values(doc,data,attr['NORMAL'])
    uv = values(doc,data,attr['TEXCOORD_0']) if 'TEXCOORD_0' in attr else np.empty((len(pos),0))
    faces = values(doc,data,primitive['indices']).reshape(-1,3)
    return np.column_stack((pos,normal,uv)),faces


def replace_mesh(doc,data,primitive,origin,triangles):
    rows=np.concatenate(triangles)
    distance=rows[:,:3]-origin
    # Match layout at float32 export precision and discard collapsed clips.
    rows[:,:3]=distance.astype('<f4')
    corners=rows[:,:3].reshape(-1,3,3)
    keep=np.linalg.norm(np.cross(corners[:,1]-corners[:,0],corners[:,2]-corners[:,0]),axis=1)>1e-8
    verts,inv=np.unique(rows.reshape(-1,3,rows.shape[-1])[keep].reshape(-1,rows.shape[-1]).astype('<f4'),axis=0,return_inverse=True)
    att=primitive['attributes']
    for key,attr in [('POSITION',verts[:,:3]/1000),('NORMAL',verts[:,3:6])]:
        att[key]=replace_stream(doc,data,att[key],attr,'<f4')
    if 'TEXCOORD_0' in att:
        assert att['TEXCOORD_0']==att['TEXCOORD_1']
        att['TEXCOORD_0']=att['TEXCOORD_1']=replace_stream(doc,data,att['TEXCOORD_0'],verts[:,6:8],'<f4')
    primitive['indices']=replace_stream(doc,data,primitive['indices'],inv.reshape(-1,1),'<u4')


def smoothstep(t):
    t=np.clip(t,0.,1.)
    return t*t*(3.-2.*t)


def return_profile(rows, faces, origin):
    triangles=[]
    breaks=[]
    for tri in rows[faces]:
        for poly in bisect(tri,1,JOIN_Y):
            if np.max(poly[:,1])>JOIN_Y+.00001:continue
            breaks.extend(poly[abs(poly[:,1]-JOIN_Y)<.00001,2])
            for j in range(1,len(poly)-1):
                triangles.append(poly[[0,j,j+1]])
    def face(points,normals,uv):
        q=np.array(points);n=np.broadcast_to(normals,q.shape)
        r=np.column_stack((q,n,uv))
        for j in range(1,len(q)-1):
            t=r[[0,j,j+1]]
            if np.dot(np.cross(t[1,:3]-t[0,:3],t[2,:3]-t[0,:3]),t[:,3:6].sum(0))<0:
                t=t[[0,2,1]]
            triangles.append(t)
    def chart(points,progress):
        return np.column_stack(((np.asarray(progress)-origin[1])/16,(np.array(points)[:,2]-origin[2])/16))
    # Include all existing interface section vertices so both skins meet at
    # the two sides and at the machined connector / fastener apertures.
    angles=np.linspace(0,np.pi/2,21)
    zcuts=np.r_[LIGHT_Z-STRAIGHT_HALF-HOLE_R*np.cos(angles),
                LIGHT_Z+STRAIGHT_HALF+HOLE_R*np.cos(angles),
                [-85.,-80.,-77.,-74.,-71.,-15.,-12.,-9.,-6.,-1.],breaks]
    zcuts=np.unique(np.clip(zcuts.round(5),-85.,-1.))
    def inner_edge(z):
        # Small clearances for the moving link and hinge ears. The full width
        # is available again at the two shoulders.
        t=np.minimum(z+80.,-6.-z)/3.
        return -4.70-2.20*smoothstep(t)
    def shape_section(z):
        outer=[];inner=[]
        for r,sgn,out in [(RADIUS,1,outer),(RADIUS-THICK,-1,inner)]:
            out.append(([BEND_X-r,JOIN_Y,z],[-sgn,0.,0.],JOIN_Y))
            for a in angles:
                out.append(([BEND_X-r*np.cos(a),BEND_Y+r*np.sin(a),z],
                            [-sgn*np.cos(a),sgn*np.sin(a),0.],BEND_Y+RADIUS*a))
        return outer,inner
    def aperture(z):
        dz=max(0.,abs(z-LIGHT_Z)-STRAIGHT_HALF)
        return np.sqrt(max(0.,HOLE_R**2-dz**2))
    def strips(z):
        r=aperture(z);return [BEND_X,LIGHT_X-r,LIGHT_X+r,inner_edge(z)]
    def top_uv(points):
        points=np.asarray(points)
        return chart(points,BEND_Y+RADIUS*np.pi/2+points[:,0]-BEND_X)
    for z,w in zip(zcuts,zcuts[1:]):
        aa,bb=shape_section(z),shape_section(w)
        for path1,path2 in zip(aa,bb):
            for j in range(len(path1)-1):
                verts=[path1[j],path1[j+1],path2[j+1],path2[j]]
                p,n,u=zip(*verts)
                face(p,n,chart(p,u))
        xs,xt=strips(z),strips(w)
        for j in (0,1,2):
            if j==1 and abs((z+w)/2-LIGHT_Z)<STRAIGHT_HALF+HOLE_R:continue
            for y,sgn in [(TOP,1),(TOP-THICK,-1)]:
                p=[[xs[j],y,z],[xs[j+1],y,z],[xt[j+1],y,w],[xt[j],y,w]]
                face(p,[0,sgn,0],top_uv(p))
        for j in (1,2,3):
            if j!=3 and abs((z+w)/2-LIGHT_Z)>=STRAIGHT_HALF+HOLE_R:continue
            if j==3:
                n=np.array([w-z,0.,xs[j]-xt[j]]);n=n/np.linalg.norm(n)
            else:
                wall=[]
                for x,zz in ((xs[j],z),(xt[j],w)):
                    v=np.array([LIGHT_X-x,0.,np.clip(zz,LIGHT_Z-STRAIGHT_HALF,LIGHT_Z+STRAIGHT_HALF)-zz])
                    wall.append(v/np.linalg.norm(v))
                n=[wall[0],wall[1],wall[1],wall[0]]
            p=[[xs[j],TOP,z],[xt[j],TOP,w],[xt[j],TOP-THICK,w],[xs[j],TOP-THICK,z]]
            face(p,n,top_uv(p))
    for z,sgn in ((zcuts[0],-1),(zcuts[-1],1)):
        a,b=shape_section(z)
        for j in range(len(a)-1):
            p=[a[j][0],a[j+1][0],b[j+1][0],b[j][0]]
            face(p,[0,0,sgn],np.array(p)[:,:2]/16)
        points=[[BEND_X,TOP,z],[inner_edge(z),TOP,z],[inner_edge(z),TOP-THICK,z],[BEND_X,TOP-THICK,z]]
        face(points,[0,0,sgn],np.array(points)[:,:2]/16)
    return triangles


def build(source,dest):
    doc,data=read(source);frames=worlds(doc)
    def layout(name):
        i=locate(doc,name);f=frames[i]
        assert np.allclose(f[:3,:3],np.eye(3),atol=1e-8)
        return f[:3,3]*1000,doc['meshes'][doc['nodes'][i]['mesh']]['primitives']
    o,(fascia,)=layout('PORT_FASCIA_MESH')
    rows,faces=attributes(doc,data,o,fascia)
    replace_mesh(doc,data,fascia,o,return_profile(rows,faces,o))
    o,(stock,liner)=layout('UPPER_CASE_MESH')
    rows,faces=attributes(doc,data,o,stock)
    pts,ids=np.unique(rows[:,:3].round(4),axis=0,return_inverse=True)
    indexed=ids.ravel()[faces]
    graph=coo_matrix((np.ones(indexed.size),(indexed.ravel(),np.roll(indexed,1,axis=1).ravel())),shape=(len(pts),len(pts)))
    _,labels=connected_components(graph,directed=False)
    main=labels[ids.ravel()[rows[:,0].argmax()]]
    # Remove the former raised strip and the stacked spacer. The support
    # behind the new window lowers locally to leave the diffuser visible.
    faces=faces[labels[indexed[:,0]]==main]
    rows[:,1]-=2.50*smoothstep((-5.-rows[:,0])/3.)
    replace_mesh(doc,data,stock,o,[rows[faces].reshape(-1,rows.shape[1])])
    for name,p,delta in [('UPPER_CASE_MESH',liner,8.40-11.35),
                         ('STATUS_INDICATOR_MESH',None,LENS_Y-10.73)]:
        o,prims=layout(name)
        if p is None:p,=prims
        r,f=attributes(doc,data,o,p);r[:,1]+=delta
        replace_mesh(doc,data,p,o,[r[f].reshape(-1,r.shape[1])])
    a=doc['nodes'][locate(doc,'STATUS_LED_CENTER_ANCHOR')]
    a['translation'][1]+=(TOP-11.53)/1000
    a['extras']['fdt_position_mm']='-10.3500,43.0000,9.6500'
    write(dest,*compact_binary(doc,data))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path);parser.add_argument('dest',type=Path)
    args=parser.parse_args();build(args.source,args.dest)
