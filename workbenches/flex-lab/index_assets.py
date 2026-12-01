"""Regenerate the R08 asset ledger after restoring the authoring inputs."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import struct
import subprocess

ROOT = Path(__file__).resolve().parent
BASE = 'eaeae71487f77102c982d40a27897bceb48ecbdc'


def read_json(path):
    return json.loads(path.read_bytes())


def model_json(raw):
    length = struct.unpack_from('<I', raw, 12)[0]
    return json.loads(raw[20:20 + length])


def june_blobs():
    listing = subprocess.check_output(
        ['git', 'ls-tree', '-rz', BASE, '--', 'assets/models', 'assets/source/blender'],
        cwd=ROOT.parent.parent,
    )
    blobs = {}
    for item in listing.split(b'\x00'):
        if item:
            header, name = item.split(b'\t', 1)
            blobs[name.decode()] = header.split()[2].decode()
    return blobs


def make_index(blobs):
    models = {Path(path).stem: path for path in blobs
              if path.startswith('assets/models/') and path.endswith('.glb')}
    r07 = read_json(ROOT / 'lab07/pack/pack-verification.json')['assets']
    r08 = read_json(ROOT / 'lab08/pack/pack-verification.json')['assets']
    catalog = {row['id']: row for row in read_json(ROOT / 'lab08/pack/catalog.json')}
    catalog['room'] = {'title': '已装配房间', 'family': 'scene', 'role': 'assembled-scene'}
    repairs = read_json(ROOT / 'lab08/geometry/fix_plan.json')
    counts, entries = Counter(), []
    for asset_id, info in sorted(catalog.items()):
        relative = 'models/' + asset_id + '.glb'
        data = (ROOT / relative).read_bytes()
        previous = (ROOT / 'lab08/base' / relative).read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        old_digest = hashlib.sha256(previous).hexdigest()
        if digest != r08[asset_id]['sha256'] or old_digest != r07[asset_id]['sha256']:
            raise ValueError(f'{asset_id}: check the GLB exports and versioned pack reports')
        doc = model_json(data)
        old = model_json(previous)
        changed = old_digest != digest
        repaired = asset_id in repairs
        material = old.get('materials', []) != doc.get('materials', [])
        leaf = Path(asset_id).name
        june = models.get(leaf)
        native = f'assets/source/blender/labware/{leaf}.blend'
        row = dict(id=asset_id, title=info['title'], family=info['family'], role=info.get('role'),
                   model=relative, sha256=digest, r07Sha256=old_digest, r07BytesChanged=changed,
                   r08GeometryFix=repaired, r08MaterialsChanged=material, nodeCount=r08[asset_id]['nodes'],
                   anchorNamedNodes=r08[asset_id]['anchorsByNodeName'],
                   animationClips=[a.get('name', '') for a in doc.get('animations', [])],
                   workbenchCatalog=asset_id != 'room', mainAppUsesR08=False, juneSameBasenameModel=june)
        if june:
            row.update(juneSameBasenameBlend=native if native in blobs else None, juneModelGitBlob=blobs[june])
        counts.update(dict(modelCount=1, byteChangedFromR07=changed, geometryPatch=repaired,
                           materialChange=material, both=repaired and material, sameJuneBasename=bool(june),
                           sameJuneBlend=bool(row.get('juneSameBasenameBlend')), newToJuneByBasename=not june))
        entries.append(row)
    return dict(version='R08', juneBase=BASE, pathsRelativeTo='workbenches/flex-lab/',
                comparison='R07 is compared by full-file SHA-256, material JSON and geometry repair plan. '
                           'A same-basename June match is a candidate for migration. '
                           'Composed scenes and component assets may share shapes and anchors.',
                counts=dict(counts), assets=entries)


if __name__ == '__main__':
    index = make_index(june_blobs())
    (ROOT / 'assets-r08.json').write_text(json.dumps(index, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(index['counts'])
