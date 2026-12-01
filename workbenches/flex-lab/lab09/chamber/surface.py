"""Local R09 finishes for the Flex instrument's folded rear liner and clear windows."""
from copy import deepcopy
import hashlib
from io import BytesIO
import struct

from PIL import Image

# Weld-by-position on R08 finds a single, folded 948-triangle panel inside the
# black draw group. Guard its triangle range against a reordered source mesh.
SOURCE_INDEX_SHA256 = '585d2ff5ee397c1ed37723661727a29ae10a8094a345ea132936adbb0cf69169'
PANEL_START, PANEL_END = 340 * 3, 1288 * 3
LINER = 'MAT_FLEX_INTERIOR_LINER_R09'
HOSTS = {'room', 'R05/device/flex', 'R03/robot/flex_robot_base_deck_rim_r02'}


def append_view(doc, data, payload, target=None):
    data.extend(bytes(-len(data) % 4))
    view = {'buffer': 0, 'byteOffset': len(data), 'byteLength': len(payload)}
    if target is not None:
        view['target'] = target
    doc['bufferViews'].append(view)
    data.extend(payload)
    return len(doc['bufferViews']) - 1


def roughness_texture(doc, data, old_texture):
    texture = deepcopy(doc['textures'][old_texture])
    source = doc['images'][texture['source']]
    view = doc['bufferViews'][source['bufferView']]
    offset = view.get('byteOffset', 0)
    with Image.open(BytesIO(data[offset:offset + view['byteLength']])) as image:
        ao, rough, metal = image.convert('RGB').split()
        # Retain the original coating grain, while broadening the
        # specular lobe. This is an appearance estimate in scene lighting.
        rough = rough.point([min(255, round(174 + (g - 99) * .5)) for g in range(256)])
        output = BytesIO()
        Image.merge('RGB', (ao, rough, metal)).save(output, 'PNG', compress_level=9)
    doc['images'].append({'name': 'Flex_rear_liner_ORM_R09', 'mimeType': 'image/png',
                          'bufferView': append_view(doc, data, output.getvalue())})
    texture['source'] = len(doc['images']) - 1
    texture['name'] = 'Flex_rear_liner_ORM_R09'
    doc['textures'].append(texture)
    return len(doc['textures']) - 1


def split_liner(doc, data, body):
    black = body['primitives'][2]
    source = doc['accessors'][black['indices']]
    view = doc['bufferViews'][source['bufferView']]
    if source['componentType'] != 5123 or view.get('byteStride', 2) != 2:
        raise ValueError('The R08 Flex liner index layout has changed')
    base = view.get('byteOffset', 0) + source.get('byteOffset', 0)
    raw = data[base:base + source['count'] * 2]
    if hashlib.sha256(raw).hexdigest() != SOURCE_INDEX_SHA256:
        raise ValueError('The R08 Flex liner topology has changed; identify its folded panel again')

    original = doc['materials'][black['material']]
    if original['name'] != 'MAT_FLEX_BLACK_COAT_R06':
        raise ValueError('Unexpected material on Flex body group')
    finish = deepcopy(original)
    finish['name'] = LINER
    tex = finish['pbrMetallicRoughness']['metallicRoughnessTexture']
    tex['index'] = roughness_texture(doc, data, tex['index'])
    finish['extensions']['KHR_materials_clearcoat'].update(
        clearcoatFactor=.025, clearcoatRoughnessFactor=.55)
    finish['extras'].update(pbrFinishRevision='R09', finishProfile='Fine matte rear chamber liner')
    doc['materials'].append(finish)

    # Reuse every vertex, original UV set and triangle winding. Only the draw
    # partition changes. No nodes or animation targets are added or moved.
    panel = raw[PANEL_START * 2:PANEL_END * 2]
    surrounding = raw[:PANEL_START * 2] + raw[PANEL_END * 2:]
    panel_primitive = deepcopy(black)
    panel_primitive['material'] = len(doc['materials']) - 1
    for primitive, indices in ((black, surrounding), (panel_primitive, panel)):
        values = struct.unpack(f'<{len(indices)//2}H', indices)
        doc['accessors'].append({'bufferView': append_view(doc, data, indices, 34963),
                                 'componentType': 5123, 'count': len(values), 'type': 'SCALAR',
                                 'min': [min(values)], 'max': [max(values)]})
        primitive['indices'] = len(doc['accessors']) - 1
    body['primitives'].append(panel_primitive)


def add_rail_lights(doc, data, mesh):
    import math

    def material(name, color, roughness, extras, emission=False):
        value = {'name': name, 'pbrMetallicRoughness': {
            'baseColorFactor': [*color, 1], 'metallicFactor': 0, 'roughnessFactor': roughness},
            'extras': extras}
        if emission:
            value['emissiveFactor'] = [.94, .98, 1.]
            value['extensions'] = {'KHR_materials_emissive_strength': {'emissiveStrength': 2.6}}
            used = doc.setdefault('extensionsUsed', [])
            if 'KHR_materials_emissive_strength' not in used:
                used.append('KHR_materials_emissive_strength')
        doc['materials'].append(value)
        return len(doc['materials']) - 1

    housing = material('MAT_FLEX_LED_CHANNEL_R09', [.028, .032, .036], .57,
                       {'material_key': 'flex_chamber_led_bezel'})
    grouped = {housing: []}

    # The two planes are the long sloping faces of the original anodized
    # upper extrusions, in FLEX_BODY_MESH local metres, not the moving gantry.
    for side, x, sign in [('left', -.163275, 1), ('right', .62570, -1)]:
        center = (x, .627555, -.26349)
        n = (sign * .824, -.5666, 0)
        width_axis = (sign * .5666, .824, 0)
        def point(u, z, depth):
            return tuple(center[j] + width_axis[j]*u + n[j]*depth + (z if j == 2 else 0) for j in range(3))

        def rim(width, length, radius, height):
            ring = []
            for u, z, start in ((1, 1, 0),(-1, 1, 90),(-1,-1,180),(1,-1,270)):
                for k in range(4):
                    a = math.radians(start + k*30)
                    ring.append(point(u*(width/2-radius)+radius*math.cos(a),
                                      z*(length/2-radius)+radius*math.sin(a), height))
            return ring

        def face(which, a, b, c, desired):
            ab = [b[k]-a[k] for k in range(3)]
            ac = [c[k]-a[k] for k in range(3)]
            cross = [ab[1]*ac[2]-ab[2]*ac[1], ab[2]*ac[0]-ab[0]*ac[2], ab[0]*ac[1]-ab[1]*ac[0]]
            mag = math.sqrt(sum(v*v for v in cross))
            if sum(cross[k]*desired[k] for k in range(3)) < 0:
                b, c = c, b
                mag = -mag
            normal = tuple(v/mag for v in cross)
            grouped[which].extend((vertex, normal) for vertex in (a, b, c))

        lens = material('MAT_FLEX_CHAMBER_LED_'+side.upper()+'_R09', [.62, .67, .68], .38, {
            'material_key': 'flex_chamber_led_diffuser', 'railSide': side,
            'railCenter': list(point(0, 0, .0032)), 'railNormal': list(n),
            'railWidth': .014, 'railLength': .514, 'railEmission': 2.6,
            'source': 'Official Flex robot manual; envelope and strand dimensions visually estimated.'
        }, emission=True)
        grouped[lens] = []

        foot = rim(.022, .530, .0046, -.00015)
        lip = rim(.020, .528, .0043, .0016)
        seat = rim(.0146, .5146, .0032, .0016)
        diffuser = rim(.014, .514, .003, .0024)
        top = rim(.0124, .5124, .0022, .0032)
        for i, a in enumerate(foot):
            j = (i+1) % len(foot)
            outward = [a[k] + foot[j][k] - 2*center[k] for k in range(3)]
            for which, outer, inner, direction in ((housing, foot, lip, outward),
                    (housing, lip, seat, n), (housing, seat, diffuser, n), (lens, diffuser, top, n)):
                face(which, outer[i], outer[j], inner[j], direction)
                face(which, outer[i], inner[j], inner[i], direction)
            face(lens, top[i], top[j], point(0,0,.0032), n)

    for mid, vertices in grouped.items():
        # Indexed vertices keep the explicit flat normals of the milled rim.
        unique = list(dict.fromkeys(vertices))
        lookup = {value: i for i, value in enumerate(unique)}
        attributes = {}
        for k, name in enumerate(('POSITION', 'NORMAL')):
            values = [v[k] for v in unique]
            raw = b''.join(struct.pack('<3f', *xyz) for xyz in values)
            access = {'bufferView': append_view(doc, data, raw, 34962), 'componentType': 5126,
                      'count': len(unique), 'type': 'VEC3'}
            if name == 'POSITION':
                exact = list(struct.iter_unpack('<3f',raw))
                access.update(min=[min(v[i] for v in exact) for i in range(3)],
                              max=[max(v[i] for v in exact) for i in range(3)])
            doc['accessors'].append(access)
            attributes[name] = len(doc['accessors']) - 1
        raw = struct.pack(f'<{len(vertices)}H', *(lookup[v] for v in vertices))
        doc['accessors'].append({'bufferView': append_view(doc, data, raw, 34963), 'componentType': 5123,
                                 'count': len(vertices), 'type': 'SCALAR',
                                 'min': [0], 'max': [len(unique)-1]})
        mesh['primitives'].append({'attributes': attributes, 'material': mid,
                                   'indices': len(doc['accessors'])-1, 'mode': 4})


def apply(doc, binary, asset_id):
    if asset_id not in HOSTS or any(m.get('name') == LINER for m in doc.get('materials', [])):
        return doc, binary
    body = next(n for n in doc['nodes'] if n.get('name') == 'FLEX_BODY_MESH')
    data = bytearray(binary[:doc['buffers'][0]['byteLength']])
    mesh = doc['meshes'][body['mesh']]
    split_liner(doc, data, mesh)
    add_rail_lights(doc, data, mesh)
    doc['buffers'][0]['byteLength'] = len(data)
    return doc, bytes(data)
