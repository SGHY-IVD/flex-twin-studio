"""Validate the three enclosure occurrences and measure actual exterior draw geometry."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from enclosure.geometry import read
from enclosure.surface import HOSTS, BACK, FRONT, CENTER


def load(path):
    glb=path.read_bytes()
    size=struct.unpack_from('<I',glb,12)[0]
    doc=json.loads(glb[20:20+size])
    host=next(n for n in doc['nodes'] if n.get('name')=='FLEX_BODY_MESH')
    return doc,glb[28+size:],doc['meshes'][host['mesh']]


def faces(doc,raw,mesh):
    groups={}
    for i,p in enumerate(mesh['primitives']):
        name=doc['materials'][p['material']]['name']
        pos=read(doc,raw,p['attributes']['POSITION'])
        idx=(read(doc,raw,p['indices']).ravel() if 'indices' in p else np.arange(len(pos)))
        groups[(i,name)]=pos[idx].reshape(-1,3,3)
    return groups


def intersections(groups,x,y):
    hits=[]
    for (_,name),tris in groups.items():
        if name.endswith('INK_R10'):
            continue  # Transparent areas of the atlas do not occlude a portal.
        a=tris[:,0];u=tris[:,1]-a;v=tris[:,2]-a
        det=u[:,0]*v[:,1]-u[:,1]*v[:,0]
        valid=abs(det)>1e-10
        det=np.where(valid,det,1)
        s=((x-a[:,0])*v[:,1]-(y-a[:,1])*v[:,0])/det
        t=((y-a[:,1])*u[:,0]-(x-a[:,0])*u[:,1])/det
        inside=valid & (s>=0) & (t>=0) & (s+t<=1)
        hits.extend((a[:,2]+s*u[:,2]+t*v[:,2])[inside])
    return min(hits),max(hits)


def inspect(before,after,name):
    before_doc,base,source=load(before/(name+'.glb'))
    doc,binary,mesh=load(after/(name+'.glb'))
    groups=faces(doc,binary,mesh)
    original=faces(before_doc,base,source)
    stamp=mesh['extras']['enclosureR10']
    assert set(stamp['portFaces'])=={'AUX-1','AUX-2','USB-B','Ethernet','IEC-C14','power-switch',
                                     *(f'USB-{i}' for i in range(1,10))}
    checks={}
    for slot,u in (('data',-.128),('power',.296)):
        x=CENTER-u+.00031
        old=float(intersections(original,x,.1131)[0])
        new=float(intersections(groups,x,.1131)[0])
        assert abs(old-BACK)<.0001 and .0149<new-old<.0151,(slot,old,new)
        checks[slot]=round((new-old)*1000,3)
    for x in (CENTER-.407,CENTER+.407):
        lo,hi=intersections(groups,x+.0001,-.100)
        assert lo<BACK-.001 and hi>FRONT+.001
    image=next(v for v in doc['images'] if v.get('name')=='Flex enclosure print and relief R10')
    view=doc['bufferViews'][image['bufferView']]
    i=view.get('byteOffset',0)
    tex=hashlib.sha256(binary[i:i+view['byteLength']]).hexdigest()
    signs={}
    for (_,m),tris in groups.items():
        if m.startswith('MAT_FLEX_ENCLOSURE_'):
            signs[m]={'triangles':len(tris),'positionSHA256':hashlib.sha256(tris.tobytes()).hexdigest()}
    assert len(signs)==3
    return {'asset':name,'portCount':len(stamp['portFaces']),'baysDepthMM':checks,
            'atlasSHA256':tex,'hardware':signs,
            'netBodyTriangles':sum(map(len,groups.values()))-sum(map(len,original.values()))}


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('r09_models',type=Path)
    cli.add_argument('r10_models',type=Path)
    cli.add_argument('--report',type=Path)
    args=cli.parse_args()
    rows=[inspect(args.r09_models,args.r10_models,name) for name in sorted(HOSTS)]
    assert all(r['hardware']==rows[0]['hardware'] and r['atlasSHA256']==rows[0]['atlasSHA256'] for r in rows)
    text=json.dumps(rows,indent=2)+'\n'
    if args.report:args.report.write_text(text)
    print(text)
