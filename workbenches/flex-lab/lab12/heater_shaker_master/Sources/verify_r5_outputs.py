"""Independently compare R4/R5 published geometry, actual full-open poses and four derivatives.

    python verify_r5_outputs.py --r4-lod0 HS_GEN1_R4_LOD0.glb --r4-lod1 HS_GEN1_R4_LOD1.glb --r5 final --out outputs-report.json

The contact solver and the moving-slot section checks run separately. This
program verifies all other surfaces and interfaces, and evaluates the two
endpoints from actual glTF triangle vertices and quaternion keyframes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from shaker_glb import locate, part, read, values, worlds

INBOARD = 'LATCH_INBOARD_JAW'
REBUILT = {'SHAKER_CARRIER_MESH', 'SHAKER_MOVING_PLATFORM_RIM'}
JAW = {'LATCH_INBOARD_RAIL_MESH', 'LATCH_INBOARD_PIN_01_MESH',
       'LATCH_INBOARD_PIN_02_MESH', 'SHAKER_INBOARD_JAW_NECK'}
CLOSED = -3.603417852
GUIDES = {'CADDY_SWITCH_ACTUATOR_MESH','CADDY_SWITCH_LEVER_MESH',
          'CADDY_SWITCH_CONTACT_FOOT_R12','R125_CADDY_POWER_SYMBOL'}


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def same(a, b, detail):
    require(a == b, detail)


def image_content(doc, binary):
    result = []
    for image in doc['images']:
        metadata = {k:v for k,v in image.items() if k != 'bufferView'}
        v = doc['bufferViews'][image['bufferView']]
        start = v.get('byteOffset', 0)
        digest = hashlib.sha256(binary[start:start + v['byteLength']]).hexdigest()
        result.append((metadata, digest))
    return result


def triangle_count(doc):
    return sum(doc['accessors'][p['indices']]['count']//3 for n in doc['nodes'] if 'mesh' in n
               for p in doc['meshes'][n['mesh']]['primitives'])


def arrays(doc, binary, prim):
    result = {'indices':values(doc, binary, prim['indices'])}
    result.update((name, values(doc, binary, num)) for name, num in prim['attributes'].items())
    for i, target in enumerate(prim.get('targets', [])):
        result.update((f'morph{i}/{name}', values(doc, binary, num)) for name, num in target.items())
    return result


def curves(doc, data):
    result = {}
    for a in doc.get('animations', []):
        for c in a['channels']:
            s = a['samplers'][c['sampler']]
            id_ = a['name'], doc['nodes'][c['target']['node']]['name'], c['target']['path']
            result[id_] = (s.get('interpolation', 'LINEAR'), values(doc,data,s['input']), values(doc,data,s['output']))
    return result


def rz(angle):
    return Rotation.from_euler('z', angle, degrees=True).as_matrix()


def track_degrees(q):
    require(np.all(q[:,:2] == 0), 'Off-axis rotation')
    return np.rad2deg(2*np.arctan2(q[:,2].astype(float), q[:,3].astype(float)))


def track_check(old, new):
    same(old.keys(),new.keys(),'Animations, targets or paths changed')
    modified = []
    for k in old:
        a,t,v = old[k]
        aa,tt,vv = new[k]
        require(a == aa and np.array_equal(t,tt), f'Animation keytimes or interpolation changed at {k}')
        if k[1] != INBOARD:
            require(np.array_equal(v,vv), f'Unregistered track changes at {k}')
            continue
        old_degrees, new_degrees = track_degrees(v), track_degrees(vv)
        ratio = (old_degrees.min() - CLOSED) / old_degrees.min()
        require(np.max(np.abs(new_degrees - ratio*old_degrees)) < 2e-6, f'Jaw progression changed at {k}')
        modified.append(k[0])
    if old:
        same(set(modified), {'R10_HS_Latch_Open','R10_HS_Latch_Close'}, 'Incomplete inboard retiming')
        open_key = ('R10_HS_Latch_Open',INBOARD,'rotation')
        close_key = ('R10_HS_Latch_Close',INBOARD,'rotation')
        require(np.max(np.abs(new[open_key][2] - new[close_key][2][::-1])) < 2e-7,
                'Open and close are not inverses')
        return float(track_degrees(old[open_key][2]).min()), float(track_degrees(new[open_key][2]).min())
    return None, None


def check_motion_metadata(before, after):
    same(before.keys(), after.keys(), 'Scene fields changed')
    same({k:v for k,v in before.items() if k!='extras'},
         {k:v for k,v in after.items() if k!='extras'}, 'Scene roots or name changed')
    ex, ey = before['extras'], after['extras']
    same({k:v for k,v in ex.items() if k!='fdt_module_motion'},
         {k:v for k,v in ey.items() if k!='fdt_module_motion'}, 'Scene source changed')
    if 'fdt_module_motion' not in ex:
        require('fdt_module_motion' not in ey, 'Empty caddy received module motion')
        return
    mx, my = ex['fdt_module_motion'], ey['fdt_module_motion']
    same({k:v for k,v in mx.items() if k!='mechanisms'},{k:v for k,v in my.items() if k!='mechanisms'},
         'Published actions or initial state changed')
    for a,b in zip(mx['mechanisms'],my['mechanisms'],strict=True):
        if a['id']!='labware-latch':
            same(a,b,'Unrelated mechanism changed')
        else:
            keys={'openRotationDegrees','basis','closedOffsetFromR4Degrees'}
            same({k:v for k,v in a.items() if k not in keys},{k:v for k,v in b.items() if k not in keys},
                 'Unrelated latch mechanism fields changed')
            e=a['openRotationDegrees'].copy();e[INBOARD]-=CLOSED
            same(e,b['openRotationDegrees'],'Incorrect public swing')
            same(b['closedOffsetFromR4Degrees'],{INBOARD:CLOSED,'LATCH_OUTBOARD_JAW':0.},'Incorrect seated offset')


def compare(old, new, branch):
    a,ab=old
    b,bb=new
    for key in ['nodes','materials','textures','samplers','extensions','extensionsUsed']:
        same(a[key],b[key],f'{branch} changed {key}')
    same(image_content(a,ab),image_content(b,bb),f'{branch} image content or MIME types changed')
    same(a['scene'],b['scene'],'Default scene index changed')
    for s,t in zip(a['scenes'],b['scenes'],strict=True):
        check_motion_metadata(s,t)
    cur_old,cur_new=curves(a,ab),curves(b,bb)
    qold,qnew = track_check(cur_old,cur_new)
    wold,wnew=worlds(a),worlds(b)
    pivot=wold[locate(a,INBOARD)][:3,3] if qold is not None else None
    touched, unchanged, counted, guides = set(), 0, 0, set()
    rest_errors,open_errors,normal_errors=[],[],[]
    for i,n in enumerate(a['nodes']):
        if 'mesh' not in n:
            continue
        name=n['name']
        x,y=a['meshes'][n['mesh']],b['meshes'][n['mesh']]
        same({k:v for k,v in x.items() if k!='primitives'},{k:v for k,v in y.items() if k!='primitives'},
             f'Mesh metadata changed on {name}')
        if y.get('extras',{}).get('targetNames')==['ModuleSupported']:
            guides.add(name)
            weight=[0.0 if branch=='Caddy' else 1.0]
            same((n['weights'],y['weights']),(weight,weight),f'Incorrect guide state at {name}')
        for op,np_ in zip(x['primitives'],y['primitives'],strict=True):
            counted+=1
            ignore={'attributes','indices','targets'}
            same({k:v for k,v in op.items() if k not in ignore},{k:v for k,v in np_.items() if k not in ignore},
                 f'Material/variant or mode changed on {name}')
            source,updated=arrays(a,ab,op),arrays(b,bb,np_)
            same(source.keys(),updated.keys(),f'Attributes changed on {name}')
            differences={k for k in source if not np.array_equal(source[k],updated[k])}
            if not differences:
                unchanged+=1
                continue
            touched.add(name)
            if name in REBUILT:
                require(differences <= {'POSITION','TEXCOORD_0','TEXCOORD_1'},
                        f'Non-position/UV change in slot at {name}')
                pos, newpos = source['POSITION'], updated['POSITION']
                require(pos.shape == newpos.shape and np.array_equal(pos[:,1:],newpos[:,1:]),
                        f'Slot height, length or vertex count changed at {name}')
                changed = pos[:,0] != newpos[:,0]
                original = (pos @ wold[i][:3,:3].T + wold[i][:3,3]) * 1000
                xs, zs = original[changed,0], original[changed,2]
                dx = (newpos[changed,0] - pos[changed,0])*1000
                outboard, inboard = (xs > 2.) & (xs < 5.5), (xs > 122.) & (xs < 126.)
                require(np.all(outboard | inboard) and zs.min()>-71. and zs.max()<-15.,
                        f'Geometry outside the two slot return bands changed at {name}')
                require(np.all(dx[outboard]<0) and np.all(dx[inboard]>0)
                        and abs(dx.min()+4.)<1e-4 and abs(dx.max()-4.61)<1e-4,
                        f'Slot faces did not extend to the surveyed lands at {name}')
                for uv in ['TEXCOORD_0','TEXCOORD_1']:
                    require(np.array_equal(source[uv][~changed],updated[uv][~changed]),
                            f'Surface UV changed away from the slot at {name}')
                continue
            require(name in JAW and differences <= {'POSITION','NORMAL'},f'Unregistered change {name}: {differences}')
            old_world=source['POSITION']@wold[i][:3,:3].T+wold[i][:3,3]
            new_world=updated['POSITION']@wnew[i][:3,:3].T+wnew[i][:3,3]
            expected=(old_world-pivot) @ rz(CLOSED).T + pivot
            error=np.linalg.norm(expected-new_world,axis=1)
            rest_errors.append(float(error.max()*1000))
            pold=(old_world-pivot) @ rz(qold).T
            pnew=(new_world-pivot) @ rz(qnew).T
            open_errors.append(float(np.linalg.norm(pold-pnew,axis=1).max()*1000))
            normals=source['NORMAL'] @ wold[i][:3,:3].T @ rz(CLOSED).T
            updated_normals=updated['NORMAL'] @ wnew[i][:3,:3].T
            normal_errors.append(float(np.linalg.norm(normals-updated_normals,axis=1).max()))
    same(touched,JAW|REBUILT if branch!='Caddy' else set(),'Wrong set of updated meshes')
    same(guides,GUIDES if branch!='Module' else set(), 'Missing guide shape or wrong branch')
    require(max(rest_errors+open_errors+[0]) < .00002, 'Closed or fully open geometry mismatched by over 20 nanometres')
    require(max(normal_errors+[0]) < 2e-7,'Jaw normals failed rigid transform')
    anchors=sum('ANCHOR' in n['name'] for n in b['nodes'])
    return {'nodes':len(b['nodes']), 'anchorsAndGroups':anchors,'primitivesInstanced':counted,
            'unmodifiedPrimitives':unchanged,'changedMeshes':sorted(touched),'instancedTriangles':triangle_count(b),
            'unchangedMaterialDefinitions':len(b['materials']),'unchangedImagePayloads':len(b['images']),
            'guideShapes':len(guides),'animationChannels':len(cur_new),'orbitKeys':max([len(v[1]) for k,v in cur_new.items()
                     if k[0]=='R10_HS_Orbit'] or [0]),'maxClosedVertexDeviationMm':max(rest_errors+[0]),
            'maxFullOpenVertexDeviationMm':max(open_errors+[0]),'maxNormalizedNormalDeviation':max(normal_errors+[0]),
            'inboardFullOpenFromR4Degrees':qold,'inboardFullOpenFromR5Degrees':qnew}


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--r4-lod0',type=Path,required=True);cli.add_argument('--r4-lod1',type=Path,required=True)
    cli.add_argument('--r5',type=Path,required=True);cli.add_argument('--out',type=Path)
    args=cli.parse_args()
    result={}
    for level,source in enumerate([args.r4_lod0,args.r4_lod1]):
        before=read(source)
        for name in ['Assembly','Module','Caddy']:
            key='' if name=='Assembly' else name+'_'
            path=args.r5/f'Flex_Heater_Shaker_GEN1_{key}LOD{level}.glb'
            old=before if name=='Assembly' else part(*before,name)
            report=compare(old,read(path),name)
            report.update(bytes=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            result[path.name]=report
    text=json.dumps(result,indent=2,allow_nan=False)
    if args.out:
        args.out.write_text(text+'\n')
    print(text)


if __name__=='__main__':
    main()
