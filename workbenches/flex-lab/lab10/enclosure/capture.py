"""Capture the same hardware-local camera poses in any GLB containing Flex."""
import argparse
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import json
import os
from pathlib import Path
import tempfile
from threading import Thread

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self,*args):
        pass


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('before',type=Path)
    cli.add_argument('after',type=Path)
    cli.add_argument('output',type=Path)
    cli.add_argument('--three',type=Path,default=HERE.parents[1]/'lab08/node_modules/three')
    cli.add_argument('--chromium',default=os.environ.get('CHROMIUM') or None)
    args=cli.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    cameras=json.loads((HERE/'cameras.json').read_text())
    with tempfile.TemporaryDirectory() as tmp,sync_playwright() as pw:
        tmp=Path(tmp)
        (tmp/'three').symlink_to(args.three.resolve(),target_is_directory=True)
        (tmp/'index.html').symlink_to(HERE/'viewer.html')
        http=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=str(tmp)))
        Thread(target=http.serve_forever,daemon=True).start()
        browser=pw.chromium.launch(headless=True,executable_path=args.chromium,args=[
            '--no-sandbox','--use-gl=angle','--use-angle=swiftshader',
            '--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
        try:
            for key,src in [('r09',args.before),('r10',args.after)]:
                (tmp/'model.glb').unlink(missing_ok=True)
                (tmp/'model.glb').symlink_to(src.resolve())
                page=browser.new_page(viewport={'width':760,'height':490},device_scale_factor=1)
                page.on('pageerror',lambda e:print(f'WebGL error: {e}',flush=True))
                page.on('console',lambda m:print(m.text,flush=True) if m.type=='error' else None)
                print('Loading',key,src,flush=True)
                page.goto(f'http://127.0.0.1:{http.server_port}',wait_until='load')
                page.wait_for_function('typeof window.captureHardware==="function"',timeout=120000)
                for name,pose in cameras.items():
                    page.evaluate('p=>captureHardware(p)',pose)
                    print('Capturing',key,name,flush=True)
                    page.screenshot(path=str(args.output/f'{key}-{name}.png'),timeout=60000)
                page.close()
        finally:
            browser.close()
            http.shutdown()
    font=ImageFont.load_default(size=18)
    pairs=(('mark','Front fascia'),('carry','Carry plug'),('data','AUX / USB-B / Ethernet'),
           ('power','IEC inlet and rocker'),('plate','Manufacturer label'),('side','Side USB bank'),('rear','Rear enclosure'))
    panel=Image.new('RGB',(830,len(pairs)*294+48),(24,28,33))
    d=ImageDraw.Draw(panel)
    for j,title in enumerate(('R09','R10')):
        d.text((j*410+12,12),title,font=font,fill='white')
    for i,(name,title) in enumerate(pairs):
        y=i*294+46
        for j,ver in enumerate(('r09','r10')):
            im=Image.open(args.output/f'{ver}-{name}.png')
            im.thumbnail((403,260),Image.Resampling.LANCZOS)
            panel.paste(im,(8+j*410,y))
        d.text((10,y+263),title,font=font,fill='white')
    panel.save(args.output/'enclosure-comparison.webp',quality=91,method=6)


if __name__=='__main__':
    main()
