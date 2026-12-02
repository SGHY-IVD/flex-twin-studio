"""Render the imported chassis at fixed camera poses and audit the probe assigned to each draw."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
POSES = {
    'rear':{'eye':[-.168788,.351,-1.030188], 'look':[.181212,.281,-.607188], 'fov':61},
    'side':{'eye':[-.905,-.018,-.064], 'look':[-.204,-.080,-.217], 'fov':33}
}
POINTS = [(235,90),(340,90),(435,95),(500,95)]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('r11',type=Path,help='R11 standalone base/chassis GLB')
    p.add_argument('r12',type=Path,help='R12 standalone base/chassis GLB')
    p.add_argument('output',type=Path)
    p.add_argument('--three',type=Path,required=True,help='Pinned Three.js package directory')
    p.add_argument('--chromium',help='Default uses the Playwright Chromium installation')
    args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    output={'bodyLocalCameras':POSES,'samplePixelCenters':POINTS,'views':{}}
    with TemporaryDirectory() as temp,sync_playwright() as pw:
        directory=Path(temp)
        for name,source in {'R11.glb':args.r11,'R12.glb':args.r12,'three':args.three,
                            'probe-view.html':HERE/'probe-view.html','baked':LAB/'lab08/lighting/baked',
                            'local-reflections.js':LAB/'lab08/lighting/local-reflections.js'}.items():
            (directory/name).symlink_to(source.resolve(strict=True))
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=str(directory)))
        Thread(target=server.serve_forever,daemon=True).start()
        br=pw.chromium.launch(executable_path=args.chromium,args=['--no-sandbox','--use-gl=angle',
            '--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
        ctx=br.new_context(viewport={'width':600,'height':375},device_scale_factor=1)
        for revision in ('R11','R12'):
            page=ctx.new_page()
            page.goto(f'http://127.0.0.1:{server.server_port}/probe-view.html?model={revision}')
            page.wait_for_function('typeof draw==="function"',timeout=90000)
            tests=[('rear','rear','base'),('side','side','base')]
            tests+=( [('off','rear','hide-ink'),('match','rear','match')] if revision=='R11'
                     else [('open','side','open')])
            for label,pose,action in tests:
                name=revision+'-'+label
                profile=page.evaluate('spec=>draw(spec)',{'test':action,**POSES[pose]})
                file=args.output/(name+'.png')
                page.screenshot(path=str(file))
                report={'test':action,'pose':pose,'draws':profile}
                if pose=='rear':
                    with Image.open(file) as im:
                        gray=np.asarray(im.convert('L'))
                    report['medianLuma9x9']=[int(np.median(gray[y-4:y+5,x-4:x+5])) for x,y in POINTS]
                output['views'][name]=report
            page.close()
        br.close()
        server.shutdown()
    (args.output/'probes.json').write_text(json.dumps(output,indent=2)+'\n')


if __name__=='__main__':
    main()
