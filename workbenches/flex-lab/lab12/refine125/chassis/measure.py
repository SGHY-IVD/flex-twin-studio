"""Print mounted STEP occurrence bounds in deck-registered Flex coordinates (mm)."""
import argparse
import hashlib
import json
from pathlib import Path

import cadquery as cq
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.TDF import TDF_Label, TDF_LabelSequence
from OCP.TDocStd import TDocStd_Document
from OCP.XCAFDoc import XCAFDoc_DocumentTool
import numpy as np


# Right, up, front. Translation from the existing removable-fixture coordinate system.
# Recheck the inner run centres, row pitch and top surface against the snapshot.
CAD_TO_BODY_MM = np.array([-198.055, 301.2, -257.855])
PARTS = {'415-00388', '415-00390', '415-00391', '415-00392', '415-00395',
         '415-00733', '415-00734', '415-00322', '415-00361', '417-00199',
         '417-00200', '417-00202', '417-00203', '417-00205', '3137', '415-00393',
         '415-00394', '446-00025', '417-00253', '415-00799', '415-00319'}


def label_name(label):
    attr = TDataStd_Name()
    return attr.Get().ToExtString() if label.FindAttribute(TDataStd_Name.GetID_s(), attr) else ''


def occurrences(path):
    reader = STEPCAFControl_Reader()
    reader.SetNameMode(True)
    if reader.ReadFile(str(path)) != IFSelect_RetDone:
        raise ValueError(f'Cannot load {path}')
    doc = TDocStd_Document(TCollection_ExtendedString('XCAF'))
    if not reader.Transfer(doc):
        raise ValueError('STEP assembly transfer failed')
    tool = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    roots = TDF_LabelSequence()
    tool.GetFreeShapes(roots)

    def walk(label, pose):
        sub = TDF_LabelSequence()
        tool.GetComponents_s(label, sub)
        if not sub.Length():
            yield label_name(label), cq.Shape.cast(tool.GetShape_s(label)), pose
        for index in range(1, sub.Length() + 1):
            instance = sub.Value(index)
            definition = TDF_Label()
            if not tool.GetReferredShape_s(instance, definition):
                raise ValueError('STEP assembly occurrence has no referenced definition')
            yield from walk(definition, pose * cq.Location(tool.GetLocation_s(instance)))

    for i in range(1, roots.Length() + 1):
        yield from walk(roots.Value(i), cq.Location())


def bounds_mm(shape, location):
    box = shape.moved(location).BoundingBox()
    corners = np.array([[box.xmin, box.ymin, box.zmin], [box.xmax, box.ymax, box.zmax]])
    return (corners + CAD_TO_BODY_MM).round(3).tolist()


def measure(path):
    parts = {}
    hinge_axes = set()
    pad_profile = set()
    rear_surfaces = []
    for name, shape, pose in occurrences(path):
        code = name.split(' ')[0]
        if code not in PARTS:
            continue
        if '_' not in name or name.endswith(('_FLANGE', '_TOP', '_BOTTOM')):
            parts.setdefault(name, []).append(bounds_mm(shape, pose))
        if code == '446-00025':
            barrels, bores = set(), set()
            for face in shape.moved(pose).Faces():
                if face.geomType() != 'CYLINDER':
                    continue
                cylinder = BRepAdaptor_Surface(face.wrapped).Cylinder()
                axis = cylinder.Axis()
                if abs(axis.Direction().X()) < .999:
                    continue
                centre = axis.Location()
                yz = tuple((np.array([centre.Y(), centre.Z()]) + CAD_TO_BODY_MM[1:]).round(3))
                if abs(cylinder.Radius() - 5.) < .001:
                    barrels.add(yz)
                if min(abs(cylinder.Radius() - r) for r in (1.5, 1.6)) < .001:
                    bores.add(yz)
            hinge_axes.update(barrels & bores)
        elif name == '415-00319 COSMETIC PANEL, REAR, OT3_FLANGE':
            for face in shape.moved(pose).Faces():
                box = face.BoundingBox()
                if face.geomType() != 'PLANE' or face.Area() < 400000 or box.zlen > .001:
                    continue
                outer = face.outerWire()
                holes = [wire.BoundingBox() for wire in face.Wires() if not wire.isSame(outer)]
                rear_surfaces.append({
                    'zMM': round(box.zmin + CAD_TO_BODY_MM[2], 3), 'holes': len(holes),
                    'holesCrossingGrilleBand261To373MM': sum(
                        1 for b in holes if b.ymax + CAD_TO_BODY_MM[1] >= 261
                        and b.ymin + CAD_TO_BODY_MM[1] <= 373),
                    'largeOpeningTopYMM': sorted(round(b.ymax + CAD_TO_BODY_MM[1], 3)
                                                  for b in holes if b.xlen > 100),
                })
        elif name == '3137 PLASTIC BASE' and not pad_profile:
            actual = shape.moved(pose)
            box = actual.BoundingBox()
            x, z = (box.xmax + box.xmin) / 2, (box.zmax + box.zmin) / 2
            for vertex in actual.Vertices():
                pad_profile.add((round(np.hypot(vertex.X - x, vertex.Z - z), 3),
                                 round(vertex.Y - box.ymin, 3)))
    for group in parts.values():
        group.sort()
    return {'stepSHA256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'cadToBodyMM': CAD_TO_BODY_MM.tolist(), 'hingeAxesYZ': sorted(hinge_axes),
            'padRadiusHeightMM': sorted(pad_profile), 'rearSheet': rear_surfaces,
            'instanceBoundsMM': dict(sorted(parts.items()))}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', type=Path)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    result = json.dumps(measure(args.step), indent=2, ensure_ascii=False) + '\n'
    if args.out:
        args.out.write_text(result)
    else:
        print(result, end='')
