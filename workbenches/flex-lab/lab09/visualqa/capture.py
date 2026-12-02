"""Capture the released WebGL workbench at repeatable camera coordinates."""
import argparse
import base64
import hashlib
import json
import math
import os
import re
import shutil
import tempfile
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
SHOTS = json.loads((HERE / 'shots.json').read_text(encoding='utf-8'))
BROWSER_ARGS = ['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader',
                '--enable-unsafe-swiftshader', '--disable-dev-shm-usage', '--ignore-gpu-blocklist']


def instrument(source, dest):
    """Expose the camera already used by flexReview; keep the production bundle intact."""
    html = source.read_text(encoding='utf-8')
    pos = html.rindex('window.flexReview={')
    contract = html[pos:html.index('</script>', pos)]
    fields = {'__CAMERA__': r'pos:([\w$]+)\.position\.toArray',
              '__RENDERER__': r'calls:([\w$]+)\?\.info\.render\.calls',
              '__ROOT__': r'roomClosed:([\w$]+)\?',
              '__PREVIEW__': r'preview:!!([\w$]+)',
              '__BOUNDS__': r'let [\w$]+=([\w$]+)\([\w$]+\)\.getCenter\('}
    hook = (HERE / 'camera-hook.js').read_text(encoding='utf-8')
    for field, pattern in fields.items():
        match = re.search(pattern, contract)
        if not match:
            raise ValueError(f'The flexReview contract changed for {field}')
        hook = hook.replace(field, match[1])
    dest.write_text(html[:pos] + hook + html[pos:], encoding='utf-8')


def studio_pose(bounds, shot, aspect):
    """Fit the eight oriented screen projections of the world-space bounds."""
    lower, upper = bounds
    at = [(a+b)/2 for a,b in zip(lower,upper)]
    half = [(b-a)/2 for a,b in zip(lower,upper)]
    direction = shot['offset']
    def unit(v):
        length = math.sqrt(sum(x*x for x in v))
        return [x/length for x in v]
    def dot(a,b):
        return sum(x*y for x,y in zip(a,b))
    back = unit(direction)
    right = unit([back[2],0,-back[0]])
    up = [right[2]*back[1], back[2]*right[0]-back[0]*right[2], -right[0]*back[1]]
    fov = 35
    tangent = math.tan(math.radians(fov/2)) * shot['fill']
    distance = 0
    for i in (-1,1):
        for j in (-1,1):
            for k in (-1,1):
                corner = [half[0]*i,half[1]*j,half[2]*k]
                depth = dot(corner,back)
                distance = max(distance,depth+abs(dot(corner,right))/(aspect*tangent),
                               depth+abs(dot(corner,up))/tangent)
    return {'eye':[at[i]+back[i]*distance for i in range(3)],'target':at,
            'fov':fov,'near':max(0.0001, min(half)*0.02)}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('html', type=Path)
    cli.add_argument('output',type=Path)
    cli.add_argument('--lighting-pair',action='store_true',help='Capture the same chamber camera with R09 worklights disabled')
    cli.add_argument('--reference',type=Path,help='R08 capture.json to reuse exact numeric poses')
    cli.add_argument('--width',type=int,default=1080)
    cli.add_argument('--height',type=int,default=648)
    cli.add_argument('--shots',nargs='+',choices=['immersive',*SHOTS],default=['immersive',*SHOTS])
    args=cli.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    reference = json.loads(args.reference.read_text())['captures'] if args.reference else {}
    audit = {'source':args.html.name,'sha256':hashlib.sha256(args.html.read_bytes()).hexdigest(),
             'captures':{},'requests':[],'errors':[]}
    report = args.output / 'capture.json'
    if report.exists():
        old = json.loads(report.read_text())
        if old['sha256'] != audit['sha256']:
            raise ValueError('Output directory contains a different release')
        audit['captures'].update(old['captures'])
    def save():
        report.write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        page_file=Path(tmp)/'workbench.html'
        instrument(args.html,page_file)
        exe=os.environ.get('CHROMIUM') or os.environ.get('FLEX_CHROMIUM_BINARY')
        if not exe:
            exe=next((str(p) for p in (Path('/tmp/chromium'),Path(pw.chromium.executable_path)) if p.is_file()), None) or shutil.which('chromium')
        browser=pw.chromium.launch(executable_path=exe,args=BROWSER_ARGS)
        ctx=browser.new_context(offline=True, viewport={'width':args.width,'height':args.height},device_scale_factor=1)
        page=ctx.new_page()
        page.set_default_timeout(240000)
        page.on('pageerror',lambda err:audit['errors'].append(str(err)))
        page.on('console',lambda m:audit['errors'].append(m.text) if m.type=='error' else None)
        page.on('request',lambda req:audit['requests'].append(req.url) if req.url.startswith(('http:','https:')) else None)
        page.goto(page_file.as_uri(),wait_until='domcontentloaded')
        print('Loaded',args.html.name,flush=True)
        page.wait_for_function('window.flexReview && (flexReview.state().ready || flexReview.state().failed)')
        assert page.evaluate('flexReview.state().ready'), audit['errors']
        page.wait_for_function('flexReview.state().calls > 0')
        print('Rendered initial assembly',flush=True)
        def capture_walk():
            page.set_viewport_size({'width':args.width,'height':args.height})
            page.locator('[data-mode=walk]').focus()
            page.keyboard.press('Enter')
            page.wait_for_function("flexReview.state().mode==='walk'")
            page.evaluate('() => new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))')
            page.evaluate('flexCameraAudit.aimAtDoor()')
            # A real resize requests an ordinary frame, including in-scene focus feedback.
            page.set_viewport_size({'width':args.width+1,'height':args.height})
            page.set_viewport_size({'width':args.width,'height':args.height})
            page.evaluate('() => new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))')
            data=page.evaluate("""() => {
              const s=flexReview.state(), aside=document.querySelector('aside');
              return {eye:s.pos, direction:s.view, pointerLocked:!!document.pointerLockElement,
                      panelWidth:aside.getBoundingClientRect().width,viewport:[innerWidth,innerHeight]};
            }""")
            page.screenshot(path=str(args.output/'immersive.png'))
            audit['captures']['immersive']=data
            if data['pointerLocked']:
                cdp=ctx.new_cdp_session(page)
                for event,buttons in (('mousePressed',1),('mouseReleased',0)):
                    cdp.send('Input.dispatchMouseEvent',{'type':event,'x':0,'y':0,
                             'button':'left','buttons':buttons,'clickCount':1})
                page.wait_for_function("flexReview.state().immersive?.selected==='R05/device/flex'")
                page.evaluate('() => new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))')
                page.screenshot(path=str(args.output/'immersive-selected.png'))
                audit['captures']['immersive-selected']=page.evaluate('flexReview.state().immersive')
            page.evaluate("()=>{document.exitPointerLock?.();document.querySelector('[data-mode=orbit]').click()}")
            page.wait_for_function("flexReview.state().mode==='orbit'")
            save()
        for name in args.shots:
            if name=='immersive':
                capture_walk()
                continue
            print('Setting camera',name,flush=True)
            spec=SHOTS[name]
            asset=spec.get('asset')
            w,h=(max(1440,args.width),round(max(1440,args.width)*9/16)) if name=='cover' else (args.width,args.height)
            if not asset and page.evaluate('flexReview.state().preview'):
                page.evaluate("document.querySelector('[data-shot=device]').click()")
                page.wait_for_function("flexReview.state().mode==='orbit'")
            if asset:
                page.evaluate("""id=>{
                    const row=document.querySelector('#assets [data-asset="'+id+'"]');
                    if(!row)throw Error(id);
                    const inspecting=flexReview.state().mode==='inspect';
                    row.click();
                    if(!inspecting)document.querySelector('#inspect').click();
                }""",asset)
                page.wait_for_function("id=>flexReview.state().preview&&flexReview.state().selected===id",arg=asset)
            if name in reference:
                saved=reference[name]
                if saved['size'] != [w,h]:
                    raise ValueError(f'{name} viewport differs from reference')
                pose=saved['pose']
            elif asset and 'eye' not in spec:
                pose=studio_pose(page.evaluate('flexCameraAudit.bounds()'),spec,w/h)
            else:
                pose={k:spec[k] for k in ('eye','target','fov')}
                pose['near']=0.005
            if name in ('chamber','rails') and args.lighting_pair:
                page.evaluate('() => window.flexChamberLights.set(true)')
            capture_pose={**pose,'size':[w,h]}
            frame=page.evaluate('p=>flexCameraAudit.frame(p)',capture_pose)
            if frame['size']!=[w,h]:raise ValueError(f'{name} canvas dimensions differ')
            if name in reference and reference[name]['exposure']!=frame['exposure']:
                raise ValueError(f'{name} exposure differs')
            image=base64.b64decode(frame.pop('image').split(',',1)[1])
            image_path=args.output/f'{name}.png'
            image_path.write_bytes(image)
            if name=='cover':
                with Image.open(image_path) as source_image:
                    source_image.convert('RGB').save(args.output/'scene.jpg',quality=95,subsampling=0,optimize=True)
            audit['captures'][name]={'pose':pose,**frame,'asset':asset,
                'sha256':hashlib.sha256(image).hexdigest()}
            if name in ('chamber','rails') and args.lighting_pair:
                page.evaluate('() => window.flexChamberLights.set(false)')
                try:
                    dark=page.evaluate('p=>flexCameraAudit.frame(p)',capture_pose)
                    off=base64.b64decode(dark.pop('image').split(',',1)[1])
                    (args.output/f'{name}-unlit.png').write_bytes(off)
                    audit['captures'][f'{name}-unlit']={'pose':pose,**dark,'worklights':False,
                                                       'sha256':hashlib.sha256(off).hexdigest()}
                    audit['captures'][name]['worklights']=True
                finally:
                    page.evaluate('() => window.flexChamberLights.set(true)')
            save()
            print(name,frame['size'],flush=True)
        browser.close()
        save()
        if audit['errors'] or audit['requests']:
            raise ValueError('Unexpected browser errors or external traffic; inspect capture.json')


if __name__=='__main__':
    main()
