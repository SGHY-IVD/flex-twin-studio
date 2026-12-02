"""Seat the complete Flex assembly and its supported Stacker on the worktop."""
import math
from lab10.enclosure.geometry import accessor

MACHINE = {'R03/robot/flex_robot_base_deck_rim_r02', 'R05/device/flex', 'room'}
STACKER = 'R03/stacker/flex_stacker_gen1'
LIFT = .014
SOLE_Y = -.153
CENTRES = {'FL': (-.127, .035), 'FR': (.594, .035),
           'RL': (-.127, -.550), 'RR': (.594, -.550)}


def finish(doc, name, color, metal, roughness):
    material = {'name': name, 'pbrMetallicRoughness': {
        'baseColorFactor': [*color, 1], 'metallicFactor': metal, 'roughnessFactor': roughness}}
    doc['materials'].append(material)
    return len(doc['materials']) - 1


def turned(doc, data, profile, material):
    """Revolve a piecewise turned profile (radius, elevation in mm) about glTF Y."""
    positions, normals, indices = [], [], []
    sides = 32
    for (r0, h0), (r1, h1) in zip(profile, profile[1:]):
        height, growth = h1-h0, r1-r0
        length = math.hypot(height, growth)
        first = len(positions)
        for radius, height_mm in [(r0, h0), (r1, h1)]:
            for i in range(sides):
                theta = 2 * math.pi * i / sides
                c, s = math.cos(theta), math.sin(theta)
                positions.append((radius*c*.001, height_mm*.001, radius*s*.001))
                normals.append((height*c/length, -growth/length, height*s/length))
        for i in range(sides):
            a, b = first+i, first+(i+1) % sides
            if r0:
                indices.extend([a, a+sides, b])
            if r1:
                indices.extend([b, a+sides, b+sides])
    return {'attributes': {'POSITION': accessor(doc, data, positions),
                           'NORMAL': accessor(doc, data, normals)},
            'indices': accessor(doc, data, indices, indices=True), 'material': material}


def shared_mesh(doc, name, primitives):
    doc['meshes'].append({'name': name, 'primitives': primitives})
    return len(doc['meshes']) - 1


def place(doc, parent, name, mesh, xyz):
    child = len(doc['nodes'])
    doc['nodes'].append({'name': name, 'mesh': mesh, 'translation': list(xyz)})
    parent.setdefault('children', []).append(child)


def apply(doc, binary, asset_id):
    if asset_id not in MACHINE | {STACKER}:
        return doc, binary
    nodes = {n.get('name'): n for n in doc['nodes']}
    marker = 'R12_STACKER_FOOT_STEM_1' if asset_id == STACKER else 'R12_FLEX_FOOT_FL'
    if marker in nodes:
        return doc, binary
    data = bytearray(binary)
    metal = finish(doc, 'R12_SUPPORT_STEM_SATIN_STEEL', [.215, .229, .238], .82, .47)
    rubber = finish(doc, 'R12_SUPPORT_PAD_CHARCOAL', [.015, .016, .017], 0, .79)
    if asset_id == STACKER:
        # Preserve the R03 sole shape, move its bearing face, and bridge to the
        # original bottom cover. Work, plate and shuttle datums retain their frames.
        stem = shared_mesh(doc, 'R12_STACKER_ADJUSTERS', [turned(doc, data, [
            (0, 0), (5.3, 0), (5.3, 1.1), (3.5, 1.45),
            (3.5, 11.6), (5.6, 12), (5.6, 15.5), (0, 15.5)], metal)])
        tower = nodes['LOWER_TOWER']
        for i in range(1, 5):
            foot = nodes[f'SUPPORT_FOOT_{i}_MESH']
            foot['translation'][1] -= LIFT
            for primitive in doc['meshes'][foot['mesh']]['primitives']:
                primitive['material'] = rubber
            x, _, z = foot['translation']
            place(doc, tower, f'R12_STACKER_FOOT_STEM_{i}', stem, (x, -.1464, z))
    else:
        # The thin neck is visible in the manufacturer's front-quarter product media.
        pad = turned(doc, data, [(0, 0), (13.6, 0), (15, .65),
                                 (15.15, 2.1), (14.5, 8.4), (13.6, 9.85),
                                 (11.2, 10.45), (0, 10.45)], rubber)
        neck = turned(doc, data, [(0, 10.25), (7.1, 10.25), (7.1, 10.95),
                                  (5.3, 11.15), (5.3, 13.2), (8.1, 13.3),
                                  (8.1, 14.6), (0, 14.6)], metal)
        sole = shared_mesh(doc, 'R12_FLEX_LEVELING_FOOT', [pad, neck])
        for name, (x, z) in CENTRES.items():
            place(doc, nodes['FLEX_BODY'], f'R12_FLEX_FOOT_{name}', sole, (x, SOLE_Y, z))
        if asset_id == 'room':
            # The mount API inserts dynamic children in FLEX_LAB_DEVICE; its
            # installation parent is the only lift in the assembled room.
            nodes['FLEX_BENCH_INSTALLATION']['translation'][1] += LIFT
    doc['buffers'][0]['byteLength'] = len(data)
    return doc, bytes(data)
