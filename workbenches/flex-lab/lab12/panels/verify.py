"""Check the four independently reusable covers, real sheet openings and the rear paint draw."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

LAB = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(LAB))
from lab09.build import legacy_pack, validate_gltf
from lab10.enclosure.geometry import read
from lab12.panels.surface import BACK_Z, HEIGHT, PORTS, SIDES, TAG

HOSTS = ['R03/robot/flex_robot_base_deck_rim_r02', 'R05/device/flex', 'room']


def triangle_positions(doc, data, prim):
    pts = read(doc,data,prim['attributes']['POSITION'])
    indices = (read(doc,data,prim['indices']).reshape(-1,3) if 'indices' in prim
               else np.arange(len(pts)).reshape(-1,3))
    return pts[indices]


def intersection_x(tri, y, z):
    a = tri[:,0].astype(float)
    u,v = tri[:,1]-a, tri[:,2]-a
    dy,dz = y-a[:,1], z-a[:,2]
    det = u[:,1]*v[:,2]-u[:,2]*v[:,1]
    usable = abs(det)>1e-12
    det = np.where(usable,det,1)
    s,t = (dy*v[:,2]-dz*v[:,1])/det,(dz*u[:,1]-dy*u[:,2])/det
    hit = usable & (s >= -1e-8) & (t >= -1e-8) & (s+t <= 1+1e-8)
    return a[hit,0]+s[hit]*u[hit,0]+t[hit]*v[hit,0]


def verify(path):
    doc,data = legacy_pack().read_glb(path)
    validate_gltf(doc,data)
    body = next(n for n in doc['nodes'] if n.get('name')=='FLEX_BODY_MESH')
    mesh = doc['meshes'][body['mesh']]
    covers = {doc['nodes'][i]['name']:doc['nodes'][i] for i in body.get('children',[])
              if doc['nodes'][i].get('name','').startswith(TAG)}
    assert len(covers)==4 and len({c['mesh'] for c in covers.values()})==1
    coat = mesh['primitives'][0]['material']
    outer = []
    for i,p in enumerate(mesh['primitives']):
        if p['material'] != coat:continue
        t=triangle_positions(doc,data,p)
        on = np.abs(t[:,:,2]-BACK_Z).max(1) < 1e-6
        if not np.any(on):continue
        bounds = doc['accessors'][p['attributes']['POSITION']]
        # The material graph determines local lighting by the glTF accessor AABB.
        assert bounds['max'][2] < BACK_Z+.0026
        outer.append({'primitive':i,'outwardCoplanarTriangles':int(on.sum())})
    assert len(outer)==2 and sum(q['outwardCoplanarTriangles'] for q in outer)==184
    fixed= np.concatenate([triangle_positions(doc,data,p) for p in mesh['primitives']])
    body_tests = []
    for side,(x,normal) in SIDES.items():
        for position,z in PORTS.items():
            n=covers[TAG+side+'_'+position]
            assert np.allclose(n['translation'],[x,HEIGHT,z])
            assert n['extras']['flexSideCover']['removalAxis']==[normal,0,0]
            for off in (-.071,-.039,-.004,.032,.074):
                for height in (.005,.011):
                    hits = intersection_x(fixed,HEIGHT+height,z+off)
                    assert np.all(abs(hits-x)>.0029), (side,position,height,off,hits)
            body_tests.append(side+'_'+position)
    return {'covers':body_tests,'openProbeRays':40,'exteriorSheet':outer}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('models',type=Path,help='Release models/ directory')
    args=parser.parse_args()
    print(json.dumps({asset:verify(args.models/(asset+'.glb')) for asset in HOSTS},indent=2))


if __name__=='__main__':main()
