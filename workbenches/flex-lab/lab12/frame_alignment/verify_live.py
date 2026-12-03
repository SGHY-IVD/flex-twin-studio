"""Exercise the removable rear cover using the real packaged scene and deck HUD."""
import argparse
from functools import partial
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright


TC = 'R03/modules/flex_thermocycler_module_v2'
SNAP = """() => {
 const {placed} = flexReview.state(), hidden = new Set(flexReview.poses().hidden);
 return {
    coverPresent: !!flexReview.project('R124_A1_EXPANSION_COVER'),
    framePresent: !!flexReview.project('R124_DECK_UNDERFRAME'),
    coverVisible: !hidden.has('R124_A1_EXPANSION_COVER'),
    frameVisible: !hidden.has('R124_DECK_UNDERFRAME'),
    thermocyclerInstalled: placed.some(x=>x.assetId==='R03/modules/flex_thermocycler_module_v2'),
 };
}"""
READY = "window.flexReview?.state().ready && document.querySelector('#startup').hidden"


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def verify(entry, chromium):
    checks = {}
    with ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(entry.parent))) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=chromium, args=[
                    '--use-angle=swiftshader', '--enable-unsafe-swiftshader',
                    '--disable-dev-shm-usage', '--disable-gpu-watchdog'])
                page = browser.new_page(viewport={'width': 850, 'height': 510}, device_scale_factor=.60,
                                        reduced_motion='reduce')
                page.set_default_timeout(120000)
                url = f'http://127.0.0.1:{server.server_port}/{entry.name}'
                page.goto(url, wait_until='domcontentloaded')
                def record(label, installed):
                    check = page.evaluate(SNAP)
                    assert check['coverPresent'] and check['framePresent'] and check['frameVisible'], check
                    assert check['coverVisible'] is not installed and check['thermocyclerInstalled'] is installed, check
                    checks[label] = check
                    print(label, check, flush=True)
                def select_b1():
                    page.locator('#deckHudOpen').click()
                    page.locator('[data-slot="B1"]').click()
                    page.locator('#dhTarget').select_option('slot')
                page.wait_for_function(READY)
                record('default', False)
                select_b1()
                page.locator('[data-candidate="' + TC + '"]').click()
                page.locator('#dhApply').click()
                page.locator('#dhConfirm').click()
                page.wait_for_function("id => flexReview.state().placed.some(r=>r.assetId===id)", arg=TC)
                record('installed', True)
                page.reload(wait_until='domcontentloaded')
                page.wait_for_function(READY)
                page.wait_for_function("id => flexReview.state().placed.some(r=>r.assetId===id)", arg=TC)
                record('restored', True)
                select_b1()
                page.locator('#dhRemove').click()
                if page.locator('#dhConfirm').is_visible():
                    page.locator('#dhConfirm').click()
                page.wait_for_function("id => !flexReview.state().placed.some(r=>r.assetId===id)", arg=TC)
                record('removed', False)
                browser.close()
        finally:
            server.shutdown()
    return dict(sha256=hashlib.sha256(entry.read_bytes()).hexdigest(), checks=checks)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('entry', type=Path)
    parser.add_argument('--chromium')
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    result = verify(args.entry.resolve(), args.chromium)
    if args.report:
        args.report.write_text(json.dumps(result, indent=2)+'\n')
