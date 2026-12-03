"""Fit the two loaded latch stops to a registered plate and verify the closed and swept mesh.

python verify_latch_contact.py assembly.glb nest_plate.glb pcr_adapter.glb [--baseline R4.glb] [--out result.json]
All coordinates are left-assembly glTF millimetres, all angles signed about +Z.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import brentq
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
try:
    from lab08.geometry.data import array, load, matrices
except ModuleNotFoundError as error:
    if error.name not in ('lab08', 'lab08.geometry', 'lab08.geometry.data'):
        raise
    # The portable release includes the same embedded-glTF I/O as its build script.
    from shaker_glb import values as array, read as load, worlds as matrices


EPS = 0.00005  # mm, tolerates float32 GLB storage at the deck-scale origin
CONTACT_BAND = 0.010  # mm, reported separately from strict mathematical contact


def require(test, message):
    if not test:
        raise ValueError(message)


def moved(points, frame):
    return points @ frame[:3, :3].T + frame[:3, 3]*1000.


class Asset:
    def __init__(self, path):
        self.path = path
        self.sha = hashlib.sha256(path.read_bytes()).hexdigest()
        self.doc, self.binary = load(path)
        self.frames = matrices(self.doc)
        self.index = {node['name']: i for i, node in enumerate(self.doc['nodes'])}

    def frame(self, name):
        return self.frames[self.index[name]]

    def faces(self, names=None):
        subset = self.frames if names is None else {self.index[n]: self.frame(n) for n in names}
        pieces = []
        for index, frame in subset.items():
            node = self.doc['nodes'][index]
            if 'mesh' not in node:
                continue
            for primitive in self.doc['meshes'][node['mesh']]['primitives']:
                require(primitive.get('mode',4)==4, 'Expected exported triangles')
                xyz = array(self.doc,self.binary,primitive['attributes']['POSITION']).astype(float)*1000.
                indices = (array(self.doc,self.binary,primitive['indices']).ravel() if 'indices' in primitive
                           else np.arange(len(xyz)))
                pieces.append(moved(xyz,frame)[indices.reshape(-1,3)])
        return np.concatenate(pieces)

    def family(self, name):
        def visit(i):
            node = self.doc['nodes'][i]
            yield node['name']
            for child in node.get('children', []):
                yield from visit(child)
        return list(visit(self.index[name]))

    def keys(self, clip, owner):
        matches = [c for c in clip['channels'] if c['target']['node'] == self.index[owner]]
        require(len(matches) == 1 and matches[0]['target']['path'] == 'rotation', 'Expected one rotation on '+owner)
        sampler = clip['samplers'][matches[0]['sampler']]
        require(sampler.get('interpolation','LINEAR') == 'LINEAR', 'Expected quaternion SLERP')
        q = array(self.doc, self.binary, sampler['output'])
        require(np.max(abs(q[:, :2])) < 1e-6 and np.max(abs(np.linalg.norm(q,axis=1)-1.)) < 1e-6,
                'Unexpected hinge axis or nonunit quaternion on '+owner)
        return np.rad2deg(2*np.arctan2(q[:,2].astype(float), q[:,3].astype(float)))


def rotate(points, axis, angle):
    return (points-axis) @ Rotation.from_euler('z', angle, degrees=True).as_matrix().T + axis


def x_at(faces, y, z):
    """Intersect double-precision triangles with the X ray at fixed (y,z)."""
    a, b, c = faces.transpose(1,0,2)
    dy, dz = y-a[:,1], z-a[:,2]
    e, f = b-a, c-a
    det = e[:,1]*f[:,2] - e[:,2]*f[:,1]
    ids = np.flatnonzero(abs(det) > 1e-12)
    u = (dy[ids]*f[ids,2] - dz[ids]*f[ids,1]) / det[ids]
    v = (e[ids,1]*dz[ids] - e[ids,2]*dy[ids]) / det[ids]
    inside = (u >= -1e-8) & (v >= -1e-8) & (u+v <= 1.+1e-8)
    ids = ids[inside]
    return a[ids,0] + u[inside]*e[ids,0] + v[inside]*f[ids,0]


def find_stop(points, axis, full, sign, edge, *, individual=False):
    def gap(magnitude):
        x = rotate(points, axis, np.sign(full)*magnitude)[:,0]
        return (sign*(x-edge)).min()
    closed = gap(0.)
    require(gap(abs(full)) > 0.1, 'Jaw is already closed at its declared open endpoint')
    if abs(closed) <= EPS:
        return 0.
    # A wing that sits a few microns shy of the plate has its isolated zero
    # slightly past the loaded stop. This number is diagnostic and never played.
    start = -1. if individual and closed > 0 else 0.
    require(gap(start) < 0., 'No contact with the real plate over the complete stroke')
    return np.sign(full)*brentq(gap, start, abs(full), xtol=2e-13)


def swept_minimum(points, axis, lo, hi, sign, edge, *, first_touch=False):
    """Exact 1-D support of the swept triangle soup on the separating X plane.

    Every vertex has signed coordinate C+A*cos(t)+B*sin(t). Test interval ends
    plus its individual internal minimum. Triangle faces are convex combinations
    of these vertices. A positive bound separates both complete meshes; no frame
    sampling assumption is needed.
    """
    lo, hi = sorted(np.deg2rad([lo, hi]))
    a = sign*(points[:,0]-axis[0])
    b = -sign*(points[:,1]-axis[1])
    constant = sign*(axis[0]-edge)
    bound = np.minimum(a*np.cos(lo)+b*np.sin(lo), a*np.cos(hi)+b*np.sin(hi))
    critical = lo + (np.arctan2(b,a)+np.pi-lo) % (2*np.pi)
    minimum = constant-np.hypot(a,b)
    if first_touch:
        # With the full-open endpoint strictly separated, an earlier tangent
        # contact would have to be an internal minimum (or a constant zero).
        inside = (critical>lo+1e-12) & (critical<hi-1e-12)
        require(np.all(minimum[inside]>EPS), 'An intermediate tangent contact precedes the reported stop')
        require(not np.any((np.hypot(a,b)<1e-12) & (abs(constant)<EPS)), 'Vertex is in permanent contact')
    bound = np.where(critical <= hi, np.minimum(bound,minimum-constant),bound)
    return float(np.min(constant+bound))


def witness(points, axis, pose, sign, edge, wall):
    vertices = rotate(points, axis, pose)
    p = vertices[(sign*vertices[:,0]).argmin()]
    xs = x_at(wall, p[1], p[2])
    require(len(xs) and np.min(abs(xs-edge)) < EPS, 'Nearest vertex does not project onto a real plate-side triangle')
    q = p.copy()
    q[0] = xs[abs(xs-edge).argmin()]
    return dict(jawMm=p.round(7).tolist(), plateMm=q.round(7).tolist(), gapMm=round(float(sign*(p[0]-q[0])),7))


def evaluate(assembly_path, plate_path, adapter_path, baseline_path=None):
    hs, plate, adapter = [Asset(p) for p in (assembly_path,plate_path,adapter_path)]
    seat = hs.frame('LABWARE_PLACEMENT_ORIGIN_ANCHOR') @ np.linalg.inv(adapter.frame('MODULE_WORKAREA_ORIGIN_ANCHOR'))
    payload = seat @ adapter.frame('REFERENCE_PAYLOAD_ORIGIN_ANCHOR') @ np.linalg.inv(plate.frame('LABWARE_ORIGIN_ANCHOR'))
    plate_faces, adapter_faces = moved(plate.faces(),payload), moved(adapter.faces(),seat)
    results = {}
    clips = {clip['name']:clip for clip in hs.doc['animations']}
    baseline = Asset(baseline_path) if baseline_path else None
    for side, sign in [('INBOARD',1.),('OUTBOARD',-1.)]:
        name, rail = 'LATCH_'+side+'_JAW', 'LATCH_'+side+'_RAIL_MESH'
        frame = hs.frame(name)
        axis = frame[:3,3]*1000.
        rest = Rotation.from_matrix(frame[:3,:3]).as_rotvec()
        require(abs(rest[:2]).max()<1e-6, 'Jaw axis is not coaxial with assembly Z')
        faces = rotate(hs.faces(hs.family(name)), axis, -np.rad2deg(rest[2]))
        points = np.unique(faces.reshape(-1,3),axis=0)
        original = hs.keys(clips['R10_HS_Latch_Open'], name)
        full = float(original[-1])
        closing = hs.keys(clips['R10_HS_Latch_Close'], name)
        require(full*sign < 0 and np.all(np.diff(abs(original))>=0), 'Bad full-open latch')
        require(abs(original[0])<1e-6 and np.allclose(original,closing[::-1],atol=1e-5,rtol=0), 'Open and close do not reverse')
        edge = sign*(sign*plate_faces[:,:,0]).max()
        wall = plate_faces[(abs(plate_faces[:,:,0]-edge)<EPS).all(axis=1)]
        require(len(wall)>0, 'The loaded plate lacks a planar real mesh face at the support limit')
        stop = find_stop(points, axis, full, sign, edge)
        gap = swept_minimum(points, axis, stop, full, sign, edge, first_touch=True)
        relative_pose = {}
        if baseline:
            require(abs(stop)<.00015, 'The exported closed pose is not already at first contact')
            old_frame = baseline.frame(name)
            old_axis = old_frame[:3,3]*1000.
            require(np.linalg.norm(old_axis-axis)<EPS,'The original pivot moved')
            old_points = np.unique(baseline.faces(baseline.family(name)).reshape(-1,3),axis=0)
            old_clips={c['name']:c for c in baseline.doc['animations']}
            old_open=float(baseline.keys(old_clips['R10_HS_Latch_Open'],name)[-1])
            physical_stop=find_stop(old_points, old_axis, old_open, sign, edge)
            old_open_points=rotate(old_points,old_axis,old_open)
            new_open_points=rotate(points,axis,full)
            max_error=max(cKDTree(a).query(b)[0].max() for a,b in
                          [(old_open_points,new_open_points),(new_open_points,old_open_points)])
            require(max_error<.0005 and abs(physical_stop+full-old_open)<.0005, 'Full-open physical pose changed')
            relative_pose=dict(baselinePhysicalStopDegrees=physical_stop,baselinePhysicalOpenDegrees=old_open,
                               fullOpenVertexMaxErrorMm=round(float(max_error),7))
        # Trim a tiny fraction from the end. Its strictly positive certificate
        # proves we isolated first contact, including both stage ends and every interpolated pose.
        before_contact = stop+(full-stop)*.0005
        strict = swept_minimum(points, axis, before_contact, full, sign, edge)
        adapter_edge = sign*(sign*adapter_faces[:,:,0]).max()
        adapter_gap = swept_minimum(points, axis, stop, full, sign, adapter_edge)
        require(gap>=-EPS and strict>EPS and adapter_gap>0, 'Continuous interference found')
        jaw_pose = rotate(hs.faces([rail]), axis, stop-np.rad2deg(rest[2]))
        central = {}
        for y in (24.,28.19,31.3):
            for z in (-54.,-43.,-32.):
                inside, outside = x_at(jaw_pose,y,z), x_at(plate_faces,y,z)
                require(len(inside)>0 and len(outside)>0, 'Missing section on jaw or actual plate')
                d = float((sign*inside).min()-(sign*outside).max())
                require(d>0.9 if sign>0 else abs(d)<EPS, 'Unexpected central cheek/plate clearance')
                central[f'{y:g},{z:g}'] = round(d,6)
        contacts = {}
        if sign>0:
            # Z is invariant under the actual hinge. The tip vertices are in the two
            # sloped ends. Read both independently so a first hit is never averaged with the opposite side.
            for end, member in [('nearZ0',points[:,2]>-13.), ('nearZMinus86',points[:,2]<-73.)]:
                wing = points[member]
                contact = witness(wing,axis,stop,sign,edge,wall)
                contact['individualStopDegrees'] = float(find_stop(wing,axis,full,sign,edge,individual=True))
                if baseline:
                    contact['individualPhysicalDegreesFromR4'] = physical_stop + contact['individualStopDegrees']
                require(-EPS<=contact['gapMm']<=CONTACT_BAND,'Both wing tips must seat within the stated fit tolerance')
                contacts[end] = contact
        else:
            contacts['straightCheek'] = {'representativePlateAndJawMm':[round(edge,6),28.19,-43.],
                                         'gapMm':central['28.19,-43']}
        results[side] = dict(axisMm=axis.round(6).tolist(),openDegrees=full,loadedStopDegrees=float(stop),
                             contact=contacts,centerGapAtYZMm=central,sweptPlateMinMm=round(gap,8),
                             strictlyBeforeStopMinMm=round(strict,7),sweptAdapterMinMm=round(adapter_gap,7),**relative_pose)
    return dict(assemblySha256=hs.sha,baselineSha256=baseline.sha if baseline else None,
                plateSha256=plate.sha,adapterSha256=adapter.sha,
                adapterOriginMm=(1000*seat[:3,3]).round(6).tolist(),plateOriginMm=(1000*payload[:3,3]).round(6).tolist(),
                wingContactToleranceMm=CONTACT_BAND,jaws=results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('assembly','plate','adapter'):
        parser.add_argument(name,type=Path)
    parser.add_argument('--baseline',type=Path,help='R4 reference to verify the exported R5 loaded stop and unchanged full opening')
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    payload=json.dumps(evaluate(args.assembly,args.plate,args.adapter,args.baseline),indent=2)+'\n'
    if args.out:
        args.out.write_text(payload)
    print(payload,end='')
