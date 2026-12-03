"""Rebuild the portable low-poly frame cache from the measured 2D profiles.

Optional authoring dependency: CadQuery 2.7.0. Runtime asset builds only read
the resulting cache. No input STEP or CAD kernel required by the web viewer.
"""
import json
from pathlib import Path

import cadquery as cq
import numpy as np

HERE = Path(__file__).resolve().parent


def outline(points, axes, depth):
    normal = next(i for i in range(3) if i not in axes)
    vertices = []
    for xy in points:
        p = np.empty(3)
        p[axes] = xy
        p[normal] = depth
        vertices.append(cq.Vector(*p))
    return cq.Wire.makePolygon(vertices, close=True)


def extrusion(paths, axes, depth, thickness):
    normal = next(i for i in range(3) if i not in axes)
    vector = np.zeros(3)
    vector[normal] = thickness
    wires = [outline(path, axes, depth) for path in paths]
    return cq.Solid.extrudeLinear(wires[0], wires[1:], cq.Vector(*vector))


def triangles(shape):
    points, faces = shape.tessellate(.28, .52)
    vertices = np.asarray([p.toTuple() for p in points])
    return vertices[np.asarray(faces)]


def cache(surface_triangles):
    # Weld only vertices with identical face normals. A 3 mm sheet retains its
    # sharp manufactured edge at phone resolutions without a dedicated bevel map.
    tris = np.vstack(surface_triangles)
    edges = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    areas = np.linalg.norm(edges, axis=1)
    keep = areas > 1e-5
    normal = np.repeat((edges[keep] / areas[keep, None])[:, None, :], 3, axis=1)
    packed = np.concatenate((tris[keep] / 1000, normal), axis=2).reshape(-1, 6)
    verts, indices = np.unique(np.round(packed, 7).astype('<f4'), axis=0, return_inverse=True)
    if len(verts) >= 65536:
        raise ValueError('Frame exceeded the portable 16-bit index budget')
    return verts, indices.astype('<u2').reshape(-1)


def screw(x, z, y):
    axis = cq.Vector(0, 1, 0)
    stem = cq.Solid.makeCylinder(2.15, 2.8, cq.Vector(x, y - 3.0, z), axis)
    lower = cq.Solid.makeCone(3.05, 3.65, .72, cq.Vector(x, y - .75, z), axis)
    upper = cq.Solid.makeCone(3.65, 3.05, .25, cq.Vector(x, y - .03, z), axis)
    theta = np.arange(6) * np.pi / 3
    # 2.5 mm across flats fits the manufacturer's hex tool.
    socket = np.column_stack((x + 1.4434 * np.cos(theta), z + 1.4434 * np.sin(theta)))
    return stem.fuse(lower, upper).cut(extrusion([socket], [0, 2], y - .59, 1.5))


def build():
    measurements = json.loads((HERE / 'measured-profiles.json').read_text())
    frame = []
    for part, spec in measurements['parts'].items():
        shape = extrusion(spec['outlines'], spec['axes'], spec['slab'], spec['thickness'])
        if part == '415-00388':
            # Only fill the existing rim opening; its original exterior skins,
            # corners and foot registration stay in their authored meshes.
            origin = np.array(spec['occurrences'][0])[:, 3]
            mask = np.array(measurements['clipTopSheetToExistingRimXZ']) - origin[[0, 2]]
            shape = shape.intersect(extrusion([mask], [0, 2], -1., 5.))
        tri = triangles(shape)
        # Reliefs are bounded by the actual radii of existing caddy uprights.
        # Fasteners which simply seat against the upper surface retain contact.
        groups = [group for group in measurements['caddyPostClearance'] if part in group['parts']]
        for matrix in spec['occurrences']:
            transform = np.asarray(matrix)
            local = shape
            box = shape.BoundingBox()
            for post in groups:
                for x, z in post['centresXZ']:
                    radius = post['radius']
                    centre = transform[:, :3].T @ (np.array([x, -9.2, z]) - transform[:, 3])
                    if (box.xmin-radius <= centre[0] <= box.xmax+radius and
                            box.zmin-radius <= centre[2] <= box.zmax+radius):
                        cutter = cq.Solid.makeCylinder(radius, box.ylen+2,
                            cq.Vector(centre[0], box.ymin-1, centre[2]), cq.Vector(0, 1, 0))
                        local = local.cut(cutter)
            verts = tri if local is shape else triangles(local)
            frame.append(verts @ transform[:, :3].T + transform[:, 3])
    sheet_y = -4.6
    plate = extrusion([measurements['capOutsideXZ']], [0, 2], sheet_y - 2.5, 2.5)
    screws = []
    for x, z in measurements['capScrewCentresXZ']:
        bore = cq.Solid.makeCylinder(2.35, 3.4, cq.Vector(x, sheet_y - 3., z), cq.Vector(0, 1, 0))
        recess = cq.Solid.makeCone(2.35, 4.1, 1.75, cq.Vector(x, sheet_y - 1.75, z), cq.Vector(0, 1, 0))
        plate = plate.cut(bore.fuse(recess))
        screws.append(triangles(screw(x, z, sheet_y)))
    values = {}
    for name, tri in [('frame', frame), ('cover', [triangles(plate)]), ('screws', screws)]:
        values[name + '_vertices'], values[name + '_indices'] = cache(tri)
    np.savez_compressed(HERE / 'deck-frame.npz', **values)


if __name__ == '__main__':
    build()
