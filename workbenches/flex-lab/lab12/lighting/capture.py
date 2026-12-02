"""Capture pixels from the normal workbench via the same presets and inspector buttons used by visitors."""
import argparse
import base64
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import re
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright


class QuietHTTP(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def render_inputs(entry):
    """Hash the production renderer, its lighting payloads, and the model registry independently of the poster."""
    raw = entry.read_bytes()
    scripts = {}
    for tag, payload in re.findall(rb'<script([^>]*)>(.*?)</script>',raw,flags=re.DOTALL):
        identity = re.search(rb'\bid="([^"]+)"',tag)
        name = identity[1].decode() if identity else 'application'
        if name in scripts:
            raise ValueError('Duplicate script '+name)
        scripts[name] = sha256(payload).hexdigest()
    return {'entry':entry.name, 'htmlSHA256':sha256(raw).hexdigest(), 'scriptsSHA256':scripts}


def capture(entry, output, chromium, views, pixel_ratio, inspect_finishes):
    output.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHTTP, directory=entry.parent))
    Thread(target=server.serve_forever, daemon=True).start()
    records = {**render_inputs(entry), 'views': {}}
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=chromium, args=[
                '--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader',
                '--disable-dev-shm-usage', '--ignore-gpu-blocklist', '--disable-gpu-watchdog',
                '--disable-renderer-backgrounding','--disable-background-timer-throttling'])
            records['browser'] = browser.version
            ctx = browser.new_context(viewport={'width': 1270, 'height': 792}, device_scale_factor=pixel_ratio)
            # Retain the real composited WebGL image for lossless readback without HTML controls.
            ctx.add_init_script("""const original = HTMLCanvasElement.prototype.getContext;
            HTMLCanvasElement.prototype.getContext = function(type, options, ...rest) {
              if(type === 'webgl2') options={...options,preserveDrawingBuffer:true};
              return original.call(this,type,options,...rest);
            };""")
            page = ctx.new_page()
            page.set_default_timeout(180000)
            errors = []
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(f'http://localhost:{server.server_port}/{entry.name}', wait_until='domcontentloaded')
            page.wait_for_function('window.flexReview && flexReview.state().ready && flexReview.state().calls>0')
            def shot(name):
                page.evaluate("() => new Promise(resolve=>requestAnimationFrame(resolve))")
                state = page.evaluate('''() => {const s=flexReview.state(), c=document.querySelector('#view');
                  return {position:s.pos,direction:s.view,mode:s.mode,selected:s.selected,shot:s.shot,
                    size:[c.width,c.height],drawCalls:s.calls,atlas:s.lightmap,contact:s.benchContact};}''')
                data = page.locator('#view').evaluate("c=>c.toDataURL('image/png').split(',')[1]")
                raw = base64.b64decode(data)
                (output/(name+'.png')).write_bytes(raw)
                state['pngSHA256'] = sha256(raw).hexdigest()
                records['views'][name] = state
                (output/'capture.json').write_text(json.dumps(records, indent=2)+'\n')
                print(name, state['size'], flush=True)
            for name in (v for v in ('device','wide','tips') if v in views):
                # Reset the selected preset immediately, so captures never interpolate an orbit flight.
                page.evaluate('''name => {
                    document.querySelector('[data-shot="'+name+'"]').click();
                    document.querySelector('#resetView').click();
                }''',name)
                shot(name)
            if 'inspect' in views:
                aid = 'R03/robot/flex_gripper'
                page.locator('#family').select_option('robot')
                page.locator(f'#assets [data-asset="{aid}"]').dispatch_event('click')
                page.locator('#inspect').dispatch_event('click')
                page.wait_for_function("flexReview.state().mode==='inspect' && flexReview.state().preview && document.querySelector('#load').hidden")
                shot('inspect')
                swatch = page.locator('#referenceLight')
                swatch.dispatch_event('click')
                assert swatch.get_attribute('aria-pressed') == 'true'
                if inspect_finishes:
                    shot('reference')
                swatch.dispatch_event('click')
                assert swatch.get_attribute('aria-pressed') == 'false'
                if inspect_finishes:
                    # Inspect the opposite face at the same height, then the metallic mounting plate.
                    bounds = page.locator('#view').bounding_box()
                    x = bounds['x'] + bounds['width']*.25
                    y = bounds['y'] + bounds['height']*.48
                    page.mouse.move(x, y)
                    page.mouse.down()
                    page.mouse.move(x + bounds['height']*.5, y)
                    page.mouse.up()
                    shot('back')
                    metal = 'R04/pipette/flex_96channel_mounting_plate'
                    page.locator('#family').select_option('pipette')
                    page.locator(f'#assets [data-asset="{metal}"]').dispatch_event('click')
                    page.wait_for_function("id=>flexReview.state().selected===id && flexReview.state().preview && document.querySelector('#load').hidden", arg=metal)
                    shot('metal')
                records['inspectorReferenceToggle'] = 'enabled, restored'
            if errors:
                raise RuntimeError(errors)
            (output/'capture.json').write_text(json.dumps(records, indent=2)+'\n')
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == '__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('entry',type=Path)
    cli.add_argument('output',type=Path)
    cli.add_argument('--chromium', default=None)
    cli.add_argument('--views',nargs='+',choices=['device','wide','tips','inspect'],default=['device','wide','tips','inspect'])
    cli.add_argument('--pixel-ratio',type=float,default=1)
    cli.add_argument('--inspect-finishes',action='store_true')
    args=cli.parse_args()
    capture(args.entry.resolve(),args.output,args.chromium,args.views,args.pixel_ratio,args.inspect_finishes)
