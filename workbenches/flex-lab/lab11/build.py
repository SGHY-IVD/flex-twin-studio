"""Rebuild the Flex tool finishes and both R11 workbench entry points from R10."""
import argparse
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
PACK = LAB / 'lab08/pack'
sys.path.insert(0, str(LAB))
INDEX = re.compile(rb'<script type="application/json" id="flex-pack-index">([^<]+)</script>')
PAGE_ZERO = b'<script type="application/octet-stream" id="flex-page-0">'
NARROW = {'R03/robot/flex_pipette_single', 'R03/robot/flex_pipette_8ch'}
HOSTS = {'R05/device/flex', 'room'}
WIDE = {'R04/pipette/flex_96channel_200', 'R04/pipette/flex_96channel_1000',
        'R04/pipette/flex_96channel_mounting_plate'}
GRIPPER = 'R03/robot/flex_gripper'


def digest(data):
    return sha256(data).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1, allow_nan=False) + '\n')


def build_models(base, out):
    from lab10.build import rest_anchors, triangles, validate_gltf
    from lab11.narrow.surface import apply as narrow
    from lab11.wide.surface import apply as wide
    from lab11.gripper.surface import apply as gripper
    import numpy as np

    spec = importlib.util.spec_from_file_location('release_pack', PACK / 'build.py')
    pack = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pack)
    previous = (base / 'assets-r10.json').read_bytes()
    manifest = json.loads(previous)
    rows = []
    for original in manifest['assets']:
        row = original.copy()
        aid = row['id']
        if row['model'] != 'models/' + aid + '.glb' or '..' in Path(aid).parts:
            raise ValueError('Invalid asset path ' + aid)
        src, dest = base / row['model'], out / row['model']
        data = src.read_bytes()
        if digest(data) != row['sha256']:
            raise ValueError('R10 model differs from manifest: ' + aid)
        row.update(r10Sha256=row['sha256'], r11Layers=[])
        tasks = [(name, layer) for name, layer, ids in (
            ('narrow', narrow, NARROW), ('wide', wide, WIDE | HOSTS),
            ('gripper', gripper, {GRIPPER} | HOSTS)) if aid in ids]
        if tasks:
            doc, binary = pack.read_glb(src)
            anchors = rest_anchors(doc)
            animations = pack.compact(doc.get('animations', []))
            roots = [n.get('extras', {}).get('fdt_module_motion') for n in doc['nodes']]
            scene_motion = [s.get('extras', {}).get('fdt_module_motion') for s in doc['scenes']]
            # Preserve the previous tracks as well as their channel declarations.
            streams = {sampler[k] for a in doc.get('animations', []) for sampler in a['samplers'] for k in ('input', 'output')}
            def track_bytes(i):
                a = doc['accessors'][i]; v = doc['bufferViews'][a['bufferView']]; start = v.get('byteOffset', 0)
                return (pack.compact(a), bytes(binary[start:start + v['byteLength']]))
            tracks = {i: track_bytes(i) for i in streams}
            for name, layer in tasks:
                before = digest(pack.compact(doc).encode())
                doc, binary = layer(doc, binary, aid)
                if before != digest(pack.compact(doc).encode()):
                    row['r11Layers'].append(name)
            after = rest_anchors(doc)
            for i, (name, matrix) in anchors.items():
                if i not in after or after[i][0] != name or not np.allclose(matrix, after[i][1], atol=2e-6, rtol=0):
                    raise ValueError(f'{aid}: moved existing anchor {name}')
            if (animations != pack.compact(doc.get('animations', [])) or any(track_bytes(i) != t for i,t in tracks.items())
                    or any(doc['nodes'][i].get('extras', {}).get('fdt_module_motion') != v for i,v in enumerate(roots))
                    or [s.get('extras', {}).get('fdt_module_motion') for s in doc['scenes']] != scene_motion):
                raise ValueError(f'{aid}: existing action data changed')
            validate_gltf(doc, binary)
            data = pack.encode_glb(pack.compact(doc), binary)
            row.update(triangles=triangles(doc), verifiedR10Datums=len(anchors), bytes=len(data), sha256=digest(data))
            print(aid, row['r11Layers'], len(data) - original['bytes'], flush=True)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        rows.append(row)
    changed = {r['id'] for r in rows if r['sha256'] != r['r10Sha256']}
    if not (NARROW | (WIDE - {'R04/pipette/flex_96channel_mounting_plate'}) | HOSTS | {GRIPPER}) <= changed:
        raise ValueError('A required standalone tool or installed instance was not updated')
    index = {'revision':'R11', 'r10ManifestSHA256':digest(previous),
             'studioHDRSha256':manifest['studioHDRSha256'], 'assets':rows}
    write_json(out / 'assets-r11.json', index)
    return index


def render_pages(base, out, index):
    stream = (base / 'Flex_Lab_R10_Stream.html').read_bytes()
    offline = (base / 'Flex_Lab_R10.html').read_bytes()
    reg = json.loads(INDEX.search(stream)[1])
    source_hashes = {r['id']:r['r10Sha256'] for r in index['assets']}
    if reg['models'] != source_hashes or digest((base / 'studio.hdr').read_bytes()) != index['studioHDRSha256']:
        raise ValueError('R10 viewer registry does not match the R10 asset pack')
    reg['models'] = {r['id']:r['sha256'] for r in index['assets']}
    def install(html, fragment, packed):
        m = INDEX.search(html)
        start = html.index(PAGE_ZERO) if packed else m.start()
        html = html[:start] + fragment + html[m.end():]
        for former, new in [(b'<div class="version">R10</div>', b'<div class="version">R11</div>'),
                            (b' R10</title>', b' R11</title>'),
                            (b'"_R10.glb"', b'"_R11.glb"')]:
            if html.count(former) != 1:
                raise ValueError('Unrecognized workbench shell')
            html = html.replace(former,new)
        return html
    # The R10 release contains the compiled viewer, lighting probes and a catalog
    # with the motion contracts on it. Only replace the published model pages.
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        stage = Path(tmp)
        for name in ['build.py','verify.py']:
            shutil.copyfile(PACK / name, stage / name)
        for name in ['catalog','families']:
            write_json(stage / (name+'.json'), reg[name])
        shutil.copyfile(base / 'studio.hdr', stage / 'studio.hdr')
        fragment = stage / 'offline.fragment'
        report = stage / 'report.json'
        subprocess.run([sys.executable, str(stage/'build.py'), '--published', '--base', str(out/'models'),
                        '--patched', str(stage/'models'), '--fragment', str(fragment), '--report', str(report)],check=True)
        normal = json.loads(report.read_bytes())['assets']
        if {k:v['sha256'] for k,v in normal.items()} != reg['models']:
            raise ValueError('Portable pack differs from published GLBs')
        (out/'Flex_Lab_R11.html').write_bytes(install(offline,fragment.read_bytes().rstrip(),True))
    payload = json.dumps(reg,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c').encode()
    tagged = b'<script type="application/json" id="flex-pack-index">'+payload+b'</script>'
    (out/'Flex_Lab_R11_Stream.html').write_bytes(install(stream,tagged,False))
    extractor = base / 'extract_models.py'
    if not extractor.is_file():
        extractor = LAB / 'lab10/extract_models.py'
    extract = extractor.read_text().replace('R10','R11').replace('assets-r10.json','assets-r11.json')
    (out/'extract_models.py').write_text(extract)
    shutil.copyfile(base/'studio.hdr',out/'studio.hdr')
    licenses = base / 'THIRD_PARTY_LICENSES.txt'
    if not licenses.is_file():
        licenses = LAB / 'lab08/ui/THIRD_PARTY_LICENSES.txt'
    shutil.copyfile(licenses,out/'THIRD_PARTY_LICENSES.txt')


def archive(out, index):
    common = ['assets-r11.json','Flex_Lab_R11_Stream.html','THIRD_PARTY_LICENSES.txt']
    changed = [r['model'] for r in index['assets'] if r['sha256'] != r['r10Sha256'] and r['id'] not in HOSTS]
    for name, files in [('Offline',common+['Flex_Lab_R11.html','extract_models.py']), ('Tools',changed)]:
        with ZipFile(out/f'Flex_Lab_R11_{name}.zip','w',ZIP_DEFLATED,compresslevel=6) as z:
            for file in files:
                z.write(out/file,file)
            for file in ['README.md','reference/README.md','reference/sources.json',
                         'narrow/README.md','narrow/reference-comparison.jpg','narrow/evidence.json',
                         'wide/README.md','wide/comparison.webp','wide/checks.json',
                         'gripper/README.md','gripper/sample.webp']:
                z.write(HERE/file,file)
            if name == 'Tools':
                subset = [r for r in index['assets'] if r['model'] in changed]
                z.writestr('manifest.json',json.dumps(subset,indent=1,ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',type=Path,default=LAB/'lab10/out')
    parser.add_argument('--out',type=Path,default=HERE/'out')
    parser.add_argument('--models-only',action='store_true')
    parser.add_argument('--reuse-models',action='store_true')
    args = parser.parse_args(); base, out = args.base.resolve(), args.out.resolve()
    if base==out or out in [HERE,LAB]:
        parser.error('Use a separate output directory')
    out.mkdir(parents=True,exist_ok=True)
    if not (base/'models/room.glb').exists():
        subprocess.run([sys.executable,str(base/'extract_models.py')],check=True)
    index = json.loads((out/'assets-r11.json').read_bytes()) if args.reuse_models else build_models(base,out)
    if not args.models_only:
        render_pages(base,out,index)
        archive(out,index)


if __name__=='__main__':
    main()
