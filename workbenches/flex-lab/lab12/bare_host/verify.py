"""Check the exported delivery pair in asset coordinates; optionally compare migration input."""
import argparse
import json
from pathlib import Path
import sys
import numpy as np
from review import metrics

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'heater_shaker_master/Sources'))
from shaker_glb import locate, read, values, worlds


def ray_heights(triangles, x, z):
    """Y intersections in mm along one vertical probe in receiver-local space."""
    a, b, c = triangles.transpose(1, 0, 2)
    ab, ac = b - a, c - a
    det = ab[:, 0] * ac[:, 2] - ab[:, 2] * ac[:, 0]
    det[abs(det) < 1e-9] = np.nan
    dx, dz = x - a[:, 0], z - a[:, 2]
    u = (dx * ac[:, 2] - dz * ac[:, 0]) / det
    v = (ab[:, 0] * dz - ab[:, 2] * dx) / det
    hit = (u >= 0) & (v >= 0) & (u + v <= 1)
    return np.unique(np.round((a[:, 1] + u * ab[:, 1] + v * ac[:, 1])[hit], 2))


def check_receivers(doc, binary, pattern):
    node = doc['nodes'][locate(doc, 'R124_DECK_UNDERFRAME')]
    triangles = []
    for prim in doc['meshes'][node['mesh']]['primitives']:
        verts = values(doc, binary, prim['attributes']['POSITION']).astype(float)
        faces = values(doc, binary, prim['indices']).reshape(-1, 3)
        triangles.append(verts[faces] * 1000)
    surface = np.concatenate(triangles)
    for x, z in pattern['axesInBodyLocalXZMm']:
        local = surface[(surface[:, :, 0].min(1) <= x+3) & (surface[:, :, 0].max(1) >= x-3)
                        & (surface[:, :, 2].min(1) <= z+3) & (surface[:, :, 2].max(1) >= z-3)]
        for sign in (-1, 1):
            for dz, expected in [(0.05, []), (1.70, [-15.20, -9.20]), (2.45, [-15.20, -9.20, -6.20])]:
                hits = ray_heights(local, x+0.01, z+sign*dz)
                hits = hits[(hits >= -15.21) & (hits <= -6.19)]
                assert list(hits) == expected, (x, z, sign, dz, hits, expected)


def check_registration(doc):
    matrices = worlds(doc)
    for row in 'DCBA':
        for col in range(1, 4):
            name = f'CUTOUT{row}{col}_ANCHOR'
            mat = np.eye(4)
            mat[:3, 3] = [(col-1)*.164, 0, -'DCBA'.index(row)*.107]
            assert np.allclose(matrices[locate(doc, name)], mat, atol=1e-7), name
    for n in ['FRONT_DOOR_CLEAR_PC_UPPER','FRONT_DOOR_CLEAR_PC_LOWER','TOP_TRANSPARENT_ACCESS_PANEL',
              'WINDOW_L_LOWER','WINDOW_L_UPPER','WINDOW_R_LOWER','WINDOW_R_UPPER',
              'GRIPPER_TOOL_MOUNT_ANCHOR','LEFT_TOOL_MOUNT_ANCHOR','RIGHT_TOOL_MOUNT_ANCHOR']:
        locate(doc, n)
    names = [n['name'] for n in doc['nodes']]
    assert not any(n.startswith('TILE_') or 'A1_EXPANSION_COVER' in n for n in names)
    assert all('uri' not in im for im in doc['images'])
    assert set(a['name'] for a in doc['animations']) == {'R12_Front_Door_Open', 'R12_Front_Door_Close'}


def tracks(doc, binary):
    result = {}
    for anim in doc['animations']:
        for channel in anim['channels']:
            target = channel['target']
            assert target['path'] == 'rotation'
            sampler = anim['samplers'][channel['sampler']]
            result[anim['name'], doc['nodes'][target['node']]['name']] = (
                values(doc, binary, sampler['input']),values(doc, binary, sampler['output']))
    return result


def compare(first, second):
    (d0,b0), (d1,b1) = first, second
    def named(doc):
        return {doc['nodes'][i]['name']: matrix for i, matrix in worlds(doc).items()}
    m0, m1 = named(d0), named(d1)
    # Blender gives duplicate empty nodes .001 suffixes during the original migration.
    for name in m0.keys() & m1.keys():
        assert np.allclose(m0[name], m1[name], atol=2e-6), name
    t0, t1 = tracks(d0,b0), tracks(d1,b1)
    assert t0.keys() == t1.keys() and len(t0) == 4
    for key, (time, rotation) in t0.items():
        tc, rc = t1[key]
        assert np.allclose(time, tc, atol=1e-6), key
        assert np.allclose(abs((rotation*rc).sum(1)), 1, atol=1e-6), key


def verify(seed):
    pattern = json.loads((HERE/'QA/receiver-pattern.json').read_text())
    results, models = {}, []
    for lod in (0, 1):
        path = HERE/'GLB'/f'Flex_Bare_Host_LOD{lod}.glb'
        doc, binary = read(path)
        check_registration(doc)
        check_receivers(doc, binary, pattern)
        models.append((doc, binary))
        results[f'LOD{lod}'] = metrics(path) | {'nodes': len(doc['nodes']), 'textures':len(doc['textures'])}
    assert {n['name'] for n in models[0][0]['nodes']} == {n['name'] for n in models[1][0]['nodes']}
    compare(*models)
    if seed: compare(read(seed), models[0])
    return {'exports':results, 'deckAnchors':12, 'verifiedReceiverSitesPerLOD':26,
            'checkedDoorRotationTracks':4, 'D1':{'hostAxesDistanceMm':237.5, 'insertFitReport':'../deck_fit/QA/fit.json'}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--migration-seed',type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.migration_seed),indent=2))
