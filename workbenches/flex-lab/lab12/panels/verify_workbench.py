"""Exercise the released workbench's action selector and verify node visibility after each click."""
import argparse
import base64
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import sync_playwright

LAB=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(LAB))
from lab12.qa.capture import instrument

SEATS=('LEFT_FRONT','LEFT_REAR','RIGHT_FRONT','RIGHT_REAR')
TARGET='R03/robot/flex_robot_base_deck_rim_r02'
POSE={'eye':[-.904,-.018,-.064],'target':[-.203,-.080,-.217],'fov':33,'width':500,'height':310}


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('release',type=Path,help='R12 release with streaming page, models and studio.hdr')
    p.add_argument('output',type=Path)
    p.add_argument('--chromium')
    args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    release=args.release.resolve()
    source=release/'Flex_Lab_R12_Stream.html'
    report={'streamSHA256':sha256(source.read_bytes()).hexdigest(),'inspectedAsset':TARGET,'clicks':[]}
    with TemporaryDirectory() as temp,sync_playwright() as pw:
        directory=Path(temp)
        instrument(source,directory/'workbench.html')
        for name in ('models','studio.hdr'):
            (directory/name).symlink_to(release/name)
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(directory)))
        Thread(target=server.serve_forever,daemon=True).start()
        br=pw.chromium.launch(executable_path=args.chromium,args=['--no-sandbox','--use-gl=angle',
                '--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
        page=br.new_page(viewport={'width':480,'height':300})
        page.set_default_timeout(240000)
        errors=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        # Queue ordinary DOM clicks in the bootstrap microtask, so a software-GPU
        # runner can enter the inspector before the expensive first full-room frame.
        page.add_init_script("""(() => {
          // The controls change visibility synchronously. Draw only the requested
          // frames through the normal workbench renderer in this inspection test.
          window.requestAnimationFrame=()=>1;
          const first = new MutationObserver(() => {
            const app=window.flexReview, inspect=document.querySelector('#inspect');
            if (!app || !inspect || inspect.disabled || !app.state().ready) return;
            const row=document.querySelector('#assets [data-asset="R03/robot/flex_robot_base_deck_rim_r02"]');
            if (!row) return;
            first.disconnect();row.click();inspect.click();
          });
          first.observe(document,{subtree:true,attributes:true,childList:true});
        })()""")
        page.goto(f'http://127.0.0.1:{server.server_port}/workbench.html',wait_until='domcontentloaded')
        page.wait_for_function("document.querySelector('#clip option[value=\"cover/LEFT_FRONT\"]') && flexReview.state().preview",polling=100)
        def state():
            return {n['name']:n['visible'] for n in page.evaluate(
                "r12Proof.nodes('^R12_SIDE_COVER_(LEFT|RIGHT)_(FRONT|REAR)$',true)")}
        expected={'R12_SIDE_COVER_'+seat:True for seat in SEATS}
        assert state()==expected
        print('Inspector and 4 named meshes ready',flush=True)
        def screenshot(name):
            frame=page.evaluate("p=>r12Proof.frame(p)",POSE)
            raw=base64.b64decode(frame.pop('image'))
            (args.output/(name+'.png')).write_bytes(raw)
            return sha256(raw).hexdigest()

        for installed in (False,True):
            for seat in SEATS:
                command='cover/'+seat
                node='R12_SIDE_COVER_'+seat
                shown=page.evaluate("""id=>{
                    const menu=document.querySelector('#clip');
                    menu.value=id;
                    const label=menu.selectedOptions[0].label;
                    document.querySelector('#play').click();
                    return label;
                }""",command)
                expected[node]=installed
                page.wait_for_function("""([id,value])=>{const n=r12Proof.nodes('^'+id+'$',true);return n.length===1&&n[0].visible===value}""",
                                       arg=[node,installed],polling=100)
                actual=state()
                assert actual==expected,(seat,installed,actual)
                report['clicks'].append({'menuLabel':shown,'command':command,'visible':actual.copy()})
                print(shown,flush=True)
                (args.output/'controls.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
        assert not errors,errors
        report['restoreVerified']=True
        report['errors']=errors
        (args.output/'controls.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
        report['installedPNG']=screenshot('side-installed')
        page.evaluate("""()=>{const m=document.querySelector('#clip');m.value='cover/LEFT_FRONT';document.querySelector('#play').click()}""")
        assert not state()['R12_SIDE_COVER_LEFT_FRONT']
        report['oneRemovedPNG']=screenshot('side-one-removed')
        page.evaluate("""()=>{const m=document.querySelector('#clip');m.value='cover/LEFT_FRONT';document.querySelector('#play').click()}""")
        assert state()==expected
        br.close()
        server.shutdown()
    (args.output/'controls.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')


if __name__=='__main__':main()
