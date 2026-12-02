"""Check the deployed touch gesture path using Chromium's native touch-event emulation."""
import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright


def run(html, chromium):
    checks=[];errors=[];network=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=chromium,args=['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage','--ignore-gpu-blocklist','--disable-gpu-watchdog'])
        ctx=browser.new_context(viewport={'width':412,'height':720},device_scale_factor=.65,has_touch=True,is_mobile=True,offline=True)
        page=ctx.new_page();page.set_default_timeout(180000)
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
        page.on('request',lambda r:network.append(r.url) if r.url.startswith(('https:','http:')) else None)
        page.goto(html.resolve().as_uri(),wait_until='domcontentloaded')
        wait=page.wait_for_function
        wait('window.flexReview?.state().ready && flexReview.state().calls>0')
        assert page.evaluate("matchMedia('(pointer: coarse)').matches && !matchMedia('(any-pointer: fine)').matches")
        def mark(label):checks.append(label);print(label,flush=True)
        page.locator('[data-mode=walk]').tap()
        wait("flexReview.state().immersive?.input==='touch' && flexReview.state().immersive.targetTitle==='Flex 前门'")
        assert not page.evaluate('!!document.pointerLockElement') and not page.locator('aside').is_visible()
        mark('touch mode without mouse capture')
        stage=page.locator('#view').bounding_box()
        x,y=stage['x']+stage['width']/2,stage['y']+stage['height']/2
        page.touchscreen.tap(x,y)
        wait("flexReview.state().immersive.selected==='R05/device/flex'")
        page.locator('#touchAction').tap()
        wait('flexReview.state().door')
        mark('tap selects the door; touch action opens it in the scene')
        cdp=ctx.new_cdp_session(page)
        def touch(kind,x=None,y=None):
            cdp.send('Input.dispatchTouchEvent',{'type':kind,'touchPoints':[] if x is None else [{'x':x,'y':y,'id':1}]})
        view=page.evaluate('flexReview.state().view')
        touch('touchStart',x,y);touch('touchMove',x+48,y+7);touch('touchEnd')
        page.wait_for_function('start=>flexReview.state().view.some((v,i)=>Math.abs(v-start[i])>.01)',arg=view)
        mark('native touch drag turns the camera')
        pos=page.evaluate('flexReview.state().pos')
        arrow=page.locator('[data-dir=KeyW]').bounding_box()
        touch('touchStart',arrow['x']+arrow['width']/2,arrow['y']+arrow['height']/2)
        page.wait_for_function('start=>flexReview.state().pos.some((v,i)=>Math.abs(v-start[i])>.001)',arg=pos)
        touch('touchEnd')
        mark('holding the on-screen direction control moves the camera')
        page.locator('#exitWalk').tap()
        wait("flexReview.state().mode==='orbit'");assert page.locator('aside').is_visible()
        mark('touch exit restores catalogue')
        result={'browser':browser.version,'input':'Chromium touch emulation, 412x720 CSS pixels','checks':checks,'errors':errors,'network':network}
        b_errors=errors or network
        browser.close()
        assert not b_errors,b_errors
        return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('page',type=Path);p.add_argument('--chromium',default='/tmp/chromium');p.add_argument('--report',type=Path)
    a=p.parse_args();r=run(a.page,a.chromium)
    if a.report:a.report.write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n')
    print(r)
