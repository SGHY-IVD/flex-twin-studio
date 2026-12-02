"""Check front/back depth, original controls and isolated mesh ownership against all three R10 assets."""
import argparse
import json
from pathlib import Path
import struct
import sys

import numpy as np

LAB=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(LAB))
from lab10.enclosure.geometry import read
from lab11.gripper.surface import apply, ASSET, SCREWS, SLEEVES, PROJECTING_ENDS, CONTACT


def mesh_node(doc):
    return next(n for n in doc['nodes'] if (n.get('extras',{}).get('fdt_source_node_name')
                                            or n.get('name'))=='GRIPPER_FLEX_MESH')


def load(path):
    raw=path.read_bytes()
    length=struct.unpack_from('<I',raw,12)[0]
    return json.loads(raw[20:20+length]),raw[28+length:]


def triangles(doc,binary):
    node=mesh_node(doc)
    rows=[]
    for primitive in doc['meshes'][node['mesh']]['primitives']:
        vertices=read(doc,binary,primitive['attributes']['POSITION'])*1000+np.array(node['translation'])*1000
        indices=read(doc,binary,primitive['indices']).reshape(-1,3)
        rows.append(vertices[indices])
    return np.concatenate(rows)


def intersections(triangles, yz):
    a,b,c=np.moveaxis(triangles,1,0)
    s=b-a;t=c-a
    delta=yz-a[:,1:]
    det=s[:,1]*t[:,2]-s[:,2]*t[:,1]
    valid=np.abs(det)>1e-9
    safe=np.where(valid,det,1)
    u=(delta[:,0]*t[:,2]-delta[:,1]*t[:,1])/safe
    v=(s[:,1]*delta[:,1]-s[:,2]*delta[:,0])/safe
    valid&=(u>=-1e-6)&(v>=-1e-6)&(u+v<=1.000001)
    return (a[:,0]+u*s[:,0]+v*t[:,0])[valid]


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('baseline',type=Path)
    cli.add_argument('--release',type=Path,help='Optional complete R11 model directory, including layers from other tools.')
    args=cli.parse_args()
    for name in (ASSET,'R05/device/flex','room'):
        doc,binary=load(args.baseline/(name+'.glb'))
        before=triangles(doc,binary)
        animations=json.dumps(doc.get('animations'))
        scene_contracts=[s.get('extras',{}).get('fdt_module_motion') for s in doc['scenes']]
        poses=[tuple(n.get(k) for k in ('name','translation','rotation','scale','matrix','children')) for n in doc['nodes']]
        if args.release: doc,out=load(args.release/(name+'.glb'))
        else: doc,out=apply(doc,binary,name)
        assert animations==json.dumps(doc.get('animations'))
        assert scene_contracts==[s.get('extras',{}).get('fdt_module_motion') for s in doc['scenes']]
        assert poses==[tuple(n.get(k) for k in ('name','translation','rotation','scale','matrix','children')) for n in doc['nodes']]
        assert apply(doc,out,name)[1]==out
        after=triangles(doc,out)
        metrics={}
        for label,center,side,depth in [
            *[(f'front-screw-{i}',v,1,-1.45) for i,v in enumerate(SCREWS)],
            *[(f'rear-receiver-{i}',v,-1,-2.28) for i,v in enumerate(SLEEVES)],
            *[(f'rear-projection-{i}',v,-1,14.70) for i,v in enumerate(PROJECTING_ENDS)],
            ('contact-tip',(CONTACT[0]+5*1.92,CONTACT[1]),-1,5.70),
            ('front-cover-joint',(-45.72,81.05),1,-.48),
        ]:
            # Offset the sample by 0.03 mm from vertices shared by opposing triangles.
            point=np.array(center)+[.019,.025]
            old=(side*intersections(before,point)).max()
            new=(side*intersections(after,point)).max()
            difference=new-old
            if abs(difference-depth)>.15:raise AssertionError((name,label,difference,depth))
            metrics[label]=round(float(difference),3)
        print(name,metrics)
if __name__=='__main__':main()
