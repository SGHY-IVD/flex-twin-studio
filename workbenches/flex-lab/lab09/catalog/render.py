"""Capture two repeatable studio views of each standalone GLB in Chromium."""
import argparse
import base64
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]


def underside(asset_id):
    return (asset_id.endswith(('/ceiling','/opentrons_tough_pcr_auto_sealing_lid','/flex_stacker_labware_shuttle',
                               '/opentrons_flex_tiprack_lid','/opentrons_flex_lid_absorbance_plate_reader_module'))
            or asset_id.rsplit('/',1)[-1] in {'flex_96channel_1000','flex_96channel_200'})


def underside_frame(frames):
    second = dict(frames[1])
    eye = list(second['eye'])
    eye[1] = second['at'][1] - abs(eye[1] - second['at'][1])
    second['eye'] = eye
    return [frames[0],second]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('models', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--cameras', type=Path, help='Read the stored R08 frames to reproduce exactly the same camera poses.')
    parser.add_argument('--only', nargs='+', help='Recapture only these asset IDs with a complete reference camera file.')
    parser.add_argument('--browser', default=os.environ.get('CHROMIUM') or shutil.which('chromium'))
    args = parser.parse_args()
    models = args.models.resolve()
    rows = json.loads((LAB / 'assets-r08.json').read_bytes())['assets']
    ids = {r['id'] for r in rows}
    frames = json.loads(args.cameras.read_text()) if args.cameras else {}
    if args.only and (not args.cameras or not set(args.only) <= ids):
        parser.error('--only requires matching asset IDs and an existing reference camera file')
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if args.cameras and set(frames) != ids:
        parser.error('R08 reference camera IDs differ from the asset index')
    hash_file = out/'render-inputs.json'
    signatures = json.loads(hash_file.read_text()) if hash_file.is_file() else {}
    def digest(path):
        with path.open('rb') as data:
            result = hashlib.sha256()
            for block in iter(lambda: data.read(1024 * 1024), b''):
                result.update(block)
            return result.hexdigest()
    js_input = (HERE / 'viewer.js').read_bytes()
    settings = hashlib.sha256(js_input + (LAB/'lab08/package-lock.json').read_bytes()).hexdigest()
    environment_hash = digest(LAB/'lab08/pack/studio.hdr')

    node = LAB / 'lab08/node_modules'
    with tempfile.TemporaryDirectory() as scratch:
        js = Path(scratch) / 'viewer.js'
        subprocess.run([str(node/'.bin/esbuild'), '--bundle', '--format=esm', '--loader=js',
                        '--sourcefile=viewer.js', f'--outfile={js}'], cwd=node.parent,
                       input=js_input, check=True)
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                url = unquote(self.path.split('?')[0])
                if url == '/':
                    data, media = b'<!doctype html><script type="module" src="/viewer.js"></script>', 'text/html'
                elif url == '/viewer.js':
                    data, media = js.read_bytes(), 'text/javascript'
                elif url == '/environment':
                    data, media = (LAB/'lab08/pack/studio.hdr').read_bytes(), 'application/octet-stream'
                elif url.startswith('/model/') and url.endswith('.glb') and url[7:-4] in ids:
                    data, media = (models/url[7:]).read_bytes(), 'model/gltf-binary'
                else:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header('Content-Type',media)
                self.send_header('Content-Length',str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *_):
                pass
        with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server, sync_playwright() as pw:
            threading.Thread(target=server.serve_forever,daemon=True).start()
            browser = pw.chromium.launch(executable_path=args.browser,args=[
                '--no-sandbox','--disable-dev-shm-usage','--use-gl=angle','--use-angle=swiftshader',
                '--enable-unsafe-swiftshader','--ignore-gpu-blocklist'])
            page = browser.new_page()
            page.on('pageerror',lambda msg: print('Page error:',msg,flush=True))
            page.goto(f'http://127.0.0.1:{server.server_port}/')
            page.wait_for_function('typeof window.captureAsset === "function"')
            for index,row in enumerate(rows):
                key=row['id']
                if args.only and key not in args.only:
                    continue
                signature = {
                    'glb':digest(models/(key+'.glb')), 'settings':settings,
                    'environment':environment_hash, 'browser':browser.version,
                    'camera':frames.get(key)
                }
                if signatures.get(key)==signature and all((out/f'{index:03}-{v}.jpg').is_file() for v in (0,1)):
                    continue
                result=page.evaluate('([id,frames]) => window.captureAsset(id,frames)', [key,frames.get(key)])
                if not args.cameras and underside(key):
                    result=page.evaluate('([id,frames]) => window.captureAsset(id,frames)',[key,underside_frame(result['frames'])])
                frames[key]=result['frames']
                for view,payload in enumerate(result['images']):
                    (out/f'{index:03}-{view}.jpg').write_bytes(base64.b64decode(payload))
                if digest(models/(key+'.glb')) != signature['glb']:
                    raise RuntimeError(f'{key} changed during capture; rerun to resume')
                signature['camera'] = result['frames']
                signatures[key]=signature
                temp=hash_file.with_suffix('.tmp')
                temp.write_text(json.dumps(signatures))
                temp.replace(hash_file)
                if index%16==0: print(index,key,flush=True)
            (out/'cameras.json').write_text(json.dumps(frames,indent=1)+'\n')
            browser.close()

if __name__ == '__main__':
    main()
