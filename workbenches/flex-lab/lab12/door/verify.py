"""Measure the native portable CAD poses and capture the actual glTF clip in Three.js."""
import argparse
from functools import partial
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
sys.path.insert(0, str(LAB))
from lab10.enclosure.capture import QuietHandler
from lab12.door.surface import HOSTS

CHECK = """
scene.background.set(0x738294);
const get = name => model.scene.getObjectByName(name);
const upper = get('FRONT_UPPER_DOOR_HINGE_X'), lower = get('FRONT_LOWER_DOOR_HINGE_X');
const pull = get('R12_FRONT_DOOR_PULL');
const reference = body.parent;
for(const name of ['R12_ROOF_HINGE_MOVING_LEAVES','R12_MIDDLE_HINGE_UPPER_LEAVES_AND_PINS',
                    'R12_MIDDLE_HINGE_LOWER_LEAVES','FRONT_DOOR_CLEAR_PC_UPPER','FRONT_DOOR_CLEAR_PC_LOWER'])
 if(!get(name)) throw Error('Missing '+name);
const spec = upper.userData.fdt_front_door;
const mixer = new T.AnimationMixer(model.scene);
function point(node,p) {
 return reference.worldToLocal(node.localToWorld(new T.Vector3(...p))).multiplyScalar(1000).toArray();
}
function clipAt(name,time) {
 mixer.stopAllAction();
 const clip = model.animations.find(c=>c.name===name);
 const action=mixer.clipAction(clip);
 action.setLoop(T.LoopOnce,1);action.clampWhenFinished=true;action.play();
 mixer.setTime(time*clip.duration);scene.updateMatrixWorld(true);
 const dot=[0,-.465754,-.00475]; // closed pull centre in the lower pivot frame
 return {rotationDegrees:[upper,lower].map(n=>n.rotation.x*180/Math.PI),
         roofAxis:point(upper,[0,0,0]),middleAxis:point(lower,[0,0,0]),pullCentre:point(pull,dot),
         attached:pull.parent===lower && lower.parent===upper};
}
window.inspectDoor=()=>[spec.openClip,spec.closeClip].map(s=>[0,.5,1].map(t=>clipAt(s,t)));
window.poseDoor=t=>clipAt(spec.openClip,t);
"""


def distance(p,q):
    return sum((x-y)**2 for x,y in zip(p,q))**.5


def verify(models,output,chromium):
    output.mkdir(parents=True,exist_ok=True)
    reference_html = (LAB/'lab10/enclosure/viewer.html').read_text()
    html = reference_html.replace('window.captureHardware=',CHECK+'\nwindow.captureHardware=')
    rows = {}
    with TemporaryDirectory() as directory, sync_playwright() as pw:
        temp = Path(directory)
        (temp/'three').symlink_to(LAB/'lab08/node_modules/three',target_is_directory=True)
        (temp/'index.html').write_text(html)
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=str(temp)))
        Thread(target=server.serve_forever,daemon=True).start()
        browser=pw.chromium.launch(executable_path=chromium,args=['--no-sandbox','--use-angle=swiftshader',
                                        '--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
        try:
            for aid in sorted(HOSTS):
                (temp/'model.glb').unlink(missing_ok=True)
                (temp/'model.glb').symlink_to((models/(aid+'.glb')).resolve())
                page=browser.new_page(viewport={'width':650,'height':540})
                errors=[]
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.goto(f'http://localhost:{server.server_port}/')
                page.wait_for_function('typeof window.inspectDoor==="function"',timeout=120000)
                opened,closed=page.evaluate('inspectDoor()')
                for o,c in zip(opened,reversed(closed)):
                    assert o['attached'] and distance(o['middleAxis'],c['middleAxis'])<.001
                    assert distance(o['pullCentre'],c['pullCentre'])<.001
                    assert distance(o['roofAxis'],opened[0]['roofAxis'])<.001
                    assert abs(distance(o['roofAxis'],o['middleAxis'])-210)<.001
                    assert abs(distance(o['pullCentre'],o['middleAxis'])-
                               distance(opened[0]['pullCentre'],opened[0]['middleAxis']))<.001
                assert distance(opened[0]['pullCentre'],opened[-1]['pullCentre'])>800
                if rows:
                    prior=next(iter(rows.values()))['open']
                    assert max(distance(a['pullCentre'],b['pullCentre']) for a,b in zip(prior,opened))<.003
                rows[aid]={'open':opened,'close':closed}
                if aid=='R05/device/flex':
                    for fraction in (0,.5,1):
                        page.evaluate('t=>poseDoor(t)',fraction)
                        page.evaluate('p=>captureHardware(p)',{'eye':[1.48,.82,1.64],
                                        'look':[.19,.40,.045],'fov':39})
                        page.screenshot(path=str(output/f'door-{int(fraction*100)}.png'))
                assert not errors,errors
                page.close()
        finally:
            browser.close();server.shutdown();server.server_close()
    (output/'portable-motion.json').write_text(json.dumps(rows,indent=2)+'\n')
    canvas=Image.new('RGB',(1380,420),(27,31,36));draw=ImageDraw.Draw(canvas)
    for i,(pct,caption) in enumerate(zip((0,50,100),('Closed','Lifting and folding','Open'))):
        im=Image.open(output/f'door-{pct}.png');im.thumbnail((459,380),Image.Resampling.LANCZOS)
        canvas.paste(im,(i*460,0))
        draw.text((i*460+14,388),f'{pct}%   {caption}',font=ImageFont.load_default(size=19),fill='white')
    canvas.save(output/'door-poses.webp',quality=91)
    print('All three released host variants agree to 0.003 mm',flush=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('models',type=Path);cli.add_argument('output',type=Path)
    cli.add_argument('--chromium',default='/tmp/chromium')
    args=cli.parse_args()
    verify(args.models,args.output,args.chromium)
