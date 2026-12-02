"""Removable Flex chassis cable/exhaust panels. All distances are body-local metres."""
import math
import numpy as np

from lab10.enclosure.geometry import Frame, Hardware, accessor, read, rect, split, triangulate

SIDES = {'LEFT': (-.2037881, -1), 'RIGHT': (.6662119, 1)}
PORTS = {'FRONT': -.100, 'REAR': -.318}
HEIGHT = -.080
OPEN_W, OPEN_H = .199, .046
TAG = 'R12_SIDE_COVER_'


BACK_Z = -.60571194


def exterior_sheet(doc, data, mesh):
    """Separate the outside skin from the compound interior/exterior black draw."""
    black = mesh['primitives'][0]
    attrs = black['attributes']
    ids = read(doc, data, black['indices']).reshape(-1,3)
    pos = read(doc, data, attrs['POSITION'])
    rear = pos[ids,2].max(1) < BACK_Z+.00255
    if not (390 < rear.sum() < 550):
        raise ValueError('Unexpected rear sheet topology')
    black['indices'] = accessor(doc,data,ids[~rear].ravel(),indices=True)
    used, compact = np.unique(ids[rear].ravel(),return_inverse=True)
    outside = {k:accessor(doc,data,read(doc,data,i)[used]) for k,i in attrs.items()}
    mesh['primitives'].append({'attributes':outside, 'material':black['material'],
                               'indices':accessor(doc,data,compact,indices=True)})

def retire_blocks(doc, data, prim):
    """R11 used four cuboids in the main black finish. Identify their closed envelopes."""
    ids = read(doc, data, prim['indices']).reshape(-1, 3)
    t = read(doc, data, prim['attributes']['POSITION'])[ids]
    keep = np.ones(len(t), dtype=bool)
    for wall, sign in SIDES.values():
        for z in (-.097084, -.30294):
            within = ((np.abs(t[:, :, 0] - (wall - sign * .0012)).max(1) < .0021) &
                      (np.abs(t[:, :, 1] + .073).max(1) < .0221) &
                      (np.abs(t[:, :, 2] - z).max(1) < .0972))
            if within.sum() != 12:
                raise ValueError('Unexpected legacy cable panel topology')
            keep &= ~within
    prim['indices'] = accessor(doc, data, ids[keep].ravel(), indices=True)


def pierce_sides(doc, data, mesh):
    """Cut both skins of the white sheet; keep the existing internal support and each UV set."""
    src = mesh['primitives'][1]
    cols = {k: read(doc, data, ai) for k, ai in src['attributes'].items()}
    keys = ['POSITION', *(k for k in cols if k not in ('POSITION', 'TANGENT'))]
    full = np.column_stack([cols[k] for k in keys])
    ids = read(doc, data, src['indices']).reshape(-1, 3)
    t = cols['POSITION'][ids]
    kept = np.ones(len(ids), dtype=bool)
    fragments = []
    for wall, sign in SIDES.values():
        plane = np.abs(t[:, :, 0] - (wall-sign*.0005)).max(1) < .00051
        in_y = (t[:, :, 1].max(1) > HEIGHT-OPEN_H/2) & (t[:, :, 1].min(1) < HEIGHT+OPEN_H/2)
        touched = set()
        for i in np.flatnonzero(plane & in_y):
            polygons = [full[ids[i]].astype(float)]
            for label, z in PORTS.items():
                if t[i,:,2].max() <= z-OPEN_W/2 or t[i,:,2].min() >= z+OPEN_W/2:
                    continue
                remaining = []
                for poly in polygons:
                    inner, outside = list(poly), []
                    for axis, bound, direction in ((2,z-OPEN_W/2,1), (2,z+OPEN_W/2,-1),
                                                   (1,HEIGHT-OPEN_H/2,1), (1,HEIGHT+OPEN_H/2,-1)):
                        inner, clipped = split(inner, axis, bound, direction)
                        if len(clipped) >= 3:
                            outside.append(clipped)
                        if len(inner) < 3:
                            break
                    if len(inner) < 3:
                        remaining.append(poly)
                    else:
                        touched.add(label)
                        kept[i] = False
                        remaining.extend(outside)
                polygons = remaining
            if not kept[i]:
                for poly in polygons:
                    for face in triangulate(poly):
                        a, b, c = [v[:3] for v in face]
                        if np.linalg.norm(np.cross(b-a,c-a)) > 1e-12:
                            fragments.extend(face)
        if touched != set(PORTS):
            raise ValueError('Cable panel openings missed the white chassis skin')
    # Keep the clipped fragments in the same draw as the original side sheet.
    # Splitting them would make the room assign two environments to one white finish.
    vertices = np.array(fragments)
    off = 0
    for key in keys:
        width = cols[key].shape[1]
        array = vertices[:,off:off+width]
        off += width
        if key == 'NORMAL':
            array = array / np.linalg.norm(array, axis=1)[:,None]
        src['attributes'][key] = accessor(doc, data, np.concatenate([cols[key],array]))
    if 'TANGENT' in cols:
        raise ValueError('Unexpected tangent source on R11 white coat')
    new_ids = np.arange(len(vertices),dtype=np.uint32)+len(cols['POSITION'])
    src['indices'] = accessor(doc,data,np.r_[ids[kept].ravel(),new_ids],indices=True)


def draw_pad(hardware, f, u):
    # The small step at the perimeter catches a shallow highlight. The two pad faces
    # have a real open finger recess between them where the substrate steps inward.
    color = (39,39,38)
    base = rect(u, 0, .0975, .0461, .0042)
    top = rect(u, 0, .0959, .0445, .0037)
    hardware.join(f, 'polymer', base,.0004,base,.0018,(29,29,28))
    hardware.join(f, 'polymer', base,.0018,top,.0026,(44,44,43))
    hardware.fill(f, 'polymer', top,.0026,color)


def cover_mesh(doc, data, mat):
    f = Frame((0,0,0),(1,0,0),(0,1,0))
    h = Hardware()
    outer = rect(0,0,.204,.049,.005)
    skirt = rect(0,0,.198,.044,.0045)
    h.fill(f,'polymer',list(reversed(skirt)),-.0031,(31,31,30))
    h.join(f,'polymer',skirt,-.0031,outer,.0004,(36,36,35))
    h.fill(f,'polymer',outer,.0004,(23,23,22))
    for u in (-.051,.051):
        draw_pad(h,f,u)
    for v in (-.0172,.0172):
        tab = rect(0,v,.010,.0118,.0011)
        crown = rect(0,v,.009,.011,.0009)
        h.join(f,'polymer',tab,.00042,crown,.00198,(33,33,32))
        h.fill(f,'polymer',crown,.00198,(41,41,40))
    mesh = {'name':'Flex removable side panel R12','primitives':[]}
    h.emit(doc,data,mesh,{'polymer':mat})
    doc['meshes'].append(mesh)
    return len(doc['meshes'])-1


def attach_covers(doc, data, body, mesh):
    mat = len(doc['materials'])
    doc['materials'].append({'name':'MAT_FLEX_SIDE_COVER_MOLDED_R12',
                             'pbrMetallicRoughness':{'baseColorFactor':[1,1,1,1], 'metallicFactor':0,
                                                     'roughnessFactor':.72}})
    common = cover_mesh(doc,data,mat)
    jambs = Hardware()
    for side,(wall,sign) in SIDES.items():
        for position,z in PORTS.items():
            origin = [wall,HEIGHT,z]
            f = Frame(origin,(0,0,-sign),(0,1,0))
            # The rounded opening is formed by an opaque rolled edge around a true
            # aperture; there is no filled polygon behind the removable assembly.
            outer = rect(0,0,OPEN_W+.0018,OPEN_H+.0018,.0006)
            opening = rect(0,0,OPEN_W-.003,OPEN_H-.003,.0042)
            jambs.join(f,'polymer',outer,.00028,opening,.00028,(49,49,48))
            jambs.join(f,'polymer',opening,.00028,opening,-.0026,(35,35,34))
            jambs.join(f,'polymer',opening,-.0026,outer,-.0026,(39,39,38))
            index = len(doc['nodes'])
            name = TAG+side+'_'+position
            doc['nodes'].append({'name':name,'mesh':common,'translation':origin,
                 'rotation':[0,sign*math.sqrt(.5),0,math.sqrt(.5)],
                 'extras':{'flexSideCover':{'side':side.lower(),'position':position.lower(),
                            'removalAxis':[sign,0,0], 'role':'cable-and-exhaust-access'}}})
            body.setdefault('children',[]).append(index)
    jambs.emit(doc,data,mesh,{'polymer':mat})


def apply(doc, binary, asset_id):
    targets = [n for n in doc.get('nodes',[]) if n.get('name') == 'FLEX_BODY_MESH']
    if not targets or any(n.get('name','').startswith(TAG) for n in doc['nodes']):
        return doc, binary
    if len(targets) != 1:
        raise ValueError('Ambiguous Flex body in '+asset_id)
    body = targets[0]
    mesh = doc['meshes'][body['mesh']]
    data = bytearray(binary)
    retire_blocks(doc,data,mesh['primitives'][0])
    exterior_sheet(doc,data,mesh)
    pierce_sides(doc,data,mesh)
    attach_covers(doc,data,body,mesh)
    doc['buffers'][0]['byteLength'] = len(data)
    return doc,bytes(data)
