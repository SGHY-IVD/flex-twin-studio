"""Measure the existing complete machine in the same body-local frame as the STEP."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from lab08.pack.build import read_glb
from lab10.enclosure.geometry import read
from lab12.frame_alignment.verify_fit import world_matrices


def register(path):
    doc, data = read_glb(path)
    world = world_matrices(doc)
    nodes = doc['nodes']
    names = {node.get('name'): i for i, node in enumerate(nodes)}
    inverse = np.linalg.inv(world[names['FLEX_BODY_MESH']])

    def points(index):
        node = nodes[index]
        transform = inverse @ world[index]
        for primitive in doc['meshes'][node['mesh']]['primitives']:
            xyz = read(doc, data, primitive['attributes']['POSITION'])
            yield primitive, 1000 * (xyz @ transform[:3, :3].T + transform[:3, 3])

    # The largest silver vertical planes recover the actual skins. A global
    # enclosure AABB would be set by access-panel clips, printed marks or ears.
    by_area = Counter()
    for primitive, xyz in points(names['FLEX_BODY_MESH']):
        if doc['materials'][primitive['material']]['name'] != 'R124_HARDWARE_SILVER':
            continue
        indices = read(doc, data, primitive['indices']).reshape(-1, 3)
        triangles = xyz[indices]
        triangles = triangles[np.ptp(triangles[:, :, 0], axis=1) < .002]
        cross = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
        for x, size in zip(triangles[:, :, 0].mean(1).round(3), np.linalg.norm(cross, axis=1) / 2):
            by_area[x] += size
    outer_planes = sorted(value for value, _ in by_area.most_common(2))
    panes = {}
    for name in ('FRONT_DOOR_CLEAR_PC_UPPER', 'FRONT_DOOR_CLEAR_PC_LOWER', 'WINDOW_L_UPPER',
                 'WINDOW_L_LOWER', 'WINDOW_R_UPPER', 'WINDOW_R_LOWER', 'TOP_TRANSPARENT_ACCESS_PANEL'):
        xyz = np.vstack([p for _, p in points(names[name])])
        panes[name] = np.round([xyz.min(0), xyz.max(0)], 3).tolist()
    anchors = {}
    for i, node in enumerate(nodes):
        tag = node.get('extras', {}).get('fdt_instance_id', '')
        if tag.startswith('tile_') or node.get('name') in {
                'FRONT_LOWER_DOOR_HINGE_AXIS_ANCHOR', 'FRONT_UPPER_DOOR_HINGE_AXIS_ANCHOR',
                'R12_FLEX_FOOT_FL', 'R12_FLEX_FOOT_FR', 'R12_FLEX_FOOT_RL', 'R12_FLEX_FOOT_RR'}:
            anchors[tag or node['name']] = ((inverse @ world[i])[:3, 3] * 1000).round(3).tolist()
    return {'sideSheetXMM': outer_planes, 'windowBoundsMM': panes, 'anchorsMM': anchors}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('complete_machine_glb', type=Path)
    args = parser.parse_args()
    print(json.dumps(register(args.complete_machine_glb), indent=2))
