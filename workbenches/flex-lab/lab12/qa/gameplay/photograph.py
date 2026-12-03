"""Frame both leaves of the open Flex from a repeatable first-person observer position."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from playwright.sync_api import sync_playwright
from verify import serve

# The page owns the renderer, WebGL state, installed equipment, door and lighting.
# Override only the position and aim of its existing camera in the final still.
FRAME = """
(() => {
  const tools=window.__THREE_DEVTOOLS__=new EventTarget();
  tools.addEventListener('observe',({detail:renderer})=>{
    if (!renderer.isWebGLRenderer) return;
    const previous=renderer.render;
    renderer.render=function(scene,camera,...args){
      if(camera.isPerspectiveCamera && !camera.isArrayCamera && scene.getObjectByName('FLEX_LAB_DEVICE')) {
        if(window.shotPose){
          camera.position.fromArray(window.shotPose.eye);
          camera.lookAt(...window.shotPose.target);
          camera.updateMatrixWorld(true);
        }
        window.readShot=()=>({
          eye:camera.position.toArray(), direction:camera.getWorldDirection(camera.position.clone()).toArray(),
          upper:scene.getObjectByName('FRONT_UPPER_DOOR_HINGE_X').rotation.x,
          lower:scene.getObjectByName('FRONT_LOWER_DOOR_HINGE_X').rotation.x, exposure:renderer.toneMappingExposure
        });
      }
      return previous.call(this,scene,camera,...args);
    };
  });
})();
"""


def photograph(entry, output, executable, clean=False):
    entry=entry.resolve()
    output.parent.mkdir(parents=True,exist_ok=True)
    pose={'eye':[1.36,1.60,-.03],'target':[.52,1.42,-1.16]}
    with serve(entry) as (url,origin),sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=executable,args=['--no-sandbox','--use-angle=swiftshader',
            '--enable-unsafe-swiftshader','--disable-gpu-watchdog','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':690,'height':428},device_scale_factor=.80,
                              reduced_motion='reduce',offline=not origin)
        page.set_default_timeout(150_000)
        page.add_init_script(FRAME)
        page.goto(url,wait_until='domcontentloaded')
        page.wait_for_function("window.flexWalkControls?.state().arrival.phase==='door-open' && document.querySelector('#startup').hidden && window.readShot")
        page.evaluate('p=>window.shotPose=p',pose)
        page.set_viewport_size({'width':1360,'height':820})
        page.wait_for_function("e=>readShot().eye.every((v,i)=>v===e[i])",arg=pose['eye'])
        screenshot_state=page.evaluate('({camera:readShot(),walk:flexWalkControls.state(),installed:flexReview.state().placed.length})')
        assert screenshot_state['walk']['mode']=='walk' and screenshot_state['installed']==8
        if clean:
            page.add_style_tag(content='#stage > :not(canvas){visibility:hidden!important}')
        page.screenshot(path=output,quality=96,timeout=120000)
        screenshot_state.update(pose=pose,entry=entry.name,sourceSHA256=sha256(entry.read_bytes()).hexdigest(),
                                screenshotSHA256=sha256(output.read_bytes()).hexdigest())
        output.with_suffix('.json').write_text(json.dumps(screenshot_state,indent=2)+'\n')
        browser.close()


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('entry',type=Path);a.add_argument('jpeg',type=Path);a.add_argument('--chromium',default='/tmp/chromium')
    a.add_argument('--clean',action='store_true',help='omit on-screen controls from the scene still')
    opt=a.parse_args();photograph(opt.entry,opt.jpeg,opt.chromium,opt.clean)
