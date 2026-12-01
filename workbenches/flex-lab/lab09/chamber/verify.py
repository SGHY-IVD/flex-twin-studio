"""Compare a built R09 body against its R08 geometry and rail mounting faces."""
import argparse
import json
from pathlib import Path
import struct

from surface import HOSTS, LINER


def load(path):
    data = path.read_bytes()
    length, = struct.unpack_from('<I', data, 12)
    return json.loads(data[20:20+length]), data[28+length:]


def values(doc, binary, i):
    accessor = doc['accessors'][i]
    view = doc['bufferViews'][accessor['bufferView']]
    fmt = {5123:'H', 5125:'I', 5126:'f'}[accessor['componentType']]
    count = {'SCALAR':1,'VEC3':3}[accessor['type']]
    size = struct.calcsize('<'+fmt*count)
    start = view.get('byteOffset',0) + accessor.get('byteOffset',0)
    stride = view.get('byteStride',size)
    return [struct.unpack_from('<'+fmt*count, binary, start+n*stride) for n in range(accessor['count'])]


def body(doc):
    return doc['meshes'][next(n['mesh'] for n in doc['nodes'] if n.get('name')=='FLEX_BODY_MESH')]['primitives']


def verify(src, dst, asset):
    base, b = load(src/(asset+'.glb'))
    after, data = load(dst/(asset+'.glb'))
    old_group = body(base)[2]
    parts = body(after)
    by_mat = {after['materials'][pr['material']]['name']:pr for pr in parts}
    old = values(base,b,old_group['indices'])
    remaining = values(after,data,parts[2]['indices'])
    panel = values(after,data,by_mat[LINER]['indices'])
    assert remaining[:340*3]+panel+remaining[340*3:]==old and len(panel)==948*3
    count=0
    for side in ['left','right']:
        lens=by_mat['MAT_FLEX_CHAMBER_LED_'+side.upper()+'_R09']
        material=after['materials'][lens['material']];info=material['extras']
        assert info['railSide']==side and material['extensions']['KHR_materials_emissive_strength']['emissiveStrength']>1
        source=values(after,data,parts[4]['attributes']['POSITION'])
        ixs=values(after,data,parts[4]['indices'])
        # The physical support plane was identified in the R08 extrusion.
        face_index=3446 if side=='left' else 3414
        triangle=[source[k[0]] for k in ixs[3*face_index:3*(face_index+1)]]
        normal=info['railNormal']
        def distance(p):
            return sum(normal[k]*(p[k]-triangle[0][k]) for k in range(3))
        assert max(abs(distance(p)) for p in triangle)<.0001
        xyz=values(after,data,lens['attributes']['POSITION'])
        assert all(.0014<distance(p)<.0034 for p in xyz)
        assert min(p[2] for p in xyz)>min(p[2] for p in triangle)
        assert max(p[2] for p in xyz)<max(p[2] for p in triangle)
        count+=len(values(after,data,lens['indices']))//3
    count+=len(values(after,data,by_mat['MAT_FLEX_LED_CHANNEL_R09']['indices']))//3
    assert count==288
    print(f'{asset}: 948 original liner faces preserved; two flush, opposed diffusers; +{count} triangles')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('models',type=Path,help='Built R09 models directory')
    args=parser.parse_args()
    baseline=Path(__file__).resolve().parents[2]/'models'
    for asset in sorted(HOSTS):
        verify(baseline,args.models,asset)
