"""Verify the three R12.5 chassis against the shipping R12.4 hosts."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from lab08.pack.build import capture_structure, compact, encode_glb, read_glb
from lab10.enclosure.geometry import read
from lab12.frame_alignment.surface import ASSETS, COVER, FRAME
from lab12.refine125.chassis.surface import apply, BLOCK_START, BLOCK_END


def mesh(doc, name):
    node = next(item for item in doc['nodes'] if item.get('name') == name)
    return doc['meshes'][node['mesh']]


def verify(baseline, destination=None):
    report = {}
    for aid in sorted(ASSETS):
        source = baseline / (aid + '.glb')
        doc, binary = read_glb(source)
        before = capture_structure(doc, binary)
        original_size = len(binary)
        original = mesh(doc, FRAME)['primitives'][0]
        index_r124 = read(doc, binary, original['indices']).reshape(-1, 3)
        cover = compact(mesh(doc, COVER))
        doc, binary = apply(doc, binary, aid)
        shell = capture_structure(doc, binary)
        assert before == shell and compact(mesh(doc, COVER)) == cover
        if destination:
            path = destination / (aid + '.glb')
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(encode_glb(compact(doc), binary))
            doc, binary = read_glb(path)
        before_retry = compact(doc)
        repeated_doc, repeated_binary = apply(doc, binary, aid)
        assert before_retry == compact(repeated_doc) and binary == repeated_binary
        silver, mounts, brace = mesh(doc, FRAME)['primitives']
        assert silver['attributes'] == mounts['attributes'] == original['attributes']
        assert doc['materials'][silver['material']]['name'] == 'R124_HARDWARE_SILVER'
        assert brace['material'] == silver['material']
        assert mounts['material'] == original['material']
        assert doc['materials'][mounts['material']]['name'] == 'R124_HARDWARE_BLACK'
        np.testing.assert_array_equal(read(doc, binary, silver['indices']).reshape(-1, 3),
                                      np.concatenate([index_r124[:BLOCK_START], index_r124[BLOCK_END:]]))
        np.testing.assert_array_equal(read(doc, binary, mounts['indices']).reshape(-1, 3),
                                      index_r124[BLOCK_START:BLOCK_END])
        brace_xyz = 1000 * read(doc, binary, brace['attributes']['POSITION'])
        np.testing.assert_allclose(brace_xyz.min(0), [-194.75, -34, -420.5], atol=.0001)
        np.testing.assert_allclose(brace_xyz.max(0), [-118.25, -8, -414.5], atol=.0001)
        foot = mesh(doc, 'R12_FLEX_FOOT_FL')
        pad = 1000 * read(doc, binary, foot['primitives'][0]['attributes']['POSITION'])
        np.testing.assert_allclose(pad.min(0), [-15, 0, -15], atol=.0001)
        np.testing.assert_allclose(pad.max(0), [15, 10.5, 15], atol=.0001)
        materials = [doc['materials'][p['material']]['name'] for p in foot['primitives']]
        assert materials == ['R12_SUPPORT_PAD_CHARCOAL', 'R12_SUPPORT_STEM_SATIN_STEEL']
        report[aid] = {'frameTriangleCounts': [doc['accessors'][p['indices']]['count'] // 3
                                               for p in (silver, mounts, brace)],
                       'footTriangleCounts': [doc['accessors'][p['indices']]['count'] // 3
                                              for p in foot['primitives']],
                       'binaryDeltaBytes': len(binary) - original_size,
                       'treeAndAnimationSHA256': shell}
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline_models', type=Path)
    parser.add_argument('--out', type=Path, help='Optional patched GLB root')
    args = parser.parse_args()
    print(json.dumps(verify(args.baseline_models, args.out), indent=2))
