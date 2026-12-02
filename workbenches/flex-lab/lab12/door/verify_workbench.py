"""Exercise the normal room, first-person, UV, shadow, and independent preview controls."""
import argparse
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright


# Three.js exposes the renderer to devtools. Observe its real camera and shadow calls
# without adding a review controller to the release or changing WebGL resources.
OBSERVER = """
(() => {
 const watched=window.__THREE_DEVTOOLS__=new EventTarget();
 const audit=window.doorAudit={cameras:[],samples:[],shadowFrames:new Set()};
 watched.addEventListener('observe',({detail:r})=>{
   if(!r.isWebGLRenderer)return;
   const render=r.render;
   r.render=function(scene,cam,...args){
     const obj=!cam.isCubeCamera && scene.getObjectByName('R12_FRONT_DOOR_PULL');
     if(obj){
       const state=window.flexReview?.state();
       if(state?.ready) {
         audit.camera=cam;audit.pull=obj;
         if(!obj.userData.observedShadows){
           obj.userData.observedShadows=true;
           obj.traverse(n=>{
             if(!n.isMesh)return;
             const prev=n.onBeforeShadow;
             n.onBeforeShadow=function(...xs){
               audit.shadowFrames.add(r.info.render.frame);return prev.apply(this,xs);
             };
           });
         }
         const up=scene.getObjectByName('FRONT_UPPER_DOOR_HINGE_X');
         const low=scene.getObjectByName('FRONT_LOWER_DOOR_HINGE_X');
         audit.samples.push([state.mode,state.doorProgress,up.rotation.x,low.rotation.x]);
       }
     }
     return render.call(this,scene,cam,...args);
   };
 });
 document.addEventListener('DOMContentLoaded',()=>{
  const css=document.createElement('style');
  css.textContent='body.immersive #stage,#stage{width:430px!important;height:332px!important;min-width:0!important;min-height:0!important;align-self:start!important;justify-self:start!important;}';
  document.head.append(css);
 });
 audit.hit=()=>{
   const obj=audit.pull, canvas=document.querySelector('#view'), box=canvas.getBoundingClientRect();
   for(const localX of [0,-.05,.05,-.10,.10,-.15,.15,-.20,.20]){
     const v=obj.localToWorld(obj.position.clone().set(localX,-.460,-.003)).project(audit.camera);
     const x=box.x+(v.x+1)*box.width/2, y=box.y+(1-v.y)*box.height/2;
     if(document.elementFromPoint(x,y)===canvas) return {x,y};
   }
   throw Error('Door pull is covered by an interface control');

 };
})()
"""


def verify(page_file, report, chromium):
    tests,errors,external=[],[],[]
    server=None
    if '_Stream' in page_file.name:
        class Handler(SimpleHTTPRequestHandler):
            def log_message(self,*args): pass
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=page_file.parent))
        Thread(target=server.serve_forever,daemon=True).start()
        origin=f'http://localhost:{server.server_port}'
        url=origin+'/'+page_file.name
    else:
        origin=None
        url=page_file.resolve().as_uri()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=chromium,args=['--no-sandbox','--disable-gpu-watchdog','--use-angle=swiftshader',
                                            '--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
            ctx=browser.new_context(offline=not bool(origin), viewport={'width':1000,'height':660},device_scale_factor=.5)
            ctx.add_init_script(OBSERVER)
            p=ctx.new_page();p.set_default_timeout(130000)
            p.on('pageerror',lambda e:errors.append(str(e)))
            p.on('request',lambda r:external.append(r.url) if r.url.startswith(('http:','https:'))
                 and (not origin or not r.url.startswith(origin+'/')) else None)
            p.goto(url,wait_until='domcontentloaded')
            wait=p.wait_for_function
            wait("window.flexReview?.state().ready && window.doorAudit?.pull")
            print('Room rendered',flush=True)
            def check(name):
                tests.append(name);print(name,flush=True)
            p.locator('[data-shot=device]').click()
            wait("Math.hypot(...flexReview.state().pos.map((v,i)=>v-[1.62,1.80,.57][i]))<.00001")
            p.evaluate("new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))")
            def click_pull():
                hit=p.evaluate('doorAudit.hit()')
                p.mouse.click(hit['x'],hit['y'])
                print('clicked pull',hit,p.locator('#objectTitle').inner_text(),flush=True)
                wait("!document.querySelector('#objectCard').hidden && !document.querySelector('#roomAction').hidden")
            click_pull()
            assert p.locator('#objectTitle').inner_text().startswith('Flex 前门')
            before=p.evaluate('doorAudit.shadowFrames.size')
            p.locator('#roomAction').press('Enter');wait('flexReview.state().doorProgress===1')
            after=p.evaluate('doorAudit.shadowFrames.size')
            assert after>before
            count=p.evaluate('doorAudit.samples.filter(s=>s[0]==="orbit" && s[1]>0 && s[1]<1 && s[2]<0 && s[3]<0).length')
            assert count
            p.wait_for_timeout(300)
            stable=p.evaluate('doorAudit.shadowFrames.size')
            p.wait_for_timeout(300)
            assert p.evaluate('doorAudit.shadowFrames.size')==stable
            p.locator('#roomAction').press('Enter');wait('flexReview.state().doorProgress===0')
            check('orbit click on the real pull; two hinges move; live shadow passes stop at rest')
            hepa='R03/hepa/flex_hepa_uv_module'
            p.locator('[data-tab=catalog]').click();p.locator('#search').fill(hepa)
            p.locator(f'#assets [data-asset="{hepa}"]').click()
            p.locator('#mountTo').select_option('TOP');p.locator('#mount').click()
            wait("flexReview.state().placed.some(x=>x.assetId.endsWith('flex_hepa_uv_module'))")
            eid=p.evaluate("flexReview.state().placed.find(x=>x.assetId.endsWith('flex_hepa_uv_module')).id")
            state="flexVisualLights.state("+json.dumps(eid)+")"
            for cmd in ['light/fanOn','light/uvOn']:
                p.locator('#clip').select_option(cmd);p.locator('#play').press('Enter')
            wait(state+".uv==='on'")
            p.locator('[data-mode=walk]').focus();p.keyboard.press('Enter')
            wait("document.pointerLockElement && flexReview.state().mode==='walk'")
            wait('flexReview.state().immersive?.targetTitle')
            print('native first-person aim',p.evaluate('flexReview.state().immersive'),flush=True)
            p.keyboard.press('e')
            wait(f"flexReview.state().door && {state}.uv==='blocked' && {state}.fan==='on'")
            wait('flexReview.state().doorProgress===1')
            p.keyboard.press('Escape'); wait("!document.pointerLockElement && flexReview.state().mode==='orbit'")
            check('native first-person E folds the same door and immediately trips the mounted UV simulation')
            bare='R03/robot/flex_robot_base_deck_rim_r02'
            p.locator('[data-tab=catalog]').click();p.locator('#search').fill(bare)
            p.locator(f'#assets [data-asset="{bare}"]').click();p.locator('#inspect').click()
            wait("flexReview.state().preview && !!document.querySelector('#clip option[value=\"frontDoor/toggle\"]')")
            p.locator('#clip').select_option('frontDoor/toggle');p.locator('#play').press('Enter')
            wait('doorAudit.samples.some(s=>s[0]==="inspect" && s[2]<-1.46 && s[3]<-2.35)')
            p.locator('#play').press('Enter')
            wait('doorAudit.samples.at(-1)[0]==="inspect" && Math.abs(doorAudit.samples.at(-1)[2])<.00001')
            assert p.evaluate('flexReview.state().doorProgress')==1
            check('bare-machine preview folds and closes independently of the open installed front door')
            assert not errors and not external,(errors,external)
            result={'entry':page_file.name,'sha256':sha256(page_file.read_bytes()).hexdigest(),'browser':browser.version,
                    'tests':tests,'movingShadowFrames':after-before,'additionalIdleShadowFrames':0,
                    'sampledMovingFrames':count,'externalRequests':external,'pageErrors':errors}
            report.parent.mkdir(parents=True,exist_ok=True)
            report.write_text(json.dumps(result,indent=2)+'\n');browser.close()
    finally:
        if server:server.shutdown();server.server_close()


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('page',type=Path);cli.add_argument('report',type=Path);cli.add_argument('--chromium',default='/tmp/chromium')
    args=cli.parse_args()
    verify(args.page,args.report,args.chromium)
