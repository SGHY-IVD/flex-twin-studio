"""Native orbit and first-person input against the fixed local workbench release."""
import argparse
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright


HERE=Path(__file__).resolve().parent


def run(entry,report,chromium):
    data={'entry':entry.name,'htmlSha256':sha256(entry.read_bytes()).hexdigest(),'checks':[],
          'pageErrors':[],'externalRequests':[]}
    server=None
    origin=None
    if '_Stream' in entry.name:
        class Handler(SimpleHTTPRequestHandler):
            def log_message(self,*_):pass
            def do_GET(self):
                if self.path=='/favicon.ico':
                    self.send_response(204);self.end_headers()
                else:super().do_GET()
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=entry.parent))
        Thread(target=server.serve_forever,daemon=True).start()
        origin=f'http://localhost:{server.server_port}'
    def passed(name):
        print(name,flush=True);data['checks'].append(name)
        report.parent.mkdir(parents=True,exist_ok=True)
        report.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')
    try:
        with sync_playwright() as pw:
            b=pw.chromium.launch(executable_path=chromium,args=['--no-sandbox','--disable-gpu-watchdog',
                                '--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
            data['browser']=b.version
            ctx=b.new_context(offline=not bool(origin),viewport={'width':1000,'height':660},device_scale_factor=.5)
            ctx.add_init_script(path=HERE/'interaction.js')
            p=ctx.new_page();p.set_default_timeout(120000)
            p.on('pageerror',lambda e:data['pageErrors'].append(str(e)))
            p.on('request',lambda r:data['externalRequests'].append(r.url) if r.url.startswith(('http:','https:'))
                 and (not origin or not r.url.startswith(origin+'/')) else None)
            p.goto(origin+'/'+entry.name if origin else entry.resolve().as_uri(),wait_until='domcontentloaded')
            wait=p.wait_for_function
            wait('window.flexReview?.state().ready && windowInteraction.pose')
            print('Room ready',flush=True)
            flags=p.evaluate('windowInteraction.meshFlags')
            for kind in ['side','door','pull']:
                actual=[r for r in flags if r['kind']==kind and r['visible']]
                assert actual and all(r['cast']==(kind=='pull') for r in actual),actual
            data['meshShadowFlags']=flags
            passed('Clear fixed panes and moving door panes omit solid shadows; visible pull casts a shadow')
            def click_pull():
                hit=p.evaluate('windowInteraction.pullPixel()')
                p.mouse.click(hit['x'],hit['y'])
                wait("!document.querySelector('#objectCard').hidden && !document.querySelector('#roomAction').hidden")
                assert '前门' in p.locator('#objectTitle').inner_text()
            click_pull()
            passed('Orbit click selects the closed front-door pull')
            side=p.evaluate('windowInteraction.side()')
            p.mouse.click(side['x'],side['y'])
            wait("id=>flexReview.state().selected===id && !!flexReview.state().selectedInstance",arg=side['targetId'])
            data['orbitSidePick']={**side,'selectedInstance':p.evaluate('flexReview.state().selectedInstance')}
            passed('Orbit click passes through fixed left window to the installed B1 component')
            # Native capture starts over the canvas, clear of the action and exit buttons.
            p.mouse.move(215,166)
            p.locator('[data-mode=walk]').focus();p.keyboard.press('Enter')
            wait("document.pointerLockElement && flexReview.state().immersive?.targetTitle==='Flex 前门'")
            closed=p.evaluate('windowInteraction.shadows')
            p.keyboard.press('e');wait('flexReview.state().doorProgress===1')
            opened=p.evaluate('windowInteraction.shadows')
            assert opened['pull']>closed['pull'] and opened['side']==closed['side']==opened['door']==closed['door']==0
            idle=p.evaluate('windowInteraction.shadows.pull')
            p.wait_for_timeout(350)
            assert p.evaluate('windowInteraction.shadows.pull')==idle
            data['shadowCounts']={'before':closed,'afterOpen':opened,'idleNewPullDraws':0}
            passed('Native Pointer Lock and E open the actual folding door; only opaque hardware draws a moving shadow')
            data['openDoorRay']=p.evaluate('windowInteraction.faceRaisedDoor()')
            print('Raised door ray',data['openDoorRay']['first'],flush=True)
            p.keyboard.press('e');wait('flexReview.state().doorProgress===0',timeout=30000)
            passed('E from a repeatable front observer closes the previously open door, using its nearest visible glass surface')
            assert max(abs(x) for x in p.evaluate('windowInteraction.pose'))<1e-6
            side=p.evaluate('windowInteraction.side()')
            # Q makes the released scene-focus module rescan the reticle at the
            # positioned camera, including while the demand-driven renderer rests.
            p.keyboard.press('q')
            beforeClick=p.evaluate('flexReview.state().immersive')
            data['firstPersonSideReticle']=beforeClick
            print('Reticle at B1',beforeClick,flush=True)
            assert beforeClick['target']==side['targetId'],beforeClick
            cdp=ctx.new_cdp_session(p)
            for event in ('mousePressed','mouseReleased'):
                cdp.send('Input.dispatchMouseEvent',{'type':event,'x':215,'y':166,'button':'left','clickCount':1})
            afterClick=p.evaluate('flexReview.state().immersive')
            data['firstPersonSidePick']=afterClick
            print('Native selection',afterClick,flush=True)
            assert afterClick['selected']==side['targetId'],afterClick
            passed('Locked first-person reticle and left click select the installed deck component through the fixed side window')
            p.keyboard.press('Escape');wait("!document.pointerLockElement && flexReview.state().mode==='orbit'")
            passed('Escape releases capture and restores orbit mode')
            assert not data['pageErrors'] and not data['externalRequests'],data
            data['passed']=True
            b.close()
    except Exception as exc:
        data.update(passed=False,failure=str(exc));raise
    finally:
        if server:server.shutdown();server.server_close()
        report.parent.mkdir(parents=True,exist_ok=True)
        report.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('entry',type=Path);parser.add_argument('report',type=Path);parser.add_argument('--chromium',default='/tmp/chromium')
    args=parser.parse_args();run(args.entry,args.report,args.chromium)
