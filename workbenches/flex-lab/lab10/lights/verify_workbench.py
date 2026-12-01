"""Check the normal action panel, first-person door and attachment paths offline."""
import argparse
import hashlib
import json
from pathlib import Path
from playwright.sync_api import sync_playwright


def verify(page_path,report,chromium):
    checks,errors,network=[],[],[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=chromium,args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu-watchdog','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        ctx=browser.new_context(offline=True,viewport={'width':820,'height':520},device_scale_factor=1)
        p=ctx.new_page();p.set_default_timeout(150000)
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.on('request',lambda r:network.append(r.url) if r.url.startswith(('http:','https:')) else None)
        p.goto(page_path.resolve().as_uri(),wait_until='domcontentloaded')
        wait=p.wait_for_function
        wait('window.flexReview?.state().ready && window.flexVisualLights')
        def passed(message):
            print(message,flush=True);checks.append(message)
        def select_asset(asset):
            p.locator('[data-tab=catalog]').click()
            p.locator('#assets [data-asset="'+asset+'"]').click()
        def run(value):
            p.locator('#clip').select_option(value);p.locator('#play').click()
        hepa='R03/hepa/flex_hepa_uv_module'
        select_asset(hepa)
        p.locator('#mountTo').select_option('TOP')
        p.locator('#mount').click()
        wait("flexReview.state().placed.some(x=>x.assetId.endsWith('flex_hepa_uv_module') && x.slot==='TOP')")
        eid=p.evaluate("flexReview.state().placed.find(x=>x.assetId.endsWith('flex_hepa_uv_module')).id")
        state="window.flexVisualLights.state("+json.dumps(eid)+")"
        run('light/fanOn');run('light/uvOn');wait(f"{state}.fan==='on' && {state}.uv==='on'")
        passed('normal mount on TOP, front-panel fan and UV commands independently on')
        run('action/hepa-power-off');wait(f"{state}.fan==='off' && {state}.uv==='off'")
        passed('mechanism power-off removes UV and fan emission')
        run('action/hepa-power-on');run('light/fanOn');run('light/uvOn')
        wait(f"{state}.uv==='on'")
        p.locator('[data-mode=walk]').focus();p.keyboard.press('Enter')
        wait("document.pointerLockElement && flexReview.state().mode==='walk'")
        p.keyboard.press('e')
        wait(f"flexReview.state().door && {state}.uv==='blocked' && {state}.fan==='on'")
        passed('native first-person front-door operation trips UV only')
        p.keyboard.press('Escape')
        wait("flexReview.state().mode==='orbit' && !document.pointerLockElement")
        p.locator('[data-tab=installed]').click()
        p.locator('#installed [data-asset="'+hepa+'"]').click()
        p.locator('#remove').click();wait(f"{state}===null")
        passed('removal discards the circuit state')
        select_asset(hepa);p.locator('#inspect').click()
        wait("flexReview.state().mode==='inspect' && flexVisualLights.list('preview').some(i=>i.id==='uvOn')")
        run('light/uvOn');wait("flexVisualLights.state('preview')?.uv==='blocked'")
        passed('unmounted single-asset preview denies UV operation')
        assert not errors and not network,(errors,network)
        result={'file':page_path.name,'sha256':hashlib.sha256(page_path.read_bytes()).hexdigest(),'browser':browser.version,'renderer':'SwiftShader','checks':checks,'errors':errors,'network':network}
        report.parent.mkdir(parents=True,exist_ok=True);report.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
        browser.close()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('html',type=Path);p.add_argument('report',type=Path);p.add_argument('--chromium',default='/tmp/chromium')
    args=p.parse_args();verify(args.html,args.report,args.chromium)
