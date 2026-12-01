"""Exercise the delivered file offline, including persisted assembly, the region layer and a moving part."""
import argparse,json,os,struct
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('page',type=Path,nargs='?',default=root/'output/Flex_Lab_R08.html')
parser.add_argument('--quick',action='store_true')
args=parser.parse_args()
exe=os.getenv('CHROMIUM') or next(str(p) for p in map(Path,['/tmp/chromium','/usr/bin/chromium']) if p.is_file())
errors=[];external=[];report={}
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=exe,args=['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage','--ignore-gpu-blocklist'])
    ctx=browser.new_context(viewport={'width':920,'height':600},accept_downloads=True,offline=True)
    page=ctx.new_page();page.set_default_timeout(150000)
    page.on('pageerror',lambda msg:errors.append(str(msg)[:6000]))
    page.on('console',lambda m:errors.append(m.text[:6000]) if m.type=='error' else None)
    page.on('request',lambda req:external.append(req.url[:200]) if req.url.startswith(('http:','https:')) else None)
    page.goto(args.page.resolve().as_uri(),wait_until='domcontentloaded')
    page.wait_for_function('window.flexReview && (flexReview.state().ready || flexReview.state().failed)')
    state=page.evaluate('flexReview.state()')
    assert state['ready'],errors
    report.update(runtime=state['revision'],catalog=state['count'],installed=len(state['placed']),lightmap=state.get('lightmap'),benchContact=state.get('benchContact'))
    print('INITIAL',report,errors[:2],flush=True)
    page.wait_for_function('flexReview.state().calls > 0')
    if not args.quick:
        wait=page.wait_for_function
        page.locator('[data-shot=device]').click()
        page.locator('#regions').click();assert page.locator('#regions').get_attribute('aria-pressed')=='true'
        page.locator('#regions').click()
        page.locator('[data-mode=photo]').click();assert page.locator('#productPhoto').evaluate("img=>img.complete && img.naturalWidth>=1000")
        page.locator('#exitInspect').click()
        print('REGION + PHOTO',flush=True);page.locator('[data-mode=walk]').click();start=page.evaluate('flexReview.state().pos')
        page.keyboard.down('w');page.wait_for_timeout(350);page.keyboard.up('w');assert start!=page.evaluate('flexReview.state().pos')
        page.locator('[data-mode=orbit]').click()
        page.locator('#family').select_option('modules')
        print('WALK',flush=True);mag='R03/modules/flex_magnetic_block_v1'
        page.locator(f'[data-asset="{mag}"]').first.click()
        page.locator('#mountTo').select_option('A2')
        page.locator('#mount').click()
        wait("flexReview.state().placed.some(e=>e.slot==='A2' && e.assetId.endsWith('magnetic_block_v1'))")
        print('MOUNTED',flush=True);page.reload(wait_until='domcontentloaded');wait("window.flexReview && flexReview.state().ready && flexReview.state().placed.some(e=>e.slot==='A2' && e.assetId.endsWith('magnetic_block_v1'))")
        print('RESTORED',flush=True);page.locator('[data-tab=installed]').click();page.locator(f'#installed [data-asset="{mag}"]').first.click();page.locator('#remove').click()
        wait("!flexReview.state().placed.some(e=>e.slot==='A2' && e.assetId.endsWith('magnetic_block_v1'))")
        page.locator('[data-tab=catalog]').click();page.locator('#family').select_option('modules')
        print('REMOVED',flush=True);tc='R03/modules/flex_thermocycler_module_v2'
        page.locator(f'#assets [data-asset="{tc}"]').click();page.locator('#inspect').click();wait('flexReview.state().preview')
        page.locator('#play').click();assert page.evaluate('flexReview.state().playing')
        with page.expect_download() as d:page.locator('#export').click()
        b=Path(d.value.path()).read_bytes();gl=json.loads(b[20:20+struct.unpack_from('<I',b,12)[0]])
        assert any(n.get('extras',{}).get('fdt_render_layer')=='engineering' for n in gl['nodes'])
        report.update(walk=True,photo=True,persist=True,mountAndRemove=True,engineeredOutlines=True,animation=True,exportFilename=d.value.suggested_filename)
    report.update(network=external,errors=errors)
    out=root/'qa'/('preflight.json' if args.quick else 'browser.json')
    out.write_text(json.dumps(report,ensure_ascii=False,indent=2,default=str))
    print('TEST',report,flush=True)
    assert not errors and not external
    browser.close()
