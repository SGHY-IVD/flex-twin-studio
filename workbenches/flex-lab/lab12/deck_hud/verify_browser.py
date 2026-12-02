"""Inspect the real first-person HUD at phone and desktop sizes."""
import argparse
import json
import os
from pathlib import Path
from threading import Thread
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from playwright.sync_api import sync_playwright


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*_):
        pass


def run(entry, out, device, chromium):
    out.mkdir(parents=True,exist_ok=True)
    server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=entry.parent))
    Thread(target=server.serve_forever,daemon=True).start()
    mobile=device=='phone'
    width,height=(390,844) if mobile else (1240,785)
    report={'viewport':[width,height],'mobile':mobile,'errors':[]}
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=chromium,args=['--no-sandbox','--use-angle=swiftshader',
                '--use-gl=angle','--enable-unsafe-swiftshader','--disable-dev-shm-usage','--ignore-gpu-blocklist','--disable-gpu-watchdog'])
            ctx=browser.new_context(viewport={'width':width,'height':height},device_scale_factor=.75,
                is_mobile=mobile,has_touch=mobile,reduced_motion='reduce')
            page=ctx.new_page();page.set_default_timeout(120000)
            def page_error(e):
                report['errors'].append(str(e));print('page error',e,flush=True)
            page.on('pageerror',page_error)
            uri=f'http://localhost:{server.server_port}/{entry.name}'
            page.goto(uri,wait_until='commit')
            page.wait_for_function("window.flexReview?.state().ready && !document.body.hasAttribute('data-startup') && document.body.classList.contains('immersive')")
            print(device,'walk ready',flush=True)
            page.locator('#deckHudOpen').wait_for(state='visible')
            pos=page.evaluate('flexReview.state().pos')
            if mobile:page.locator('#deckHudOpen').tap()
            else:page.keyboard.press('f')
            page.wait_for_function("document.querySelector('#deckHud').open")
            print(device,'HUD opened',flush=True)
            assert page.locator('#dhGrid button').count()==12
            assert page.locator('#dhAux button').count()==2
            assert not page.locator('aside').is_visible()
            assert page.evaluate('!document.pointerLockElement')
            page.locator('[data-slot="B1"]').click()
            assert page.locator('#dhTarget option').count()>1
            print(device,'B1 targets',page.locator('#dhTarget').inner_text(),flush=True)
            candidate='R03/modules/temperature_module_v2_left'
            page.locator(f'[data-candidate="{candidate}"]').click()
            assert page.locator('#dhApply').inner_text()=='替换'
            actual=page.locator('#regions').get_attribute('aria-pressed')
            page.locator('#dhRegions').click()
            assert page.locator('#regions').get_attribute('aria-pressed')!=actual
            page.locator('#dhRegions').click()
            page.screenshot(path=out/(device+'.png'))
            report['bounds']=page.locator('#deckHud').bounding_box()
            report['horizontalOverflow']=page.locator('#deckHud').evaluate('e=>e.scrollWidth>e.clientWidth')
            assert not report['horizontalOverflow']
            assert report['bounds']['width']<=width
            page.locator('#dhApply').click()
            assert page.locator('#dhConfirmBox').is_visible() and page.locator('#dhEffects li').count()>=1
            report['confirmationFocus']=page.evaluate('document.activeElement.id')
            assert report['confirmationFocus']=='dhCancel'
            page.keyboard.press('Escape')
            assert page.locator('#deckHud').is_visible() and not page.locator('#dhConfirmBox').is_visible()
            assert page.locator('#dhStatus').inner_text()=='已取消'
            for _ in range(4):
                page.keyboard.press('Tab')
                assert page.evaluate("!!document.activeElement.closest('#deckHud')")
            if mobile:page.locator('#dhClose').tap()
            else:page.keyboard.press('f')
            assert not page.locator('#deckHud').is_visible()
            assert page.evaluate("flexReview.state().mode==='walk'")
            report['closedInput']=page.evaluate("document.body.dataset.walkInput")
            report['cameraShift']=page.evaluate('p=>Math.max(...flexReview.state().pos.map((v,i)=>Math.abs(v-p[i])))',pos)
            assert report['cameraShift']<1e-4
            assert not report['errors'],report['errors']
            (out/(device+'.json')).write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
            print(device,report,flush=True);browser.close()
    finally:
        server.shutdown();server.server_close()


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('entry',type=Path);cli.add_argument('out',type=Path)
    cli.add_argument('--device',choices=['phone','desktop'],required=True)
    cli.add_argument('--chromium',default=os.getenv('CHROMIUM'))
    a=cli.parse_args();run(a.entry.resolve(),a.out,a.device,a.chromium)
