"""Widen the fixed black LED cover on an R5 assembly, keeping its lens and mounting face."""
import argparse
import sys
from pathlib import Path
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'heater_shaker_master'/'Sources'))
from shaker_glb import read, write, values, locate, worlds, compact_binary


def band(z, lo, hi, shoulder):
    v = np.clip(np.minimum(z-lo,hi-z)/shoulder,0,1)
    return v*v*(3-2*v)


def shape(v):
    x, y, z = v.T
    inward=np.clip((x+7.79)/.44,0,1)
    arm=band(z,-68.8,-17.2,2.0)
    ears=np.maximum(band(z,-76.9,-66.8,1.6),band(z,-19.2,-9.1,1.6))
    dx=(2.65-.73*arm)*(1-ears)+.73*ears
    # In the concealed neck's swept region, the inner return falls beneath the arm.
    # The short hinge pockets clear the collars in every orbital phase.
    drop=(4.9 + .78*(y-11.53))*arm*np.maximum(0,(inward-.09)/.91)
    return np.column_stack((x+dx*inward,y-drop,z))


def bisect(poly,axis,plane):
    coord=poly[:,axis]-plane
    if min(coord)>=-1e-8 or max(coord)<=1e-8:return [poly]
    halves=[[],[]]
    for i,a in enumerate(coord):
        j=(i+1)%len(poly);b=coord[j]
        if a<=1e-10: halves[0].append(poly[i])
        if a>=-1e-10: halves[1].append(poly[i])
        if a*b<0:
            point=poly[i]+(poly[j]-poly[i])*a/(a-b)
            for half in halves:half.append(point)
    return [np.array(h) for h in halves if len(h)>=3]


def replace_stream(doc,data,idx,a,dtype):
    a=np.ascontiguousarray(a,dtype=dtype)
    data.extend(bytes((-len(data))%4))
    old=doc['accessors'][idx]
    view=dict(doc['bufferViews'][old['bufferView']],byteOffset=len(data),byteLength=a.nbytes)
    view.pop('byteStride',None)
    acc=dict(old,bufferView=len(doc['bufferViews']),count=len(a))
    if dtype=='<u4':acc['componentType']=5125
    acc.pop('byteOffset',None)
    for key,calc in [('min',a.min),('max',a.max)]:
        if key in acc:acc[key]=calc(0).tolist()
    doc['bufferViews'].append(view);doc['accessors'].append(acc); data.extend(a.tobytes())
    return len(doc['accessors'])-1


def build(src,dst):
    doc,data=read(src); i=locate(doc,'UPPER_CASE_MESH'); frame=worlds(doc)[i]
    assert np.allclose(frame[:3,:3],np.eye(3)); origin=frame[:3,3]*1000
    prim=doc['meshes'][doc['nodes'][i]['mesh']]['primitives'][0]; att=prim['attributes']
    pos=values(doc,data,att['POSITION']).astype(float)*1000+origin
    norm=values(doc,data,att['NORMAL'])
    uv=values(doc,data,att['TEXCOORD_0']);assert att['TEXCOORD_0']==att['TEXCOORD_1']
    faces=values(doc,data,prim['indices']).reshape(-1,3)
    coords,inv=np.unique(pos.round(5),axis=0,return_inverse=True); f=inv.ravel()[faces]
    graph=coo_matrix((np.ones(f.size),(f.ravel(),np.roll(f,1,axis=1).ravel())),shape=(len(coords),len(coords)))
    _,components=connected_components(graph,directed=False)
    label=components[inv.ravel()][pos[:,0].argmin()]
    cap=components[f[:,0]]==label
    assert -.01<pos[faces[cap],0].max()+7.35<.01
    work=np.column_stack((pos,norm,uv))
    out=[work]; indices=[faces[~cap]]; cursor=len(pos)
    stock=[]
    zs=[-76.9,-75.3,-68.8,-68.4,-66.8,-19.2,-17.6,-17.2,-10.7,-9.1]
    cuts=[(0,x) for x in (-7.79,-7.7504)]+[(2,z) for z in zs]
    for ids in faces[cap]:
        triangle=work[ids]
        if triangle[:,0].max()<=-7.79:
            stock.append(ids);continue
        pieces=[triangle]
        for axis,plane in cuts:
            pieces=[new for poly in pieces for new in bisect(poly,axis,plane)]
        for p in pieces:
            for j in range(1,len(p)-1):
                q=p[[0,j,j+1]].copy();old=q[:,:3].copy();new=shape(old)
                cross=np.cross(old[1]-old[0],old[2]-old[0])
                if np.linalg.norm(cross)<1e-8:continue
                axis=np.abs(cross).argmax()
                # Use the triangle deformation gradient for the authored smooth normals.
                delta=new-old
                if np.max(abs(delta))>1e-8:
                    flat=np.delete(old,axis,axis=1)
                    derivatives=np.linalg.solve(flat[1:]-flat[0],delta[1:]-delta[0])
                    jac=np.eye(3);jac[:,np.arange(3)!=axis]+=derivatives.T
                    normal=q[:,3:6]@np.linalg.inv(jac);q[:,3:6]=normal/np.linalg.norm(normal,axis=1)[:,None]
                    chart_options=[(1,2),(2,0),(0,1)]
                    chart=min(chart_options,key=lambda a:np.linalg.norm((old-origin)[:,a]/16-q[:,6:8]))
                    q[:,6:8]+=delta[:,chart]/16
                q[:,:3]=new;out.append(q);indices.append([[cursor,cursor+1,cursor+2]]);cursor+=3
    indices.append(np.array(stock))
    out=np.concatenate(out);index=np.concatenate(indices).astype(int)
    # Merge exact attribute tuples after splitting the material cap at the profile sections.
    rows,reverse=np.unique(out[index.ravel()].astype('<f4'),axis=0,return_inverse=True)
    att['POSITION']=replace_stream(doc,data,att['POSITION'],(rows[:,:3]-origin)/1000,'<f4')
    att['NORMAL']=replace_stream(doc,data,att['NORMAL'],rows[:,3:6],'<f4')
    att['TEXCOORD_0']=att['TEXCOORD_1']=replace_stream(doc,data,att['TEXCOORD_0'],rows[:,6:8],'<f4')
    prim['indices']=replace_stream(doc,data,prim['indices'],reverse.reshape(-1,1),'<u4')
    doc,data=compact_binary(doc,data);write(dst,doc,data)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('src',type=Path);parser.add_argument('dst',type=Path)
    a=parser.parse_args();build(a.src,a.dst)
