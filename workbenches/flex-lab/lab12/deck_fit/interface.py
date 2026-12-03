"""Register wide outer-column inserts to the measured Flex host, in glTF millimetres."""
from pathlib import Path
import json
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'heater_shaker_master/Sources'))
from frame_surface import subdivide, stream
from standard_screw import sync_caddy
from shaker_glb import Replacements, values, worlds, compact_binary

sys.path.insert(0, str(HERE.parent/'caddies'))
from deck_mount import PLATE_THICKNESS, WIDE_LENGTH

LENGTH = WIDE_LENGTH
# 415-00388 registration is expressed relative to the D1 cutout in the bare host.
pattern = json.loads((HERE.parent/'bare_host/QA/receiver-pattern.json').read_text())
row = sorted(x + 1. for x, z in pattern['axesInBodyLocalXZMm'] if z == -43.)
AXES = np.array(row[:2])
PITCH = AXES[1] - AXES[0]
END_LAND = (LENGTH - PITCH) / 2
OUTLINE = AXES + [-END_LAND, END_LAND]
LEGACY_AXES = np.array([-107., 140.])
FRAME = {'STANDARD_CHASSIS_MESH', 'CADDY_TOP_FRAME_MESH', 'CADDY_DECK_FRAME_MESH'}
HARDWARE = {'CADDY_DECK_COUNTERSINKS_R12','CADDY_DECK_SOCKET_HEADS_R12','CADDY_DECK_SCREW_POSX_OPTIONAL'}
REVISION = 'wide_247_receiver_237p5_plate_6'


def frame_offset(x, z, bounds):
    # Move the original bore, U rim and shoulder together. Taper only the broad
    # flat web between them and the unchanged spring clips / switch cutout.
    dx = np.interp(x, [-101., -85., 125., 133.], [AXES[0]+107.,0.,0.,AXES[1]-140.])
    # Stand-off sockets near +X are separate from the centre saddle. Retain
    # their established X positions, blending over solid stock towards the ends.
    tip = np.clip((x-141.5)/2.8,0,1)
    away = np.clip((abs(z+43.)-10.)/5.,0,1)
    dx = np.where(x>125, dx*(1-away*(1-tip)), dx)
    for side, original, limit, corrected in zip((-1,1),LEGACY_AXES,bounds,OUTLINE):
        old_land = side*(limit-original)
        edge = side*(x-original)
        blend = np.clip((edge-3.12)/(old_land-3.12),0,1)
        dx += side*(END_LAND-old_land)*blend
    return dx


def center_axes():
    deck_path = HERE.parents[3]/'shared-data/deck/definitions/5/ot3_standard.json'
    cutouts = json.loads(deck_path.read_text())['locations']['cutouts']
    origin = next(c['position'][0] for c in cutouts if c['id']=='cutoutD2')
    return np.array(row[2:4]) - origin


def fit_center(doc, data, native_offset=None):
    revision = 'short_162_receiver_153_plate_6'
    existing = doc['asset'].get('extras', {}).get('deckInterface')
    if existing == revision:
        return doc, data
    if existing:
        raise ValueError(f'Unexpected original tile registration {existing}')
    offset_x, offset_z = native_offset or (0., 0.)
    node_name = 'FLEX_DECK_TILE_COL_2_MESH' if native_offset else 'STANDARD_CHASSIS_MESH'
    idx = next(i for i,n in enumerate(doc['nodes']) if n.get('name') == node_name)
    matrix = worlds(doc)[idx]
    linear = matrix[:3,:3]
    inverse = np.linalg.inv(linear)
    def canonical(pos):
        xyz = (pos @ linear.T + matrix[:3,3])*1000
        return xyz[:,0]-offset_x, xyz[:,2]-offset_z
    # The three-millimetre bore and its seat translate rigidly. The
    # remaining web takes up the half-millimetre shift on each side.
    delta = center_axes() - [-12.,140.]
    knots = np.array([-17.,-15.1,-6.,-2.,130.,134.,143.1,145.])
    shifts = np.array([0.,delta[0],delta[0],0.,0.,delta[1],delta[1],0.])
    out = Replacements(doc, data)
    count = 0
    for prim in doc['meshes'][doc['nodes'][idx]['mesh']]['primitives']:
        if native_offset and doc['materials'][prim['material']]['name'] != 'Car Paint':
            continue
        count += 1
        a = prim['attributes']
        attrs = {k:values(doc,data,v).astype(float) for k,v in a.items()}
        faces = values(doc,data,prim['indices']).reshape(-1,3)
        height = (attrs['POSITION'] @ linear.T + matrix[:3,3])[:,1]*1000
        attrs,faces = subdivide(attrs,faces,canonical,height,cuts=((0,knots),))
        x,_ = canonical(attrs['POSITION'])
        def shift(x):
            return np.interp(x,knots,shifts)
        attrs['POSITION'] += np.outer(shift(x)/1000,inverse[:,0])
        normal = attrs['NORMAL'] @ inverse
        normal[:,0] /= 1+(shift(x+.0001)-shift(x-.0001))/.0002
        normal = normal @ linear
        attrs['NORMAL'] = normal / np.maximum(np.linalg.norm(normal,axis=1,keepdims=True),1e-12)
        tri = attrs['POSITION'].astype('<f4').astype(float)[faces]*1000
        keep = np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)>2e-9
        used,indices = np.unique(faces[keep],return_inverse=True)
        for k,v in attrs.items():
            a[k] = stream(doc,out.data,a[k],v[used])
        prim['indices'] = stream(doc,out.data,prim['indices'],indices.reshape(-1,1),indices=True)
    if count != 1:
        raise ValueError(f'Expected one center plate, found {count}')
    doc['asset'].setdefault('extras',{})['deckInterface'] = revision
    return compact_binary(doc,out.data)


def registered_metadata(node):
    """Refresh existing interface annotations in the original asset coordinate system."""
    meta = dict(node.get('extras', {}))
    width = 106.
    if 'fdt_mating_footprint_mm' in meta:
        meta.update(fdt_mating_footprint_mm=f'{LENGTH:g},{width:g},{PLATE_THICKNESS:g}',
                    fdt_mating_bounds_mm=f'{OUTLINE[0]:g},-10,{-PLATE_THICKNESS:g} / {OUTLINE[1]:g},96,0',
                    fdt_hole_pitch_mm=float(PITCH),
                    fdt_source='Measured wide plate and 415-00388 deck receivers')
    if 'fdt_outline_reference' in meta and node.get('name')=='CADDY_TOP_FRAME_MESH':
        meta.update(fdt_outline_reference=f'Measured outer top frame: {LENGTH:g} x {width:g} mm.',
                    fdt_definition=f'Upper frame thickness {PLATE_THICKNESS:g} mm, referenced to deck top. Mounting hole pitch {PITCH:g} mm.')
    if 'fdt_nominal_caddy_outline_mm' in meta:
        meta['fdt_nominal_caddy_outline_mm']=f'{LENGTH:g},{width:g}; measured upper frame'
    return meta


def fit(doc, data, *, right=False, native_offset=None):
    if doc['asset'].get('extras',{}).get('deckInterface') == REVISION:
        if any(n.get('name') in FRAME-{'STANDARD_CHASSIS_MESH'} for n in doc['nodes']) and not doc['asset']['extras'].get('frameSurfaceRevision'):
            raise ValueError('Build revised surface from the unwarped source GLB')
        return doc, data
    if doc['asset'].get('extras',{}).get('deckInterface'):
        raise ValueError('Rebuild from the original unregistered model to preserve the hole pitch')
    world = worlds(doc)
    handed = -1 if right else 1
    pivot_x = 128. if right else 0.
    offset_x, offset_z = native_offset or (0.,0.)
    legacy = native_offset is not None
    out = Replacements(doc, data)
    frames = 0
    for idx, node in enumerate(doc['nodes']):
        name = node.get('name','')
        if 'extras' in node:
            node['extras'] = registered_metadata(node)
        m = world[idx]
        def canonical(points):
            p = (points @ m[:3,:3].T + m[:3,3])*1000
            return handed*(p[:,0]-offset_x-pivot_x), p[:,2]-offset_z
        if node.get('extras',{}).get('fdt_role')=='mounting_axis':
            x = handed*(m[0,3]*1000-pivot_x)
            side = np.argmin(abs(LEGACY_AXES-x))
            if abs(x-LEGACY_AXES[side]) > .02:raise ValueError((name,x))
            local = np.array(node['translation'])
            parent = next(i for i,n in enumerate(doc['nodes']) if idx in n.get('children',[]))
            local += np.linalg.solve(world[parent][:3,:3],[(AXES[side]-x)*handed/1000,0,0])
            node['translation']=local.tolist()
            meta=node['extras']
            # The original axis annotation is in caddy authoring coordinates,
            # including on the mirrored instance.
            meta['fdt_position_mm']=f'{AXES[side]:g},43,-5'
            meta['fdt_source']='415-00388 receiver axes and measured wide insert'
        is_frame = name in FRAME or (legacy and name.endswith('_MESH'))
        if not is_frame and name not in HARDWARE:continue
        for prim in doc['meshes'][node['mesh']]['primitives']:
            if legacy and doc['materials'][prim['material']]['name']!='Car Paint':continue
            a=prim['attributes']; pos=values(doc,data,a['POSITION']).astype(float)
            refine = name in {'CADDY_TOP_FRAME_MESH','CADDY_DECK_FRAME_MESH'}
            if refine:
                attrs={k:values(doc,data,v).astype(float) for k,v in a.items()}
                faces=values(doc,data,prim['indices']).reshape(-1,3)
                height=(pos@m[:3,:3].T+m[:3,3])[:,1]*1000
                attrs,faces=subdivide(attrs,faces,canonical,height)
                pos=attrs['POSITION'].copy()
            x,z=canonical(pos)
            if is_frame:
                frames += 1
                # The cast frame has a 4/6 mm asymmetric land in the previous
                # Heater-Shaker master. The ordinary and temperature inserts have 5/5.
                bounds=(-111.,146.) if name=='CADDY_TOP_FRAME_MESH' else (-112.,145.)
                dx=frame_offset(x,z,bounds)
                if 'NORMAL' in a:
                    # Inverse-transpose Jacobian of X'=X+dX(X,Z), in world space.
                    eps=.001
                    gx=(frame_offset(x+eps,z,bounds)-frame_offset(x-eps,z,bounds))/(2*eps)
                    gz=handed*(frame_offset(x,z+eps,bounds)-frame_offset(x,z-eps,bounds))/(2*eps)
                    source_normal=attrs['NORMAL'] if refine else values(doc,data,a['NORMAL']).astype(float)
                    n=source_normal @ np.linalg.inv(m[:3,:3])
                    n[:,0]/=(1+gx);n[:,2]-=gz*n[:,0]
                    n=n@m[:3,:3]; n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12)
                    if refine:attrs['NORMAL']=n
                    else:out.replace(a,'NORMAL',n)
            else:
                dx=np.where(x<0,AXES[0]-LEGACY_AXES[0],AXES[1]-LEGACY_AXES[1])
            pos+=np.outer(handed*dx/1000,np.linalg.inv(m[:3,:3])[:,0])
            if refine:
                attrs['POSITION']=pos
                t=pos.astype('<f4').astype(float)[faces]*1000
                areas=np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1)*.5
                faces=faces[areas>1e-9]
                used,inv=np.unique(faces,return_inverse=True)
                for k,v in attrs.items():
                    a[k]=stream(doc,out.data,a[k],v[used])
                prim['indices']=stream(doc,out.data,prim['indices'],inv.reshape(-1,1),indices=True)
                doc['asset'].setdefault('extras',{})['frameSurfaceRevision']=2
            else:
                out.replace(a,'POSITION',pos)
    if not frames:raise ValueError('Missing wide deck top')
    doc['asset'].setdefault('extras',{})['deckInterface']=REVISION
    return sync_caddy(*compact_binary(doc,out.data))


if __name__ == '__main__':
    import argparse
    from shaker_glb import read, write
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    column = parser.add_mutually_exclusive_group()
    column.add_argument('--center', action='store_true', help='Register the middle short tile')
    column.add_argument('--right', action='store_true', help='Use native column 3 coordinates')
    parser.add_argument('--native-offset', type=float, nargs=2, metavar=('X','Z'), help='Placement offset of legacy library mesh in mm')
    options = parser.parse_args()
    model = read(options.source)
    result = fit_center(*model,options.native_offset) if options.center else fit(*model,right=options.right,native_offset=options.native_offset)
    write(options.output,*result)
