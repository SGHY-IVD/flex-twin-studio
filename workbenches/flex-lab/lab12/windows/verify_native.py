"""Check that each plate is visible through a closed window in an ordinary glTF viewer."""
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

CAMERAS={'front':([.33,.29,.66],[.17,.066,-.09],37),'left':([-.68,.25,.015],[.12,.069,-.17],36)}
CASES=[('visible',False,''),('removeAll',False,'all'),('noPane',True,''),
       ('noPaneEmpty',True,'all'),('noRack',False,'D1_TIP_RACK'),
       ('noDeep',False,'D2_DEEP_PLATE'),('noFlat',False,'C2_PLATE')]


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass


def measure(images,a,b):
    diff=np.abs(images[a]-images[b]).max(2)
    return int(np.sum(diff>10))


def main():
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('old',type=Path,help='Original R05/device/flex.glb')
    arg.add_argument('new',type=Path,help='Updated R05/device/flex.glb')
    arg.add_argument('output',type=Path)
    arg.add_argument('--three',type=Path,required=True)
    arg.add_argument('--chromium')
    args=arg.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    report={}
    with TemporaryDirectory() as temp,sync_playwright() as pw:
        root=Path(temp)
        for k,src in {'stock.glb':args.old,'clear.glb':args.new,'three':args.three,
                      'view.html':Path(__file__).with_name('native-view.html')}.items():
            (root/k).symlink_to(src.resolve(strict=True))
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(root)))
        Thread(target=server.serve_forever,daemon=True).start()
        for edition in ('stock','clear'):
            browser=pw.chromium.launch(executable_path=args.chromium,args=['--no-sandbox','--use-gl=angle',
                '--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
            page=browser.new_page(viewport={'width':520,'height':320},device_scale_factor=1)
            page.goto(f'http://127.0.0.1:{server.server_port}/view.html?model=/{edition}.glb')
            page.wait_for_function('typeof draw==="function"',timeout=180000)
            for view,(eye,look,fov) in CAMERAS.items():
                images={}
                for case,off,mask in CASES:
                    nodes=page.evaluate('s=>draw(s)',dict(eye=eye,look=look,fov=fov,off=off,mask=mask))
                    assert len(nodes)==4,nodes
                    dest=args.output/(edition+'-'+view+'-'+case+'.png')
                    page.screenshot(path=str(dest))
                    with Image.open(dest) as im:
                        images[case]=np.asarray(im.convert('RGB'),dtype=np.int16)
                result={key:measure(images,'visible',hidden) for key,hidden in
                        [('rack','noRack'),('deep','noDeep'),('flat','noFlat'),('total','removeAll')]}
                result['withoutPanes']=measure(images,'noPane','noPaneEmpty')
                report[edition+'-'+view]=result
                print(edition,view,result,flush=True)
            browser.close()
        server.shutdown()
    (args.output/'visibility.json').write_text(json.dumps(report,indent=2)+'\n')
    for view in CAMERAS:
        updated=report['clear-'+view]
        # The left rack can physically cover the low plate in this projection.
        # Each plate must have visible contribution from the front.
        assert updated['rack']>100 and updated['total']>.6*updated['withoutPanes'],view
    for plate in ('flat','deep'):
        assert report['clear-front'][plate]>100,plate


if __name__=='__main__':main()
