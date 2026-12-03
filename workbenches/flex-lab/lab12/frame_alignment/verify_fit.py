"""Check the shipped body-local seat against each legal deck-fixture placement."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from scipy.spatial.transform import Rotation
import vtk
from vtk.util.numpy_support import numpy_to_vtk

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from lab08.pack.build import read_glb
from lab10.enclosure.geometry import read


def world_matrices(doc):
    result = {}
    def visit(index, parent):
        node = doc['nodes'][index]
        if 'matrix' in node:
            local = np.asarray(node['matrix']).reshape(4, 4, order='F')
        else:
            local = np.eye(4)
            local[:3, 3] = node.get('translation', [0, 0, 0])
            rot = Rotation.from_quat(node.get('rotation', [0, 0, 0, 1])).as_matrix()
            local[:3, :3] = rot @ np.diag(node.get('scale', [1, 1, 1]))
        result[index] = parent @ local
        for child in node.get('children', []):
            visit(child, result[index])
    for root in doc['scenes'][doc.get('scene', 0)]['nodes']:
        visit(root, np.eye(4))
    return result


def faces(doc, data, node, transform):
    result = []
    for prim in doc['meshes'][node['mesh']]['primitives']:
        xyz = read(doc, data, prim['attributes']['POSITION'])
        xyz = xyz @ transform[:3, :3].T + transform[:3, 3]
        if 'indices' in prim:
            xyz = xyz[read(doc, data, prim['indices']).ravel()]
        result.append(xyz.reshape(-1, 3, 3))
    return np.concatenate(result)


def polydata(triangles):
    vertices = vtk.vtkPoints()
    vertices.SetData(numpy_to_vtk(triangles.reshape(-1, 3).copy(), deep=True))
    indices = vtk.vtkCellArray()
    indices.SetData(3, numpy_to_vtk(np.arange(triangles.size//3, dtype='i8'), deep=True, array_type=vtk.VTK_ID_TYPE))
    poly = vtk.vtkPolyData()
    poly.SetPoints(vertices)
    poly.SetPolys(indices)
    return poly


def contact_depth(frame, fixture):
    test = vtk.vtkCollisionDetectionFilter()
    identity = vtk.vtkTransform()
    for i, tris in enumerate((frame, fixture)):
        test.SetInputData(i, polydata(tris))
        test.SetTransform(i, identity)
    test.SetCollisionModeToAllContacts()
    test.SetBoxTolerance(.00001)
    test.Update()
    if not test.GetNumberOfContacts():
        return None
    points = test.GetContactsOutput().GetPoints()
    heights = [points.GetPoint(i)[1] for i in range(points.GetNumberOfPoints())]
    return 1000 * (max(heights) - min(heights))


def run(root):
    doc, raw = read_glb(root/'models/R05/device/flex.glb')
    world = world_matrices(doc)
    nodes = doc['nodes']
    body = next(i for i, n in enumerate(nodes) if n['name'] == 'FLEX_BODY_MESH')
    to_body = np.linalg.inv(world[body])
    frame_index = next(i for i, n in enumerate(nodes) if n['name'] == 'R124_DECK_UNDERFRAME')
    frame = faces(doc, raw, nodes[frame_index], to_body @ world[frame_index])
    seats = {n['extras']['fdt_instance_id']: (to_body @ world[i])[:3, 3] for i, n in enumerate(nodes)
             if n.get('extras', {}).get('fdt_instance_id', '').startswith('tile_')}
    policy = json.loads((root/'stage/lab08/assembly/mounts.json').read_text())
    lo, hi = frame.min(axis=1), frame.max(axis=1)
    contacts, issues, checks = [], [], 0
    vtk.vtkObject.GlobalWarningDisplayOff()
    for aid, rule in policy['fixtures'].items():
        if not rule.get('replace'):
            continue
        fixture, raw = read_glb(root/'models'/(aid+'.glb'))
        transforms = world_matrices(fixture)
        meshes = [(node['name'], faces(fixture, raw, node, transforms[i])) for i, node in enumerate(fixture['nodes'])
                  if 'mesh' in node]
        for slot in rule['at']:
            offset = seats[f'tile_{int(slot[1])-1}_{"DCBA".index(slot[0])}']
            assert 'absolute' not in rule and 'offset' not in rule, 'New deck registration requires review'
            checks += 1
            for name, local in meshes:
                triangles = local + offset
                # Inspect the under-deck interval. Surfaces just resting above the support are valid.
                tri = triangles[(triangles[:, :, 1].min(1) < -.0063) & (triangles[:, :, 1].max(1) > -.0613)]
                if not len(tri):
                    continue
                intersects = np.all(hi + 1e-6 >= tri.min(axis=(0, 1)), axis=1) & np.all(lo - 1e-6 <= tri.max(axis=(0, 1)), axis=1)
                if not intersects.any():
                    continue
                depth = contact_depth(frame[intersects], tri)
                if depth is not None:
                    # The pre-existing temperature-caddy screw heads rest on the seat Y=-6.2 mm.
                    destination = contacts if name == 'CADDY_DECK_SOCKET_HEADS_R12' and depth < .02 else issues
                    destination.append(dict(asset=aid, slot=slot, node=name, contactHeightMM=round(depth, 3)))
    return dict(placements=checks, frameTriangles=len(frame), seatingContacts=contacts, intersections=issues)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('out', type=Path)
    ap.add_argument('--report', type=Path)
    args = ap.parse_args()
    result = run(args.out)
    if args.report:
        args.report.write_text(json.dumps(result, indent=2)+'\n')
    print(f'{result["placements"]} registered placements, {len(result["seatingContacts"])} seats, {len(result["intersections"])} unexpected intersections')
    if result['intersections']:
        sys.exit(json.dumps(result['intersections']))
