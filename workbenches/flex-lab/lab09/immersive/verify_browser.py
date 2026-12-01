"""Exercise native mouse capture and in-world controls on a locally opened workbench."""
import argparse
import base64
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright


def verify(html, executable, report=None, captures=None):
    errors, network, checks = [], [], []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=executable, args=[
            '--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader',
            '--enable-unsafe-swiftshader', '--disable-dev-shm-usage', '--ignore-gpu-blocklist', '--disable-gpu-watchdog'
        ])
        context = browser.new_context(viewport={'width': 680, 'height': 460}, device_scale_factor=0.65, offline=True)
        if captures:
            # Preserve the rendered 3D frame for readback only in this QA context.
            context.add_init_script("""const get = HTMLCanvasElement.prototype.getContext;
              HTMLCanvasElement.prototype.getContext = function(type, options, ...rest) {
                if (type === 'webgl2') options = {...options, preserveDrawingBuffer:true};
                return get.call(this,type,options,...rest);
              };""")
        page = context.new_page()
        page.set_default_timeout(150000)
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.on('console', lambda msg: errors.append(msg.text) if msg.type == 'error' else None)
        page.on('request', lambda req: network.append(req.url) if req.url.startswith(('http:', 'https:')) else None)
        page.goto(html.resolve().as_uri(), wait_until='domcontentloaded')
        page.wait_for_function('window.flexReview?.state().ready')
        walk_button = page.locator('[data-mode=walk]')
        lock = "document.pointerLockElement === document.querySelector('#view')"
        orbit = "flexReview.state().mode === 'orbit' && !document.pointerLockElement"
        def wait(expression):
            page.wait_for_function(expression)
        def record(check):
            checks.append(check)
            print(check, flush=True)
        def screenshot(name):
            if captures:
                captures.mkdir(parents=True, exist_ok=True)
                data = page.locator('#view').evaluate("c => c.toDataURL('image/png').split(',')[1]")
                (captures/name).write_bytes(base64.b64decode(data))
        # With DevTools the captured pointer starts at (0,0). Keyboard activation keeps
        # that position until the actual button press, without an artificial mouse warp.
        walk_button.focus()
        page.keyboard.press('Enter')
        wait(lock)
        wait("flexReview.state().immersive?.frame")
        assert not page.locator('aside').is_visible()
        assert page.locator('#view').evaluate("e => getComputedStyle(e).cursor") == 'none'
        record('pointer capture and full-width scene')
        print(page.evaluate('flexReview.state().immersive'), flush=True)
        wait("flexReview.state().immersive.targetTitle === 'Flex 前门'")
        # A button press at the captured pointer uses the center ray, independent of its screen position.
        devtools = context.new_cdp_session(page)
        for event in ['mousePressed', 'mouseReleased']:
            devtools.send('Input.dispatchMouseEvent', {'type':event, 'x':0, 'y':0, 'button':'left', 'clickCount':1})
        wait("flexReview.state().immersive.selected === 'R05/device/flex'")
        record('center-ray selection with visible corner frame')
        screenshot('immersive-door-selected.png')
        page.keyboard.press('e')
        wait('flexReview.state().door === true')
        record('front door opened in the scene')
        page.wait_for_timeout(650)
        screenshot('immersive-door-open.png')
        view = page.evaluate("""() => {
          window.observedMouseViews = [];
          window.addEventListener('mousemove', e => {
            if (e.isTrusted && (e.movementX || e.movementY)) observedMouseViews.push(flexReview.state().view);
          });
          return flexReview.state().view;
        }""")
        page.mouse.move(518, 311)
        page.wait_for_function('start => observedMouseViews.some(view => view.some((x,i) => Math.abs(x-start[i]) > 0.001))', arg=view)
        record('mouse look with no button held')
        start = page.evaluate('flexReview.state().pos')
        page.keyboard.down('w')
        page.wait_for_function('start => flexReview.state().pos.some((x,i) => Math.abs(x-start[i]) > 0.001)', arg=start)
        page.keyboard.up('w')
        record('walking with capture')
        page.keyboard.press('Escape')
        wait(orbit)
        assert page.locator('aside').is_visible()
        record('Escape releases capture and restores catalogue')
        # Browser anti-recapture delays vary after the default unlock gesture.
        page.wait_for_timeout(1600)
        walk_button.click()
        wait(lock)
        page.evaluate('document.exitPointerLock()')
        wait(orbit)
        record('re-enter and browser-driven release')
        # A browser denial is deterministic here. All successful capture tests above use the native API.
        page.evaluate("""() => {
          const canvas = document.querySelector('#view');
          canvas.requestPointerLock = () => Promise.reject(new DOMException('test denial','NotAllowedError'));
        }""")
        walk_button.click()
        wait("flexReview.state().mode === 'orbit' && !document.querySelector('#notice').hidden")
        assert page.locator('aside').is_visible()
        page.evaluate("delete document.querySelector('#view').requestPointerLock")
        walk_button.click()
        wait(lock)
        page.keyboard.press('Escape')
        wait(orbit)
        record('simulated permission denial and successful native retry')
        assert not errors and not network, (errors,network)
        result = {'browser': browser.version, 'renderer': 'SwiftShader', 'checks': checks, 'network': network, 'errors': errors}
        browser.close()
    if report:
        report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('page', type=Path)
    parser.add_argument('--chromium', default=os.getenv('CHROMIUM') or '/tmp/chromium')
    parser.add_argument('--report', type=Path)
    parser.add_argument('--capture-dir', type=Path)
    args = parser.parse_args()
    print(verify(args.page, args.chromium, args.report, args.capture_dir))
