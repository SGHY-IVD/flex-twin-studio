"""Bake two small manufactured details from the registered Flex STEP (optional)."""
import argparse
from pathlib import Path
import sys

import cadquery as cq
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from lab12.frame_alignment.bake import cache
from lab12.refine125.chassis.measure import CAD_TO_BODY_MM, occurrences


def triangles(shape):
    points, faces = shape.tessellate(.16, .46)
    return np.array([point.toTuple() for point in points])[np.array(faces)]


def bake(step, target):
    entries = {}
    for name, shape, location in occurrences(step):
        if name.startswith('415-00799 '):
            key = 'short_brace'
            values = triangles(shape.moved(location)) + CAD_TO_BODY_MM
        elif name == '3137 THREADED M8 STUD' and 'foot_hex_indices' not in entries:
            key = 'foot_hex'
            placed = shape.moved(location)
            box = placed.BoundingBox()
            # The hex starts at the top face of the polymer casting. The long M8
            # shank disappears into the closed enclosure; keep the 5.5 mm wrench head.
            cutoff = cq.Solid.makeBox(40, 5.501, 40, cq.Vector(box.xmin - 10, box.ymin - .001, box.zmin - 10))
            offset = [(box.xmax + box.xmin) / 2, box.ymin - 10.5, (box.zmax + box.zmin) / 2]
            values = triangles(placed.intersect(cutoff)) - offset
        else:
            continue
        entries[key + '_vertices'], entries[key + '_indices'] = cache([values])
    if len(entries) != 4:
        raise ValueError('Expected the handle bracket and leveling-foot hex in the STEP')
    np.savez_compressed(target, **entries)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', type=Path)
    parser.add_argument('--out', type=Path, default=Path(__file__).with_name('details.npz'))
    args = parser.parse_args()
    bake(args.step, args.out)
