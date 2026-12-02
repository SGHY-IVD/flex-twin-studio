"""Exercise the released offline interface and hash the instrument exports from its real buttons."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright


def verify(out, report, chromium):
    page_file = out / 'Flex_Lab_R11.html'
    rows = json.loads((out/'assets-r11.json').read_bytes())['assets']
    expected = {r['id']:r['sha256'] for r in rows if r['r11Layers'] and r['id'] not in ('room','R05/device/flex')}
    results, external, errors = {}, [], []
    with sync_playwright() as pw, TemporaryDirectory() as staging:
        browser = pw.chromium.launch(executable_path=chromium, args=['--no-sandbox','--use-angle=swiftshader',
                                     '--enable-unsafe-swiftshader','--disable-dev-shm-usage','--ignore-gpu-blocklist'])
        ctx = browser.new_context(offline=True,accept_downloads=True,viewport={'width':1040,'height':680})
        ctx.add_init_script("""document.addEventListener('DOMContentLoaded',()=>{const css=document.createElement('style');
          css.textContent='#stage{width:180px!important;height:134px!important;min-width:0!important;min-height:0!important;align-self:start!important;justify-self:start!important}';document.head.append(css);});""")
        page = ctx.new_page(); page.set_default_timeout(180000)
        page.on('request',lambda r:external.append(r.url) if r.url.startswith(('http:','https:')) else None)
        page.on('pageerror',lambda exc:errors.append(str(exc)))
        page.goto(page_file.resolve().as_uri(),wait_until='domcontentloaded')
        page.wait_for_function('window.flexReview && (flexReview.state().ready || flexReview.state().failed)')
        assert page.evaluate('flexReview.state().ready') and page.locator('.version').inner_text()=='R11'
        page.locator('[data-tab=catalog]').press('Enter')
        for aid, digest in expected.items():
            page.locator('#search').fill(aid)
            page.locator(f'#assets [data-asset="{aid}"]').press('Enter')
            page.wait_for_function('id=>flexReview.state().selected===id',arg=aid)
            with page.expect_download() as dl:
                page.locator('#export').press('Enter')
            download = dl.value
            dest = Path(staging) / download.suggested_filename
            download.save_as(dest)
            actual = sha256(dest.read_bytes()).hexdigest()
            assert actual==digest and dest.name==aid.replace('/','_')+'_R11.glb', (aid,actual,dest.name)
            results[aid]={'download':dest.name,'sha256':actual}
        assert not errors and not external, (errors,external)
        audit = {'htmlSha256':sha256(page_file.read_bytes()).hexdigest(),'browser':browser.version,
                 'exports':results,'pageErrors':errors,'httpRequests':external}
        browser.close()
    report.parent.mkdir(exist_ok=True,parents=True)
    report.write_text(json.dumps(audit,indent=2)+'\n')
    print('Verified instrument exports:',len(results))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path); p.add_argument('report',type=Path); p.add_argument('--chromium',default=os.getenv('CHROMIUM'))
    a=p.parse_args();verify(a.out,a.report,a.chromium)
