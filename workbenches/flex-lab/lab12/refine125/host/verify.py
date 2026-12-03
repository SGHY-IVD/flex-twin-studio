"""Check emitted GLB geometry, local interfaces and animation binding against R12.4."""
import argparse
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np

LAB = Path(__file__).resolve().parents[3]
sys.path.insert(0,str(LAB))
from lab08.pack.build import capture_structure, read_glb
from lab09.build import validate_gltf
from lab10.enclosure.geometry import Frame, read
from lab11.wide.verify import ray_z, triangles
from lab12.refine125.host import surface as s

NARROW = {'R03/robot/flex_pipette_single':'PIPETTE_SINGLE_CHANNEL_MESH',
          'R03/robot/flex_pipette_8ch':'PIPETTE_EIGHT_CHANNEL_MESH'}
BRIDGE = 'R04/pipette/flex_96channel_mounting_plate'
GRIPPER = 'R03/robot/flex_gripper'
ASSETS = s.HOSTS | s.WIDE | NARROW.keys() | {BRIDGE, GRIPPER}


def groups(doc,data,mesh,selected):
    prims = [p for p in mesh['primitives'] if selected(doc['materials'][p['material']]['name'])]
    return triangles(doc,data,{'primitives':prims})


def local(tris,frame):
    return (tris-frame.origin) @ np.asarray((frame.right, frame.up, frame.normal)).T


def near(value,expected):
    assert abs(value-expected)<.000008, (value,expected)


def component_signature(doc,data,mesh):
    digest = sha256()
    for p in mesh['primitives']:
        name = doc['materials'][p['material']]['name']
        if name.startswith('R125_HOST_'):
            digest.update(name.encode())
            for key in sorted(p['attributes']):
                digest.update(read(doc,data,p['attributes'][key]).tobytes())
            digest.update(read(doc,data,p['indices']).tobytes())
    return digest.hexdigest()


def host(doc,data):
    body=s.mesh_at(doc,'FLEX_BODY_MESH')
    solid=groups(doc,data,body,lambda m:'INK_R10' not in m and m!='R125_HOST_PRINT_ATLAS')
    rear=local(solid,s.REAR)
    for x,w in s.r10.BAYS:
        near(ray_z(rear,x+.00012,.111).max(),-.034)
    raised=ray_z(rear,s.POWER_X+.00014,.157).max()
    lowered=ray_z(rear,s.POWER_X+.00014,.143).max()
    assert raised-lowered>.0018, (raised,lowered)
    inks=local(groups(doc,data,body,lambda m:m=='R125_HOST_PRINT_ATLAS'),s.REAR)
    near(ray_z(inks,.312,.2472).max(),.00048)
    old_print=local(groups(doc,data,body,lambda m:m=='MAT_FLEX_ENCLOSURE_INK_R10'),s.REAR)
    for u in (-.107,.107):
        assert not len(ray_z(old_print,u,.317))
    assert len(ray_z(old_print,.0,.195))
    # Two M12 shells hang from the roof, with a bore inside each raised collar.
    ceiling=Frame((s.r10.CENTER,s.r10.BAY_HIGH-.0024,s.r10.BACK+.0177),(-1,0,0),(0,0,-1))
    sockets=local(groups(doc,data,body,lambda m:m.startswith('R125_HOST_')),ceiling)
    for u in s.PORT_X[:2]:
        collar=ray_z(sockets,u+.0051,.00012)
        near(collar[(collar<.012)&(collar>0)].max(),.0076)
        hole=ray_z(sockets,u,.00012)
        near(hole[(hole<.012)&(hole>0)].max(),.0049)
    result=[component_signature(doc,data,body)]
    for side,datum in s.MOUNT_DATUM.items():
        mount=s.mesh_at(doc,'CARRIAGE_X_'+side+'_MOUNT_MESH')
        t=triangles(doc,data,mount)-datum
        for y in s.PIN_Y:
            near(ray_z(t,s.PIN_X+.00012,y+.00010).max(),.00412)
        for y in (.0015,-.0854):
            near(ray_z(t,-.032+.00012,y+.00010).max(),-.00165)
        pads = groups(doc,data,mount,lambda m:m=='R125_HOST_CONTACT')-datum
        # Two curved contact lands per visible row.
        rows = np.unique(np.round(pads[:,:,1],6))
        assert len(rows)==33 and len(pads)==88,(len(rows),len(pads))
        result.append(component_signature(doc,data,mount))
    return tuple(result)


def wide(doc,data):
    targets=[n for n in doc['nodes'] if n['name']=='IDENTIFICATION_PLATE'
             or n['name'].startswith(('IDENTITY_','LASER_MARK__'))]
    assert len(targets)==6
    for n in targets:
        name='R125_96_ID_PLATE' if n['name']=='IDENTIFICATION_PLATE' else 'R125_96_ID_INK'
        assert {doc['materials'][p['material']]['name'] for p in doc['meshes'][n['mesh']]['primitives']}=={name}
    plate=s.mesh_at(doc,'IDENTIFICATION_PLATE')
    return sha256(np.round(triangles(doc,data,plate),6).tobytes()).hexdigest()


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('r124_models',type=Path)
    cli.add_argument('--after',type=Path,help='Also verify generated geometry in a complete release')
    args=cli.parse_args()
    copies=[]; plates=set(); animations=0
    for aid in sorted(ASSETS):
        old,src=read_glb(args.r124_models/(aid+'.glb'))
        doc,data=s.apply(deepcopy(old),src,aid)
        validate_gltf(doc,data)
        assert capture_structure(old,src)==capture_structure(doc,data),aid
        again,same=s.apply(doc,data,aid)
        assert again is doc and same is data,aid
        if aid not in s.HOSTS|s.WIDE:
            assert doc==old and data==src,aid
        if args.after:
            doc,data=read_glb(args.after/(aid+'.glb'))
            validate_gltf(doc,data)
        if aid in s.HOSTS:
            copies.append(host(doc,data))
        if aid in s.WIDE or aid in {'room','R05/device/flex'}:
            plates.add(wide(doc,data))
        if aid in NARROW:
            mesh=s.mesh_at(doc,'R11_NARROW_FIXED_HOUSING')
            owner=next(n for n in doc['nodes'] if n['name']==NARROW[aid])
            t=triangles(doc,data,mesh)+owner['translation']
            for y in s.PIN_Y:
                floor=ray_z(t,s.PIN_X+.00012,y+.00010).min()
                near(floor-s.PIN_TIP,.00025)
        count=len(old.get('animations',[]))
        animations+=count
        print(f'{aid}   {count} animation clips')
    assert len(copies)==3 and len(set(copies))==1
    assert len(plates)==1
    print(f'{len(ASSETS)} assets, {animations} unchanged clips, three matching chassis copies, '
          'four matching wide-tool plates, four physical receiver bores and 0.25 mm guide-floor clearance.')


if __name__=='__main__':
    main()
