"""Build the R5 assembly and standalone body/caddy from each accepted R4 GLB.

    python update_r5.py --r4-lod0 HS_GEN1_R4_LOD0.glb --r4-lod1 HS_GEN1_R4_LOD1.glb --out final

The animated jaw transform is part of the public interface. Its native rest
quaternion remains identity. The physical closed pose is baked into the four
rigid jaw-mounted meshes; shortening the opening curve preserves full travel.
Units are metres in glTF and degrees around local +Z in the motion record.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from shaker_glb import Replacements, compact_binary, descendants, locate, part, read, values, worlds, write

PREFIX = 'Flex_Heater_Shaker_GEN1'
R4_SHA = [
    '96cbad1416bac7062827fa620e96607581703e90e7b225574a79a1d544cbd07b',
    'c310cc61e8806088eac6a96f649685744a7450d0db74ddbef33ff932a13e3f91',
]
JAW = 'LATCH_INBOARD_JAW'
CLOSED_DEG = -3.603417852
JAW_MESHES = {
    'LATCH_INBOARD_RAIL_MESH', 'LATCH_INBOARD_PIN_01_MESH',
    'LATCH_INBOARD_PIN_02_MESH', 'SHAKER_INBOARD_JAW_NECK',
}
TRACKS = {'R10_HS_Latch_Open', 'R10_HS_Latch_Close'}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def patch_jaw(doc, data):
    jaw = locate(doc, JAW)
    world = worlds(doc)
    local_rotate = np.eye(4)
    local_rotate[:3, :3] = Rotation.from_euler('z', CLOSED_DEG, degrees=True).as_matrix()
    nodes = doc['nodes']
    affected = [i for i in descendants(doc, jaw) if 'mesh' in nodes[i]]
    if {nodes[i]['name'] for i in affected} != JAW_MESHES:
        raise ValueError('Unexpected jaw attachments')
    target = Replacements(doc, data)
    jaw_inverse = np.linalg.inv(world[jaw])
    for i in affected:
        n = nodes[i]
        if sum(other.get('mesh') == n['mesh'] for other in nodes) != 1:
            raise ValueError(f"Unexpected instance of {n['name']}")
        child = jaw_inverse @ world[i]
        transform = np.linalg.inv(child) @ local_rotate @ child
        linear = transform[:3,:3]
        if not np.allclose(linear.T @ linear, np.eye(3), atol=1e-9):
            raise ValueError(f"Jaw child has non-rigid inherited transforms: {n['name']}")
        for prim in doc['meshes'][n['mesh']]['primitives']:
            if 'targets' in prim or 'TANGENT' in prim['attributes']:
                raise ValueError('Unexpected animated vertex or tangent attributes on rigid jaw')
            attr = prim['attributes']
            p = values(doc, data, attr['POSITION'])
            normal = values(doc, data, attr['NORMAL'])
            target.replace(attr, 'POSITION', p @ linear.T + transform[:3,3])
            target.replace(attr, 'NORMAL', normal @ linear.T)

    motion = doc['scenes'][doc['scene']]['extras']['fdt_module_motion']
    mechanism, = [m for m in motion['mechanisms'] if m['id'] == 'labware-latch']
    full_open_deg = mechanism['openRotationDegrees'][JAW]
    travel = full_open_deg - CLOSED_DEG
    seen = set()
    for animation in doc['animations']:
        for channel in animation['channels']:
            if channel['target'].get('node') != jaw:
                continue
            if animation['name'] not in TRACKS or channel['target']['path'] != 'rotation':
                raise ValueError('Unknown public animation on inboard jaw')
            sampler = animation['samplers'][channel['sampler']]
            if sampler.get('interpolation', 'LINEAR') != 'LINEAR':
                raise ValueError('Only linear quaternion interpolation is expected')
            old = values(doc, data, sampler['output']).astype(float)
            if np.max(np.abs(old[:, :2])) > 1e-8 or np.min(old[:, 3]) <= 0:
                raise ValueError('Expected shortest-arc local-Z jaw rotations')
            radians = 2 * np.arctan2(old[:, 2], old[:, 3])
            extent = np.min(radians)
            if abs(np.rad2deg(extent) - full_open_deg) > 1e-5 or np.max(np.abs(radians)) <= 0:
                raise ValueError('Animation disagrees with original full-open mechanism')
            progress = radians / extent
            half = np.deg2rad(travel) * progress * 0.5
            revised = np.zeros_like(old)
            revised[:, 2], revised[:, 3] = np.sin(half), np.cos(half)
            target.replace(sampler, 'output', revised)
            seen.add(animation['name'])
    if seen != TRACKS:
        raise ValueError('Missing opening or closing channel')
    mechanism.update(
        basis=('The fixed placement datum locates the nominal adapter and full-skirt plate. '
               'The inboard wing closes at first contact with the registered plate mesh. '
               'The outboard jaw uses its existing closed datum. The physical full-open geometry '
               'is retained. These angles describe the digital reference assembly.'),
        closedOffsetFromR4Degrees={JAW:CLOSED_DEG, 'LATCH_OUTBOARD_JAW':0.0},
    )
    mechanism['openRotationDegrees'][JAW] = travel
    doc['asset']['extras'].update(fdtShakerPhotoRevision=5, fdtShakerLoadedClosureR5=1)
    return doc, target.data


def build(inputs, output):
    from shaker_slot_r5 import apply as patch_slot
    output.mkdir(parents=True, exist_ok=True)
    paths = []
    for level, source in enumerate(inputs):
        if sha(source) != R4_SHA[level]:
            raise ValueError(f'LOD{level} does not match the released R4 input: {source}')
        doc, data = read(source)
        doc, data = patch_slot(doc, data)
        doc, data = patch_jaw(doc, data)
        doc, data = compact_binary(doc, data)
        dest = output / f'{PREFIX}_LOD{level}.glb'
        write(dest, doc, data)
        paths.append(dest)
        for name in ['Caddy', 'Module']:
            sub, blob = part(doc, data, name)
            dest = output / f'{PREFIX}_{name}_LOD{level}.glb'
            write(dest, sub, blob)
            paths.append(dest)
    return paths


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--r4-lod0', type=Path, required=True)
    p.add_argument('--r4-lod1', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    files = build((args.r4_lod0, args.r4_lod1), args.out)
    print(json.dumps({f.name:{'bytes':f.stat().st_size, 'sha256':sha(f)} for f in files}, indent=2))
