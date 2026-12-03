"""Build, validate and publish the four deck fixtures in both resolutions."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import os
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parents[1]
LAB = HERE.parent
REPO = LAB.parents[2]
sys.path[:0] = [str(LAB / 'deck_fit'), str(LAB.parent)]
from ordinary import FILES, placement
from verify import verify, triangles, ring, y_hits
from shaker_glb import read, write, worlds, locate
from lab12.bare_host.finish import finish
from lab12.refine125.paint import VARIANTS, variant_bindings
from lab09.build import validate_gltf
from deck_mount import SHANK_END, HEAD_TOP, DRIVE_DEPTH
import numpy as np

COVER = 'Flex_A1_Expansion_Cover'
ASSETS = (*FILES, COVER)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def finalize(path, key, level):
    doc, buf = read(path)
    if key in FILES:
        chassis = doc['nodes'][locate(doc, 'STANDARD_CHASSIS_MESH')]
        doc['asset'].setdefault('extras', {}).update(deckInterface=chassis['extras']['deckInterface'], ordinaryTileFinish=1, r125DeckFixtureDetail=True)
        mat = next(i for i, m in enumerate(doc['materials']) if m['name'] == 'MAT_FLEX_PAINT_SILVER')
        mappings = variant_bindings(doc, mat)
        extension = 'KHR_materials_variants'
        doc.setdefault('extensions', {})[extension] = {'variants': [
            {'name': v['label'], 'extras': {'fdt_palette_id': v['id']}} for v in VARIANTS]}
        if extension not in doc.setdefault('extensionsUsed', []):
            doc['extensionsUsed'].append(extension)
        for part in doc['meshes'][chassis['mesh']]['primitives']:
            if part['material'] == mat:
                part.setdefault('extensions', {})[extension] = mappings
                part.setdefault('extras', {})['fdt_material_slot'] = 'MAT_FIXTURE_DECK_TILE'
        write(path, doc, buf)
    finish(path, level, asset_key=key, micro_maps=('silver coating fine grain', 'brushed insert'))


def audit(root):
    profiles = json.loads((LAB / 'frame_alignment/measured-profiles.json').read_text())
    q = {'units': 'mm', 'assets': {}, 'placements': {}, 'mounts': {}}
    for level in (0, 1):
        paths = [root / f'{key}_LOD{level}.glb' for key in FILES]
        q['placements'][f'LOD{level}'] = placement(paths)
        q['mounts'].update(verify(paths)['cases'])
    for key in ASSETS:
        entry = {'authoring': f'Blender/{key}.blend', 'sourceSHA256': digest(HERE / 'Blender' / (key+'.blend')), 'products': []}
        q['assets'][key] = entry
        protected = ('A1_COVER_SHEET',) if key == COVER else ('STANDARD_CHASSIS_MESH', 'STANDARD_CENTER_INSERT_MESH')
        for level in (0, 1):
            path = root / f'{key}_LOD{level}.glb'
            model = read(path)
            doc, buf = model
            validate_gltf(doc, buf)
            poses = worlds(doc)
            matrices = {n['name']: poses[i] for i, n in enumerate(doc['nodes'])}
            node = lambda name: doc['nodes'][locate(doc,name)]
            if not level:
                reference = model
                base_pose = matrices
            if matrices.keys() != base_pose.keys():
                raise ValueError('LOD node inventory changed')
            for name, matrix in matrices.items():
                np.testing.assert_allclose(matrix, base_pose[name], rtol=0, atol=1e-8)
            for name in protected:
                np.testing.assert_allclose(triangles(model,{name}), triangles(reference,{name}), rtol=0, atol=1e-6)
            if key == COVER:
                sheet = triangles(model,{'A1_COVER_SHEET'})
                np.testing.assert_allclose(np.ptp(sheet.reshape(-1,3),axis=0), [247,1,profiles['expansionCover']['widthMm']], atol=.001)
                for side, (x,z) in zip(('LEFT','RIGHT'), profiles['capScrewCentresXZ']):
                    centre, _ = ring(sheet,x,z,-5.,2.5)
                    np.testing.assert_allclose(centre,[x,z],atol=.001)
                    np.testing.assert_allclose(matrices['DECK_INSTALL_SCREW_'+side][[0,2],3]*1000,[x,z],atol=.001)
            else:
                blue = triangles(model,{'STANDARD_BLUE_SPRING_CLIP_MESH'}).reshape(-1,3)
                assert blue[:,0].max()<32 and blue[:,2].max()< -52
                assert {m['name'] for m in doc['materials']} >= {'MAT_FLEX_BRUSHED_METAL_INSERT','MAT_FLEX_PAINT_SILVER','R125_DECK_CLIP_CLEAR','R125_DECK_CLIP_BLUE'}
                assert len(doc['extensions']['KHR_materials_variants']['variants']) == len(VARIANTS)
            screws = ['DECK_INSTALL_SCREW_LEFT', 'DECK_INSTALL_SCREW_RIGHT']
            assert node(screws[0])['mesh'] == node(screws[1])['mesh']
            for name in screws:
                origin = matrices[name][:3,3]*1000
                screw = triangles(model,{name}) - origin
                np.testing.assert_allclose([screw[:,:,1].min(),screw[:,:,1].max()], [SHANK_END,HEAD_TOP], atol=.004)
                hits = y_hits(screw,.03,.04)
                assert abs(hits[-1] - (HEAD_TOP-DRIVE_DEPTH)) < .005, (key, level, hits)
            nodes = [n for n in doc['nodes'] if 'mesh' in n]
            prims = [p for n in nodes for p in doc['meshes'][n['mesh']]['primitives']]
            entry['products'].append(dict(path='GLB/'+path.name, bytes=path.stat().st_size, sha256=digest(path),
                triangles=sum(doc['accessors'][p['indices']]['count']//3 for p in prims), primitives=len(prims)))
        hi,lo = entry['products']
        assert lo['triangles']<hi['triangles'] and lo['bytes']<hi['bytes']
    q['dependencies'] = {str(p.relative_to(REPO)):digest(p) for p in (
        HERE/'Blender/Flex_Deck_Finishes.blend', LAB/'caddies/Flex_Deck_Socket_Head.glb',
        REPO/'assets/material-archetypes/flex-paint-palettes.json',
        REPO/'shared-data/deck/definitions/5/ot3_standard.json',
        LAB/'bare_host/QA/receiver-pattern.json', LAB/'frame_alignment/measured-profiles.json')}
    return q


def build():
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        subprocess.run(['blender','-b','-t','3','--python-exit-code','1','-P',str(HERE/'Sources/native.py'),'--','export',str(root)],check=True)
        for key in ASSETS:
            for level in (0,1):
                finalize(root / f'{key}_LOD{level}.glb', key, level)
        report = audit(root)
        # Preserve the legacy application's native-space coordinate convention.
        for col, key in enumerate(FILES,1):
            doc, buf = read(root / f'{key}_LOD1.glb')
            parent = doc['nodes'][doc['scenes'][doc['scene']]['nodes'][0]]
            children = parent['children']
            parent['children'] = [len(doc['nodes'])]
            doc['nodes'].append(dict(name='REGISTERED_TILE_ASSEMBLY',translation=[.004212,0,-.005212],children=children))
            app_path = root / f'flex_deck_tile_col_{col}.glb'
            write(app_path, doc, buf)
            app, _ = read(app_path)
            src, _ = read(root / f'{key}_LOD1.glb')
            app_poses, src_poses = worlds(app), worlds(src)
            root_id = src['scenes'][src['scene']]['nodes'][0]
            for i, n in enumerate(src['nodes']):
                expected = src_poses[i].copy()
                if i != root_id:
                    expected[:3,3] += [.004212,0,-.005212]
                np.testing.assert_allclose(app_poses[locate(app,n['name'])],expected,rtol=0,atol=1e-8)
        for key in ASSETS:
            for level in (0,1):
                p = root / f'{key}_LOD{level}.glb'
                publish(p, HERE / 'GLB' / p.name)
        # Published fixed paths also serve older review pages and integration scripts.
        for key in ASSETS:
            old_dir = LAB / ('frame_alignment' if key == COVER else 'deck_fit/GLB')
            publish(root / f'{key}_LOD0.glb', old_dir / f'{key}.glb')
        for col in range(1,4):
            p = root / f'flex_deck_tile_col_{col}.glb'
            publish(p,REPO / 'assets/models/deck' / p.name)
        p = root / 'release.json'
        p.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
        publish(p,HERE / 'QA' / p.name)


def publish(source, target):
    tmp = target.with_suffix(target.suffix + '.partial')
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source,tmp)
    os.replace(tmp,target)


if __name__ == '__main__':
    build()
