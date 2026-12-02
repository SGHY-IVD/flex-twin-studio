"""Exercise a release page with native browser input and observe its rendered camera, mechanism and lights."""
import argparse
import base64
from contextlib import contextmanager
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import math
from pathlib import Path
from threading import Thread
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
TEMP = 'R03/modules/temperature_module_v2_left'
PLATE = 'R04/core/nest_96_wellplate_200ul_flat'


@contextmanager
def serve(entry):
    if '_Stream' not in entry.stem:
        yield entry.as_uri(), None
        return
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *unused):
            pass
        def do_GET(self):
            if self.path == '/favicon.ico':
                self.send_response(204)
                self.end_headers()
            else:
                super().do_GET()
    http = ThreadingHTTPServer(('127.0.0.1', 0), partial(Quiet, directory=entry.parent))
    Thread(target=http.serve_forever, daemon=True).start()
    origin = f'http://127.0.0.1:{http.server_port}'
    try:
        yield origin + '/' + entry.name, origin
    finally:
        http.shutdown()
        http.server_close()


def click_touch(page, selector):
    page.locator(selector).tap()


def validate_intro(rows, reduced=False):
    assert rows, 'No rendered camera and light samples'
    shots = [r for r in rows if not r['splash']]
    assert shots and rows[0]['calls'] and rows[0]['splash'], 'First WebGL frame or revealed room not recorded'
    initial, final = rows[0], shots[-1]
    lum = lambda r: r['status'][0][1]
    assert all(abs(r['exposure'] - .84) < .001 and r['ceiling'] for r in rows)
    assert abs(final['upper']) > 1.3 and abs(final['lower']) > 2.1, 'Dual door did not physically fold'
    for side in ('left','right'):
        assert math.isclose(final['rails'][side][0], 2.6, abs_tol=.025)
    assert .45 < final['spots'][0] < .50 and abs(lum(final)-1.5) < .06
    if reduced:
        assert math.dist(initial['camera'],final['camera']) < .015
        return {'first':initial,'last':final,'reducedMotion':True}
    assert abs(initial['upper']) < .02 and abs(initial['lower']) < .02
    assert math.dist(initial['camera'],final['camera']) > .08
    assert initial['camera'][1] > final['camera'][1] + .07
    # A frame after the splash has gone must show the door before the end pose.
    assert any(abs(s['upper']) < abs(final['upper'])*.90 for s in shots), 'Door motion was covered by startup'
    assert max(lum(r) for r in shots) > lum(final)*1.15, 'Visible status light never reached a breathing peak'
    assert min(lum(r) for r in rows) < lum(final)*.65
    partial = [r for r in shots if .01 < abs(r['upper']) < abs(final['upper'])*.985]
    assert partial, 'No real intermediate hinge frame displayed after startup'
    for side in ('left','right'):
        initial_light, end_light=initial['rails'][side],final['rails'][side]
        assert initial_light[0] < .4*end_light[0] and initial_light[1] < .4*end_light[1]
        assert any(initial_light[0]+.02 < r['rails'][side][0] < end_light[0]-.02 for r in partial)
    assert initial['spots'][0] < .4*final['spots'][0]
    assert math.dist(initial['pull'],final['pull']) > .35
    return {'first':initial,'beforeOpen':shots[0],'partial':partial[len(partial)//2],
            'breathPeak':max(shots,key=lum),'last':final,'samplesAfterSplash':len(shots),
            'maximumExposureDeviation':max(abs(.84-r['exposure']) for r in rows)}


def touch_drag(session, start, delta):
    x,y=start
    def send(kind, pts):
        session.send('Input.dispatchTouchEvent',{'type':kind,'touchPoints':pts})
    send('touchStart',[{'x':x,'y':y}])
    for k in range(1,5):
        send('touchMove',[{'x': x+delta[0]*k/4,'y':y+delta[1]*k/4}])
    send('touchEnd',[])


def run(args):
    entry=args.entry.resolve()
    args.output.mkdir(parents=True,exist_ok=True)
    output=args.output
    records={'entry':entry.name,'sha256':sha256(entry.read_bytes()).hexdigest(),'profile':args.profile,
             'errors':[],'externalRequests':[],'requests':[],'checks':[]}
    report=output/'verified.json'
    def save():
        report.write_text(json.dumps(records,indent=2,ensure_ascii=False)+'\n')
    def passed(name):
        records['checks'].append(name)
        save()
        print(name,flush=True)
    def snap(page, name):
        file=output/(name+'.jpg')
        if args.no_screens: return
        original=page.viewport_size
        if args.gallery_width:
            page.set_viewport_size({'width':args.gallery_width,'height':args.gallery_height})
            page.wait_for_function('w=>window.innerWidth===w',arg=args.gallery_width)
            page.wait_for_function('()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done(true))))')
        page.screenshot(path=file,quality=94,timeout=100000)
        if args.gallery_width:page.set_viewport_size(original)
        records.setdefault('images',{})[name]=sha256(file.read_bytes()).hexdigest()
    touch=args.profile=='touch'
    with serve(entry) as (url,origin),sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.chromium,args=['--no-sandbox','--use-angle=swiftshader',
            '--enable-unsafe-swiftshader','--disable-gpu-watchdog','--disable-dev-shm-usage'])
        ctx=browser.new_context(offline=not origin,viewport={'width':args.width,'height':args.height},
            device_scale_factor=args.dpr,is_mobile=touch,has_touch=touch,reduced_motion='reduce' if touch or args.profile=='config' else 'no-preference')
        if args.clip:ctx.add_init_script('window.flexGameplayCapture = true;')
        ctx.add_init_script(path=HERE/'observe.js')
        page=ctx.new_page()
        page.set_default_timeout(160000)
        page.on('pageerror',lambda e:records['errors'].append(str(e)))
        page.on('console',lambda m:print(m.text,flush=True) if m.text.startswith('[assembly]') else None)
        page.add_init_script('''window.addEventListener('flex:deck-installed',e=>console.info('[assembly] completed', e.detail?.id));''')
        page.on('console',lambda m:records['errors'].append(m.text) if m.type=='error' else None)
        def request(req):
            if not req.url.startswith(('http://','https://')):return
            if not origin or not req.url.startswith(origin+'/'):records['externalRequests'].append(req.url)
            else: records['requests'].append(urlparse(req.url).path)
        page.on('request',request)
        records['browser']=browser.version
        try:
            page.goto(url,wait_until='domcontentloaded')
            print('Opening real release',entry.name,flush=True)
            page.wait_for_function('window.flexGameplayAudit.current && document.querySelector("#startup")?.hidden')
            print('Room visible, real native frames arriving',flush=True)
            records['firstRevealedState']=page.evaluate('flexGameplayAudit.current')
            save()
            page.wait_for_function("""() => {
              const s=flexGameplayAudit.current;
              return !!s && !s.splash && Math.abs(s.lower)>2 && Math.abs(s.status[0][1]-1.5)<.055;
            }""")
            page.wait_for_timeout(350)
            rows=page.evaluate('flexGameplayAudit.frames')
            records['frames']=rows
            records['walk']=page.evaluate('flexWalkControls.state()')
            records['initialAssembly']=page.evaluate('flexReview.state().placed')
            save()
            try:
                records['intro']=validate_intro(rows,touch or args.profile=='config')
            except AssertionError as issue:
                records['introIssue']=str(issue)
                print('Intro assertion:', issue, flush=True)
            assert page.evaluate("flexReview.state().mode==='walk'")
            assert len(records['initialAssembly'])==8
            assert not page.evaluate('!!document.pointerLockElement')
            if 'introIssue' not in records:
                passed('Revealed first-person room, camera landing, two moving hinge nodes, startup emitters and stable room exposure')
            if args.clip:
                directory=output/'frames';directory.mkdir(exist_ok=True)
                imgs=page.evaluate('flexGameplayAudit.screenshots.map(({ms,row,image})=>({ms,presentationMs:row.presentationMs,image}))')
                for i,d in enumerate(imgs):
                    (directory/f'{i:03}.jpg').write_bytes(base64.b64decode(d['image']))
                (directory/'times.json').write_text(json.dumps([d['ms'] for d in imgs]))
                (directory/'presentation.json').write_text(json.dumps([d['presentationMs'] for d in imgs]))
                page.evaluate('window.flexGameplayCapture=false;flexGameplayAudit.screenshots.length=0')
            if args.profile=='gallery':
                print('Approaching the open Flex with native controls',flush=True)
                cx,cy=round(args.width*.55),round(args.height*.46)
                page.mouse.move(cx,cy);page.mouse.click(cx,cy)
                page.wait_for_function('document.pointerLockElement')
                for key,axis,direction,limit in [('d',0,1,1.24),('w',2,-1,-.28)]:
                    page.keyboard.down(key)
                    try:
                        page.wait_for_function('p=>flexReview.state().pos[p[0]]*p[1]>=p[2]',arg=[axis,direction,limit])
                    finally:page.keyboard.up(key)
                # All camera movement uses the same native controls as the visitor.
                old=page.evaluate('flexReview.state().view')
                page.mouse.move(cx-30,cy);cx,cy=cx-240,cy+3;page.mouse.move(cx,cy,steps=4)
                page.wait_for_function('old=>Math.hypot(...flexReview.state().view.map((n,i)=>n-old[i]))>.08',arg=old)
                for _ in range(3):
                    pose=page.evaluate('({pos:flexReview.state().pos,dir:flexReview.state().view})')
                    dx,dy,dz=[a-b for a,b in zip((.54,1.42,-1.04),pose['pos'])]
                    x,y,z=pose['dir']; az=math.atan2(dx,-dz)-math.atan2(x,-z)
                    pitch=math.atan2(dy, math.hypot(dx,dz))-math.asin(y)
                    if abs(az)+abs(pitch)<.04:break
                    cx,cy=cx+round(az/.0025),cy-round(pitch/.0025)
                    page.mouse.move(cx,cy)
                    page.wait_for_timeout(120)
                records['photoState']=page.evaluate('flexGameplayAudit.current')
                passed('Real W/D motion and native mouse turn position the observer at an oblique front window')
                snap(page,'First_Person_Open_Door')
                page.keyboard.press('f');page.locator('#deckHud').wait_for()
                page.locator('[data-slot="B1"]').click()
                page.locator('[data-candidate="'+TEMP+'"]').click()
                snap(page,'Deck_Configuration')
                passed('Native first-person approach and real B1 configuration photographed')
            elif args.profile=='offline':
                assert not records['requests'] and not records['externalRequests']
                passed('Standalone file finished its real WebGL opening with the network disabled')
            elif touch:
                assert records['walk']['input']=='touch'
                before=page.evaluate('flexReview.state().view')
                session=ctx.new_cdp_session(page)
                touch_drag(session,(args.width*.62,args.height*.42),(44,-20))
                page.wait_for_function('old=>Math.hypot(...flexReview.state().view.map((n,i)=>n-old[i]))>.025',arg=before)
                before=page.evaluate('flexReview.state().pos')
                btn=page.locator('#pad').bounding_box()
                xy={'x':btn['x']+btn['width']/2,'y':btn['y']+btn['height']/2}
                session.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[xy]})
                session.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':xy['x'],'y':xy['y']-btn['height']*.35}]})
                page.wait_for_function('old=>Math.hypot(...flexReview.state().pos.map((n,i)=>n-old[i]))>.025',arg=before)
                session.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
                click_touch(page,'#deckHudOpen');page.locator('#deckHud').wait_for()
                click_touch(page,'#dhClose')
                assert page.evaluate("flexWalkControls.state().input==='touch'")
                passed('Trusted touch swipe turns the camera, movement pad walks, deck menu opens and returns to touch')
            else:
                menu_flow(page,ctx,records,passed,snap,args.profile=='desktop')
            assert not records['errors'] and not records['externalRequests'],records
            assert 'introIssue' not in records, records.get('introIssue')
            records['pass']=True
            save()
        except BaseException as e:
            records['pass']=False;records['failure']=str(e)
            try:
                records['stateAtFailure']=page.evaluate('({ui:window.flexWalkControls?.state(),game:window.flexReview?.state(),current:window.flexGameplayAudit?.current,dialogs:[...document.querySelectorAll("dialog,[role=dialog]")].map(n=>({id:n.id,open:n.open,hidden:n.hidden,text:n.innerText.slice(0,900)}))})')
            except Exception:pass
            save()
            raise
        finally:browser.close()


def menu_flow(page,ctx,record,passed,snap,keyboard):
    state=lambda:page.evaluate('flexReview.state().placed')
    aim=lambda:page.evaluate('flexReview.state().view')
    assert page.evaluate('flexGameplayAudit.current.regionLayer && flexGameplayAudit.regionDraws>0')
    if keyboard:
        snap(page,'Open_Door')
        page.locator('#walkHelp').focus()
        page.keyboard.press('Enter')
        page.wait_for_function("document.pointerLockElement && flexWalkControls.state().input==='locked'")
        before=page.evaluate('flexReview.state().pos')
        page.keyboard.down('w')
        page.wait_for_function('old=>Math.hypot(...flexReview.state().pos.map((n,i)=>n-old[i]))>.04',arg=before)
        page.keyboard.up('w')
        original=aim()
        page.mouse.move(160,110)
        page.mouse.move(196,122,steps=4)
        if math.dist(original,aim()) <= .009:
            page.mouse.move(135,124,steps=3)
        record['pointer']={'before':original,'after':aim(),'locked':page.evaluate('document.pointerLockElement?.id')}
        record['pointer']['rotated']=math.dist(original,record['pointer']['after'])>.009
        passed('Native pointer lock and W movement')
        if record['pointer']['rotated']:passed('Native relative mouse rotation')
    page.keyboard.press('f')
    page.locator('#deckHud').wait_for()
    page.wait_for_function('!document.pointerLockElement')
    assert page.locator('#dhRegions').get_attribute('aria-pressed')=='true'
    page.locator('#dhRegions').click()
    page.wait_for_function('!flexGameplayAudit.current.regionLayer && !flexWalkControls.state().regions')
    hidden_draws=page.evaluate('flexGameplayAudit.regionDraws')
    page.locator('#dhRegions').click()
    page.wait_for_function('n=>flexGameplayAudit.current.regionLayer && flexGameplayAudit.regionDraws>n',arg=hidden_draws)
    record['regions']={'drawsWhileOff':hidden_draws,'drawsAfterReenable':page.evaluate('flexGameplayAudit.regionDraws')}
    passed('HUD region switch disables the camera layer and re-enables actual region line submissions')
    chosen=lambda asset:page.locator('[data-candidate="'+asset+'"]')
    menu=lambda:page.locator('#deckHud')
    page.locator('[data-slot="B1"]').click()
    page.locator('#dhTarget').select_option('slot')
    chosen(TEMP).click()
    snap(page,'Deck_Configuration')
    prev=state()
    page.locator('#dhApply').click();page.locator('#dhCancel').wait_for()
    record['confirmText']=menu().inner_text()
    page.locator('#dhCancel').click()
    assert state()==prev
    passed('Cancel preserves B1 heater shaker, adapter and all other installed items')
    page.locator('#dhApply').click();page.locator('#dhConfirm').click()
    page.wait_for_function("id=>flexReview.state().placed.some(r=>r.assetId===id&&r.slot==='B1')",arg=TEMP)
    current=state()
    new=next(r for r in current if r['slot']=='B1' and r['assetId']==TEMP)
    assert [r for r in prev if r['slot']!='B1']==[r for r in current if r['slot']!='B1']
    assert not any(r['slot']=='B1' and ('heater_shaker' in r['assetId'] or 'deep_well_adapter' in r['assetId']) for r in current)
    real=page.evaluate('flexReview.poses().additions.map(x=>x.id)')
    assert TEMP in real
    passed('Confirmed replacement loads the real compatible B1 module and removes its former dependent adapter')
    # The current module port may require an intermediate plate block.
    added=[]
    for level in range(3):
        choices=page.locator('#deckHud [data-candidate]').evaluate_all("ns=>ns.filter(n=>!n.disabled).map(n=>({id:n.dataset.candidate,text:n.innerText}))")
        if not choices:
            ports=page.locator('#dhTarget option').evaluate_all("ns=>ns.filter(n=>n.value!=='slot').map(n=>n.value)")
            assert ports,'Mounted module had no target port'
            page.locator('#dhTarget').select_option(ports[0])
            choices=page.locator('#deckHud [data-candidate]').evaluate_all("ns=>ns.filter(n=>!n.disabled).map(n=>({id:n.dataset.candidate,text:n.innerText}))")
        ids=[x['id'] for x in choices]
        item=next((x for x in ids if x==PLATE),None) or next((x for x in ids if 'wellplate' in x),None) or next((x for x in ids if '96' in x and ('block' in x or 'adapter' in x)),None)
        assert item,choices
        print('Choosing B1 child',item,flush=True)
        oldids=[r['id'] for r in state()]
        chosen(item).click();page.locator('#dhApply').click()
        page.wait_for_function("([item,old])=>flexReview.state().placed.some(r=>r.assetId===item&&r.slot==='B1'&&!old.includes(r.id))",arg=[item,oldids])
        added.append(next(r for r in state() if r['id'] not in oldids and r['assetId']==item))
        if 'wellplate' in item:break
    print('Attached B1 payload chain',added,flush=True)
    assert added[-1]['assetId'].find('wellplate')>=0 and all(r['parentId'] for r in added)
    record['installed']=added
    page.wait_for_function('flexGameplayAudit.installations.some(c=>c.visibleFrames>0)')
    record['installationFeedback']=page.evaluate('flexGameplayAudit.installations')
    before=state()
    page.locator('#dhClose').click()
    page.wait_for_function("document.querySelector('#deckHud').hidden || !document.querySelector('#deckHud').open && getComputedStyle(document.querySelector('#deckHud')).display==='none'")
    before_reload=page.evaluate("Object.entries(localStorage).filter(([k])=>k.includes('workspace')).map(([k,v])=>[k,JSON.parse(v)])")
    assert any(TEMP in json.dumps(v) for k,v in before_reload)
    print('Reloading persisted configuration',flush=True)
    page.reload(wait_until='domcontentloaded')
    page.wait_for_function("window.flexGameplayAudit?.current && document.querySelector('#startup').hidden && flexReview.state().doorProgress===1")
    after=state()
    def t(r):return (r['assetId'],r['slot'],r['id'],r['parentId'] or '')
    assert sorted(map(t,before))==sorted(map(t,after)),(before,after)
    record['restoredAssembly']=after
    passed('Compatible consumable mounted on B1 and exact parented assembly restored on reload')


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('entry',type=Path);a.add_argument('output',type=Path)
    a.add_argument('--profile',choices=('desktop','config','touch','offline','gallery'),default='desktop')
    a.add_argument('--width',type=int,default=1200);a.add_argument('--height',type=int,default=730)
    a.add_argument('--no-screens',action='store_true')
    a.add_argument('--gallery-width',type=int);a.add_argument('--gallery-height',type=int,default=820)
    a.add_argument('--dpr',type=float,default=1);a.add_argument('--clip',action='store_true')
    a.add_argument('--chromium',default='/tmp/chromium')
    run(a.parse_args())
