"""Assign the Flex support coating by part and restore two STEP hardware details."""
from hashlib import sha256
from pathlib import Path

import numpy as np

from lab10.enclosure.geometry import accessor, read
from lab12.frame_alignment.surface import ASSETS, FRAME
from lab12.hardware_finishes.surface import coating
from lab12.supports.surface import turned


HERE = Path(__file__).resolve().parent
MARK = 'r125DeckStructure'
# Native R12.4 indices, identical in all three hosts. The R12.4 bake emits
# the 26 mounting blocks as one run between the main and rear/outer braces.
FRAME_INDICES = '6d3b0d7f7261713ef9af4524f214838996faa828451d931ef910b693901d7803'
BLOCK_START, BLOCK_END = 9028, 10036  # triangle offsets; see README


def cached_primitive(doc, data, packed, key, material, seat_rise=0.):
    vertices = packed[key + '_vertices']
    xyz = vertices[:, :3].copy()
    xyz[:, 1] += seat_rise
    return {'attributes': {'POSITION': accessor(doc, data, xyz),
                           'NORMAL': accessor(doc, data, vertices[:, 3:])},
            'indices': accessor(doc, data, packed[key + '_indices'], indices=True),
            'material': material}


def finish_structure(doc, data, mesh, silver):
    (source,) = mesh['primitives']
    idx = source['indices']
    faces = read(doc, data, idx).reshape(-1, 3)
    if sha256(faces.tobytes()).hexdigest() != FRAME_INDICES:
        raise ValueError('Deck-frame topology changed; remeasure the individual part boundaries')
    view_id = doc['accessors'][idx]['bufferView']
    view = doc['bufferViews'][view_id]
    if (sum(a.get('bufferView') == view_id for a in doc['accessors']) != 1
            or view['byteLength'] != faces.nbytes or 'byteStride' in view):
        raise ValueError('Deck index view is no longer dedicated to the frame')

    # Two draws share the original positions, normals and index allocation. Put
    # the keyed blocks last so the two silver runs use a single indexed draw.
    rails = np.concatenate([faces[:BLOCK_START], faces[BLOCK_END:]]).ravel()
    blocks = faces[BLOCK_START:BLOCK_END].ravel()
    offset = view.get('byteOffset', 0)
    data[offset:offset + faces.nbytes] = rails.tobytes() + blocks.tobytes()
    support = doc['accessors'][idx]
    support.update(count=len(rails), min=[int(rails.min())], max=[int(rails.max())])
    block_indices = len(doc['accessors'])
    doc['accessors'].append({**support, 'byteOffset': rails.nbytes, 'count': len(blocks),
                             'min': [int(blocks.min())], 'max': [int(blocks.max())]})
    mesh['primitives'] = [{**source, 'material': silver}, {**source, 'indices': block_indices}]


def apply(doc, binary, asset_id):
    if asset_id not in ASSETS:
        return doc, binary
    nodes = {n.get('name'): n for n in doc['nodes']}
    frame = doc['meshes'][nodes[FRAME]['mesh']]
    if frame.get('extras', {}).get(MARK):
        return doc, binary
    foot_ids = {nodes['R12_FLEX_FOOT_' + side]['mesh'] for side in ('FL', 'FR', 'RL', 'RR')}
    if len(foot_ids) != 1:
        raise ValueError('Expected the same adjustment-foot mesh on all four feet')
    foot = doc['meshes'][foot_ids.pop()]
    pad, hex_head = (primitive['material'] for primitive in foot['primitives'])
    data = bytearray(binary)
    silver = coating(doc, 'silver')
    finish_structure(doc, data, frame, silver)
    with np.load(HERE / 'details.npz', allow_pickle=False) as packed:
        # Outside the clipped backbone, the existing shell rim has its underside
        # at -8.0 mm versus the native brace top at -9.2 mm. Seat this part only.
        frame['primitives'].append(cached_primitive(doc, data, packed, 'short_brace', silver, .0012))
        # Radius/elevation (mm), from the cylindrical faces of 3137 PLASTIC BASE.
        # The underside has a real stepped bore and an annular contact patch.
        profile = [(5., 0.), (15., 0.), (15., 7.5), (12., 10.5), (3.15, 10.5),
                   (3.15, 7.6), (5., 7.6), (5., 0.)]
        foot['primitives'] = [turned(doc, data, profile, pad),
                              cached_primitive(doc, data, packed, 'foot_hex', hex_head)]
    frame.setdefault('extras', {})[MARK] = True
    doc['buffers'][0]['byteLength'] = len(data)
    return doc, bytes(data)
