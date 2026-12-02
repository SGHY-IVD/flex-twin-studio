"""Compare wide-pipette interfaces and kinematics against an R10 GLB directory."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

import numpy as np

LAB=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(LAB))
from lab09.build import legacy_pack, validate_gltf
from lab11.wide.geometry import values
from lab11.wide.surface import TOOLS, PLATE, ASSEMBLIES, POCKET, GUIDES, SCREWS, owned


def load(path):
    blob=path.read_bytes();length=struct.unpack_from('<I',blob,12)[0]
    return json.loads(blob[20:20+length]),blob[28+length:]


def triangles(doc,data,mesh):
    result=[]
    for p in mesh['primitives']:
        v=values(doc,data,p['attributes']['POSITION'])
        idx=values(doc,data,p['indices']).ravel() if 'indices' in p else np.arange(len(v))
        result.append(v[idx].reshape(-1,3,3))
    return np.concatenate(result)


def ray_z(tris,x,y):
    a=tris[:,0];u=tris[:,1]-a;v=tris[:,2]-a
    det=u[:,0]*v[:,1]-v[:,0]*u[:,1]
    valid=abs(det)>1e-12
    det=np.where(valid,det,1)
    s=((x-a[:,0])*v[:,1]-(y-a[:,1])*v[:,0])/det
    t=((y-a[:,1])*u[:,0]-(x-a[:,0])*u[:,1])/det
    hits=valid&(s>=0)&(t>=0)&(s+t<=1)
    return (a[:,2]+s*u[:,2]+t*v[:,2])[hits]


def verify(before,after,asset):
    old,src=load(before/(asset+'.glb'));doc,data=load(after/(asset+'.glb'))
    pack=legacy_pack()
    # Other R11 asset patches may update their own node metadata in the same
    # assembly. Compare every node field for the pipette and plate subtrees.
    roots=[i for i,n in enumerate(old['nodes']) if n.get('name') in {
        'FLEX_96CHANNEL_200_ROOT','FLEX_96CHANNEL_1000_ROOT','FLEX_96CHANNEL_MOUNTING_PLATE_ROOT'}]
    assert roots
    while roots:
        index=roots.pop()
        assert old['nodes'][index]==doc['nodes'][index],(asset,index)
        roots.extend(old['nodes'][index].get('children',[]))
    assert pack.capture_structure(old,src)==pack.capture_structure(doc,data),asset
    validate_gltf(doc,data)
    out={'asset':asset,'preservedNodeCount':len(doc['nodes']),'preservedAnimationCount':len(doc.get('animations',[]))}
    if asset!=PLATE:
        root='FLEX_96CHANNEL_'+('200' if asset==TOOLS[0] else '1000')+'_ROOT'
        original=owned(old,root);head=owned(doc,root)
        panel=triangles(doc,data,head[POCKET])
        depths=ray_z(panel,GUIDES[0][0]+.0001,GUIDES[0][1]+.0001)
        assert abs(float(depths.min())-.0165)<1.e-5,depths
        tips=[k for k in head if k.endswith('PULL_PIN_RECEIVER_OPEN_SLEEVE')]
        assert len(tips)==4
        assert all(np.array_equal(triangles(old,src,original[k]),triangles(doc,data,head[k])) for k in tips)
        for (x,y),(level,side) in zip(SCREWS,(('UPPER',-1),('UPPER',1),('LOWER',-1),('LOWER',1))):
            t=triangles(doc,data,head[f'{level}_CAPTIVE_RAIL_SOCKET_HEX_{side}'])
            z=ray_z(t,x+.0001,y+.0001)
            assert abs(.10943-float(max(z)))<1.e-5
        out['rearGuideFloorZmm']=round(float(depths.min()*1000),2)
        out['rearPositionSignature']=hashlib.sha256(panel.tobytes()).hexdigest()
        out['preservedRackReceiverCount']=len(tips)
    if asset not in TOOLS:
        parts=owned(doc,'FLEX_96CHANNEL_MOUNTING_PLATE_ROOT')
        node=next(n for n in doc['nodes'] if n.get('name')=='UPPER_GUIDE_DOWEL_1')
        pins=triangles(doc,data,parts['UPPER_GUIDE_DOWEL_1']).reshape(-1,3)
        forward=float(pins[:,2].max()+node['translation'][2])
        assert abs(forward-.01525)<.00001
        low=triangles(doc,data,parts['LOWER_BRIDGE_CROSSBAR'])
        for x,y in SCREWS[2:]:assert not len(ray_z(low,x+.00010,y+.00010))
        out['forwardPinEndZmm']=round(forward*1000,2)
        out['guideFloorClearanceMM']=round((.0165-forward)*1000,2)
        out['bridgePositionSignature']=hashlib.sha256(low.tobytes()).hexdigest()
    return out


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('r10_models',type=Path);cli.add_argument('r11_models',type=Path)
    cli.add_argument('--report',type=Path)
    args=cli.parse_args()
    result=[verify(args.r10_models,args.r11_models,k) for k in (*TOOLS,PLATE,*ASSEMBLIES)]
    for key in ('rearPositionSignature','bridgePositionSignature'):
        assert len({r[key] for r in result if key in r})==1
    report=json.dumps(result,indent=2)+'\n'
    if args.report:args.report.write_text(report)
    print(report)
