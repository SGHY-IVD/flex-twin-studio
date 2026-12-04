"""Verify the accepted refined host release without rebuilding the finals."""
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
from verify import compare, locate, read, worlds

HERE = Path(__file__).resolve().parent
REQUIRED = {
    'FLEX_REAR_SERVICE_COVER', 'FLEX_REAR_SERVICE_FASTENERS',
    'FLEX_REAR_PRODUCT_NAMEPLATE', 'FLEX_REAR_TAMPER_SEALS',
    'FLEX_CABIN_REAR_LEFT_SERVICE_FLAP', 'FLEX_CABIN_REAR_RIGHT_SERVICE_FLAP',
    'FLEX_CABIN_REAR_LEFT_UPPER_FOLDED_CLIP', 'FLEX_DECK_CAMERA_MOUNT',
    'FLEX_DECK_CAMERA_REFERENCE', 'FLEX_TOUCHSCREEN_DISPLAY_SURFACE',
    'FLEX_TOUCHSCREEN_COVER_GLASS', 'R128_STATUS_LIGHT_ANCHOR',
    'FLEX_UPPER_GLAZING_THROUGH_HINGE_HARDWARE',
    'FLEX_LOWER_GLAZING_THROUGH_HINGE_HARDWARE',
} | {f'R128_CABIN_LIGHT_{side}_{i}' for side in ('LEFT', 'RIGHT') for i in (1, 2, 3)}


def verify_refinement():
    record = json.loads((HERE / 'QA/appearance-baseline.json').read_text())
    for rel, expected in record['sha256'].items():
        assert sha256((HERE / rel).read_bytes()).hexdigest() == expected, rel

    hosts = [read(HERE / 'GLB' / f'Flex_Bare_Host_LOD{i}.glb') for i in (0, 1)]
    compare(*hosts)
    for lod, (doc, _) in enumerate(hosts):
        nodes = {n['name']: n for n in doc['nodes']}
        assert REQUIRED <= nodes.keys(), REQUIRED - nodes.keys()
        r = doc['asset']['extras']['flexHostInterfaces']
        c = r['deckCameraContract']
        mount = locate(doc, c['mountNode'])
        lens = locate(doc, c['cameraNode'])
        assert doc['nodes'][mount]['children'] == [lens]
        align = worlds(doc)[lens]
        assert np.dot(-align[:3, 2], [0.5, -0.80925, -0.3084]) > 0.999
        assert doc['cameras'][nodes[c['cameraNode']]['camera']]['type'] == 'perspective'
        assert c['calibrationStatus'] == 'not_calibrated'
        assert r['display']['textureSlot'] == 'flex.host.touchscreen.content'
        assert r['lighting']['cabin']['controls'] == 'scene'
        assert nodes['FLEX_REAR_SERVICE_FASTENERS']['extras']['drive'] == 'recessed_hex'
        assert nodes['FLEX_REAR_PRODUCT_NAMEPLATE']['extras']['edgeProfile'] == 'perpendicular'
        assert nodes['FLEX_REAR_TAMPER_SEALS']['extras']['edgeProfile'] == 'perpendicular'
        mesh = doc['meshes'][nodes['FLEX_REAR_SERVICE_FASTENERS']['mesh']]
        baked = [p for p in mesh['primitives']
                 if doc['materials'][p['material']]['name'] == 'MAT_FLEX_REAR_GRIP_BAKED_NORMAL']
        assert len(baked) == lod
        if baked:
            p, = baked
            assert {'TEXCOORD_0', 'TANGENT'} <= p['attributes'].keys()
            m = doc['materials'][p['material']]
            assert 'normalTexture' in m
            img = doc['images'][doc['textures'][m['normalTexture']['index']]['source']]
            assert img['mimeType'] == 'image/png' and 'bufferView' in img
    return {'baseline': record['version'], 'lods': 2, 'requiredNodes': len(REQUIRED)}


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Host release check requires Python assertions.')
    print(json.dumps(verify_refinement(), indent=2))
