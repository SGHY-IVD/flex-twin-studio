"""Lift-off folding door. Model coordinates are metres in Flex chassis space."""
from collections import defaultdict
from copy import deepcopy
from functools import lru_cache
import json
from math import cos, radians, sin
from pathlib import Path
import struct

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from lab10.enclosure.geometry import Hardware, accessor, read, tangent_space
from lab10.modules.clips import append_clip, reverse_clip

HOSTS = {'room', 'R05/device/flex', 'R03/robot/flex_robot_base_deck_rim_r02'}
UPPER = 'FRONT_UPPER_DOOR_HINGE_X'
LOWER = 'FRONT_LOWER_DOOR_HINGE_X'
PANES = ('FRONT_DOOR_CLEAR_PC_UPPER', 'FRONT_DOOR_CLEAR_PC_LOWER')
OPEN = 'R12_Front_Door_Open'
CLOSE = 'R12_Front_Door_Close'
# The barrel centres come from the retained CAD axle geometry.
AXES = np.array([[.232212, .620754, .0894547], [.232212, .410754, .0894547]])
GLASS_Z = .08298
PANE_X = .232
PANE_ROOT_Y = (.615, .4052)
PULL = 'R12_FRONT_DOOR_PULL'


def add_child(doc, parent, name, **props):
    nodes = doc['nodes']
    index = len(nodes)
    nodes.append(dict(name=name, **props))
    nodes[parent].setdefault('children', []).append(index)
    return index


@lru_cache(maxsize=1)
def reference_panes():
    """Bare-chassis GLB has the CAD hardware but omits the detachable clear leaves."""
    src = Path(__file__).resolve().parents[2] / 'models/R05/device/flex.glb'
    raw = src.read_bytes()
    size = struct.unpack_from('<I', raw, 12)[0]
    return json.loads(raw[20:20+size]), raw[28+size:]


def add_bare_leaves(doc, data, chassis):
    src, binary = reference_panes()
    axes = []
    for i, name in enumerate((UPPER, LOWER)):
        hinge = add_child(doc, chassis if i == 0 else axes[0], name)
        add_child(doc, hinge, name.replace('_X', '_AXIS_ANCHOR'))
        axes.append(hinge)
        original = next(n for n in src['nodes'] if n['name'] == PANES[i])
        p = src['meshes'][original['mesh']]['primitives'][0]
        if i == 0:
            surface = deepcopy(src['materials'][p['material']])
            mat = len(doc['materials'])
            doc['materials'].append(surface)
            used = doc.setdefault('extensionsUsed', [])
            used.extend(k for k in surface['extensions'] if k not in used)
        prim = {'attributes': {k: accessor(doc, data, read(src, binary, a)) for k, a in p['attributes'].items()},
                'indices': accessor(doc, data, read(src, binary, p['indices']).ravel(), True), 'material': mat}
        mesh = len(doc['meshes'])
        doc['meshes'].append({'name': PANES[i], 'primitives': [prim]})
        add_child(doc, hinge, PANES[i], mesh=mesh)
    return axes


def cad_components(positions, triangles):
    # Exported UV seams split vertices. Join only the topology used for classifying pieces.
    _, vertex = np.unique(positions.round(6), axis=0, return_inverse=True)
    welded = vertex[triangles]
    graph = coo_matrix((np.ones(welded.size), (welded.ravel(), welded[:, [1, 2, 0]].ravel())),
                       shape=(vertex.max()+1,)*2)
    _, labels = connected_components(graph, directed=False)
    face_labels = labels[welded[:, 0]]
    for label in np.unique(face_labels):
        mask = face_labels == label
        p = positions[triangles[mask]].reshape(-1, 3)
        yield mask, p.min(axis=0), p.max(axis=0)


def part_owner(lo, hi):
    """Classify CAD islands by their measured bounding boxes, independent of draw order."""
    if lo[2] < .083 or hi[2] > .096:
        return None
    width = hi[0]-lo[0]
    if .455 < width < .461 and -.066 < lo[1] < -.064:
        return PULL
    if .392 < lo[1] < .394 and .415 < hi[1] < .417:
        return 'R12_MIDDLE_HINGE_LOWER_LEAVES'
    if .405 < lo[1] < .409 and hi[1] < .429:
        return 'R12_MIDDLE_HINGE_UPPER_LEAVES_AND_PINS'
    if .602 < lo[1] < .605 and .618 < hi[1] < .627:
        return 'R12_ROOF_HINGE_MOVING_LEAVES'
    if .615 < lo[1] < .618 and .013 < width < .015:
        return 'R12_ROOF_HINGE_MOVING_LEAVES'
    return None


def tangent_vertices(streams, triangles, uv_key):
    face_vertices = triangles.ravel()
    positions, normals = streams['POSITION'][face_vertices], streams['NORMAL'][face_vertices]
    local = tangent_space(positions, normals, streams[uv_key][face_vertices])
    # Preserve mirrored UV charts even where the original export reused an index.
    pairs, ids = np.unique(np.column_stack([face_vertices,local[:,3]]),axis=0,return_inverse=True)
    vertices = pairs[:,0].astype(int)
    pts = positions.reshape(-1,3,3)
    area = np.linalg.norm(np.cross(pts[:,1]-pts[:,0],pts[:,2]-pts[:,0]),axis=1)
    mean = np.zeros((len(vertices),3))
    np.add.at(mean,ids,local[:,:3]*np.repeat(area,3)[:,None])
    length = np.linalg.norm(mean,axis=1)
    for v in np.flatnonzero(length<1e-15):
        mean[v] = local[np.flatnonzero(ids==v)[0],:3]
    mean /= np.linalg.norm(mean,axis=1)[:,None]
    return vertices,ids,np.column_stack([mean,pairs[:,1]])


def free_hardware(doc, data, body, axis_ids):
    prim = next(p for p in doc['meshes'][body['mesh']]['primitives']
                if doc['materials'][p['material']]['name'] == 'MAT_FLEX_BLACK_COAT_R06'
                and .094 < doc['accessors'][p['attributes']['POSITION']]['max'][2] < .095)
    streams = {k: read(doc, data, a) for k, a in prim['attributes'].items()}
    tris = read(doc, data, prim['indices']).reshape(-1, 3)
    keep = np.ones(len(tris), dtype=bool)
    parts = defaultdict(list)
    for mask, lo, hi in cad_components(streams['POSITION'], tris):
        owner = part_owner(lo, hi)
        if owner:
            keep[mask] = False
            parts[owner].append(tris[mask])
    expected = {PULL: 1, 'R12_MIDDLE_HINGE_LOWER_LEAVES': 2,
                'R12_MIDDLE_HINGE_UPPER_LEAVES_AND_PINS': 4, 'R12_ROOF_HINGE_MOVING_LEAVES': 6}
    if {k:len(v) for k,v in parts.items()} != expected:
        raise ValueError(f'Unexpected set of Flex door CAD pieces: {[(k,len(v)) for k,v in parts.items()]}')
    prim['indices'] = accessor(doc, data, tris[keep].ravel(), True)
    created = {}
    for name, chunks in parts.items():
        lower = name in (PULL, 'R12_MIDDLE_HINGE_LOWER_LEAVES')
        axis_index = int(lower)
        normal_map = doc['materials'][prim['material']]['normalTexture']
        uv_key = 'TEXCOORD_'+str(normal_map.get('texCoord',0))
        vertices, indices, tangents = tangent_vertices(streams,np.concatenate(chunks),uv_key)
        attrs = {'TANGENT':accessor(doc,data,tangents)}
        for key, array in streams.items():
            values = array[vertices]
            if key == 'POSITION':
                values = values + body['translation'] - AXES[axis_index]
            attrs[key] = accessor(doc, data, values)
        mesh = {'name':name, 'primitives':[{'attributes':attrs, 'indices':accessor(doc,data,indices,True),
                                            'material':prim['material']}]}
        created[name] = mesh
        add_child(doc, axis_ids[axis_index], name, mesh=len(doc['meshes']))
        doc['meshes'].append(mesh)
    return created[PULL]


def shape_pull(doc, data, mesh):
    # A shallow hook in the original 458 mm mounting strip. The open underside
    # exposes the back of the channel in a low-angle view.
    contour = [(-.0476,.08575),(-.0463,.0878),(-.0463,.0918),(-.0474,.094),
               (-.0494,.095),(-.057,.095),(-.0583,.0936),(-.0575,.0921),
               (-.0515,.0917),(-.0503,.0908),(-.0503,.08575)]
    centre, half = .232212, .222
    cuts = [(centre-half, .82), (centre-half+.002, 1), (centre+half-.002, 1), (centre+half, .82)]
    rings = [np.array([[x,y,.08568+(z-.08568)*scale] for y,z in contour])-AXES[1] for x,scale in cuts]
    h = Hardware()
    for a,b in zip(rings,rings[1:]):
        for i in range(len(contour)):
            j = (i+1) % len(contour)
            h.face('grip', [a[i],a[j],b[j],b[i]], (44,45,46))
    # Cap the nonconvex section with triangles from the three solid bands.
    for ring, rev in ((rings[0],True),(rings[-1],False)):
        for ids in ([0,1,2,9,10], [2,3,4,8,9], [4,5,6,7,8]):
            h.face('grip', [ring[j] for j in (ids[::-1] if rev else ids)], (44,45,46))
    mat = len(doc['materials'])
    doc['materials'].append({'name':'R12_DOOR_PULL_GRAPHITE',
                             'pbrMetallicRoughness':{'metallicFactor':.05,'roughnessFactor':.58}})
    h.emit(doc,data,mesh,{'grip':mat})


def apply(doc, binary, asset_id):
    if asset_id not in HOSTS:
        return doc,binary
    names = {n['name']:i for i,n in enumerate(doc['nodes']) if 'name' in n}
    if UPPER in names and 'fdt_front_door' in doc['nodes'][names[UPPER]].get('extras',{}):
        return doc,binary
    data = bytearray(binary[:doc['buffers'][0]['byteLength']])
    if UPPER not in names:
        add_bare_leaves(doc,data,names['FLEX_BODY'])
        names = {n['name']:i for i,n in enumerate(doc['nodes']) if 'name' in n}
    axes = [names[UPPER], names[LOWER]]
    doc['nodes'][axes[0]]['translation'] = AXES[0].tolist()
    doc['nodes'][axes[1]]['translation'] = (AXES[1]-AXES[0]).tolist()
    for i, name in enumerate(PANES):
        pane = doc['nodes'][names[name]]
        pane['translation'] = (np.array([PANE_X,PANE_ROOT_Y[i],GLASS_Z])-AXES[i]).tolist()
        prim = doc['meshes'][pane['mesh']]['primitives'][0]
        pos = read(doc,data,prim['attributes']['POSITION'])
        # Slide the endpoint bevel without scaling the upper touchscreen notch.
        if i == 1:
            pos[pos[:,1]<-.40,1] -= .0525
        else:
            pos[pos[:,1]>-.02,1] += .0110
        prim['attributes']['POSITION'] = accessor(doc,data,pos)
    pull = free_hardware(doc,data,doc['nodes'][names['FLEX_BODY_MESH']],axes)
    shape_pull(doc,data,pull)
    # Keep the lower leaf outside the enclosure as the hand lifts it, then fold
    # back towards the already raised upper leaf. Manual angles are visual fits.
    times = [0,.15,.34,.5,.70,.86,1]
    angles = [([0,-5,-20,-38,-58,-75,-84],UPPER),
              ([0,-12,-39,-71,-105,-124,-135],LOWER)]
    tracks = [(n,'rotation',times,[(sin(radians(a)/2),0,0,cos(radians(a)/2)) for a in seq]) for seq,n in angles]
    doc['buffers'][0]['byteLength'] = len(data)
    binary = append_clip(doc,bytes(data),OPEN,tracks)
    binary = reverse_clip(doc,binary,OPEN,CLOSE)
    doc['nodes'][axes[0]].setdefault('extras',{})['fdt_front_door']={
        'upper':UPPER,'lower':LOWER,'openClip':OPEN,'closeClip':CLOSE,
        'pull':PULL,'axisLocal':'X','durationSeconds':1,'motion':'manual'}
    return doc,binary
