"""Pack the current Flex products in a self-contained assembly viewer."""
import argparse
import base64
import gzip
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
sys.path.insert(0, str(LAB / 'deck_fit'))
from ordinary import FILES, placement


def build(output):
    fixtures = LAB / 'deck_assets/GLB'
    tiles = [fixtures / f'{stem}_LOD1.glb' for stem in FILES]
    models = {
        'host': LAB / 'bare_host/GLB/Flex_Bare_Host_LOD1.glb',
        **{f'col{i}': path for i, path in enumerate(tiles, start=1)},
        'cover': fixtures / 'Flex_A1_Expansion_Cover_LOD1.glb',
        'shaker': LAB / 'deck_fit/GLB/Flex_Heater_Shaker_GEN1_LOD1.glb',
        'temperature': LAB / 'deck_fit/GLB/Flex_Temperature_GEN2_LOD1.glb',
    }
    parts = []
    for key, path in models.items():
        packed = gzip.compress(path.read_bytes(), compresslevel=6, mtime=0)
        data = base64.b64encode(packed).decode('ascii')
        parts.append(f'<script type="application/octet-stream" data-asset="{key}">{data}</script>')
    seats = placement(tiles)
    modules = {'B1': 'shaker', 'C1': 'temperature'}
    layout = [dict(slot=s['slot'], xyz=s['translationM'], asset=modules.get(s['slot'], f"col{s['col']}")) for s in seats]
    assert len(set(s['slot'] for s in layout)) == len(layout) == 12
    bundle = (LAB / 'heater_shaker_master/Sources/review-shell.html.in').read_text()
    engine = bundle[bundle.index('<script>'):bundle.index('var Di=document.querySelector("main")')]
    js = (HERE / 'view.js').read_text()
    shell = (HERE / 'shell.html').read_text()
    output.write_text(shell.replace('<!-- MODELS -->', ''.join(parts)).replace('<!-- VIEWER -->', engine + 'const layout=' + json.dumps(layout) + ';\n' + js + '})();</script>'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    build(parser.parse_args().output)
