"""Render R11 and the silver-only revision with identical cameras and neutral illumination."""
import argparse
import json
from base64 import b64decode
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[2]
sys.path.insert(0,str(LAB))
from lab08.pack.build import compact, encode_glb, read_glb
from lab12.silver.surface import apply

SCENES=[
    ('Temperature Module GEN2  /  machined caddy', 'R03/modules/temperature_module_v2_left',
     dict(center=[.018,-.030,-.043], direction=[.27,1,.72], span=.184, isolate='CADDY_')),
    ('Flex 1-channel  /  silver-coated housing', 'R03/robot/flex_pipette_single',
     dict(center=[-.014,-.016,.003], direction=[.43,.2,-1], up=[1,0,0], span=.086)),
    ('Instrument sink  /  brushed stainless steel', 'R05/room/sink_basin',
     dict(center=[.07,-.10,.025], direction=[.27,1.1,.49], span=.36)),
]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('models',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--chromium')
    args=parser.parse_args()
    measurements=[]
    regions=[(346,159,372,178), (121,111,148,133), (351,194,379,217)]
    with TemporaryDirectory() as temp:
        data=Path(temp)
        (data/'three').symlink_to(LAB/'lab08/node_modules/three', target_is_directory=True)
        shutil.copyfile(HERE/'view.js',data/'view.js')
        (data/'index.html').write_text('''<!doctype html><meta charset="utf-8"><script type="importmap">{"imports":{"three":"/three/build/three.module.js","three/addons/":"/three/examples/jsm/"}}</script><script type="module" src="/view.js"></script>''')
        for i,(_,asset,_) in enumerate(SCENES):
            path=args.models/(asset+'.glb')
            shutil.copyfile(path,data/f'{i}a.glb')
            doc,binary=read_glb(path)
            doc,binary=apply(doc,binary,asset)
            (data/f'{i}b.glb').write_bytes(encode_glb(compact(doc),binary))
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=data))
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        images=[]
        try:
            with sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=args.chromium,args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
                page=browser.new_page();page.goto(f'http://127.0.0.1:{server.server_port}/')
                page.wait_for_function('!!window.shot')
                for i,(label,_,spec) in enumerate(SCENES):
                    row=[]
                    for version in 'ab':
                        b64=page.evaluate('([url,s])=>window.shot(url,s)',[f'/{i}{version}.glb',spec])
                        row.append(Image.open(BytesIO(b64decode(b64))).convert('RGB'))
                    images.append(row)
                    delta=np.abs(np.asarray(row[0],float)-np.asarray(row[1],float)).mean(2)
                    highpass=[]
                    means=[]
                    for pic in row:
                        luma=pic.convert('L')
                        box=regions[i]
                        values=np.asarray(luma.crop(box),float)
                        smooth=np.asarray(luma.filter(ImageFilter.GaussianBlur(3)).crop(box),float)
                        highpass.append(round(float(np.sqrt(np.mean((values-smooth)**2))),3))
                        means.append(round(float(values.mean()),2))
                    measurements.append({'asset':SCENES[i][1],'framePixels':[680,318],'cropXYXY':box,
                        'meanLumaR11R12':means,'highpassRmsR11R12':highpass,
                        'changedPixelFraction':round(float((delta>=4).mean()),4)})
                    print(label,measurements[-1],flush=True)
                browser.close()
        finally:server.shutdown()
    sheet=Image.new('RGB',(1384,1142),'#f1f1ee'); draw=ImageDraw.Draw(sheet)
    font=ImageFont.truetype('DejaVuSans.ttf',19)
    bold=ImageFont.truetype('DejaVuSans-Bold.ttf',21)
    draw.text((12,10),'R11',font=bold,fill='#1c2023')
    draw.text((692,10),'R12   /   silver finishes',font=bold,fill='#1c2023')
    for i,(row,(label,_,_)) in enumerate(zip(images,SCENES)):
        y=56+i*360;draw.text((12,y-9),label,font=font,fill='#1c2023')
        for j,pic in enumerate(row):sheet.paste(pic,(12+680*j,y+22))
    args.output.parent.mkdir(parents=True,exist_ok=True)
    sheet.save(args.output,quality=94,method=6)
    args.output.with_suffix('.json').write_text(json.dumps(measurements,indent=2)+'\n')


if __name__=='__main__':main()
