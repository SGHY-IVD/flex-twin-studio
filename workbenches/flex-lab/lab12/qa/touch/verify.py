"""Verify independent touch contacts with Chromium CDP and the release camera."""
import argparse
from base64 import b64decode
from contextlib import contextmanager
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import math
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

PLATE='R04/core/nest_96_wellplate_200ul_flat'
INIT="""(() => {
  window.touchProof={locks:0,blur:0,cancels:0,contacts:[],counts:[],active:new Set()};
  const a=touchProof, original=HTMLCanvasElement.prototype.requestPointerLock;
  if(original)HTMLCanvasElement.prototype.requestPointerLock=function(...args){a.locks++;return original.apply(this,args)};
  for(const ev of ['pointerdown','pointerup','pointercancel'])window.addEventListener(ev,e=>{
    if(e.pointerType!=='touch')return;
    a.contacts.push([e.type,e.pointerId,e.target.id,e.isTrusted]);
    if(ev==='pointerdown')a.active.add(e.pointerId);else a.active.delete(e.pointerId);
    a.counts.push(a.active.size);
    if(ev==='pointercancel'&&e.isTrusted)a.cancels++;
  },true);
  window.addEventListener('blur',e=>{if(e.isTrusted)a.blur++},true);
})();"""
STATE="""()=>{const s=flexReview.state(), i=flexWalkControls.state();return {p:s.pos,v:s.view,
  mode:s.mode,input:i.input,t:i.touch,open:!!document.querySelector('#deckHud')?.open,
  locks:touchProof.locks,locked:!!document.pointerLockElement};}"""


@contextmanager
def serve(path):
    if '_Stream' not in path.stem:
        yield path.as_uri()
        return
    class Handler(SimpleHTTPRequestHandler):
        def log_message(self,*args): pass
    server=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=path.parent))
    Thread(target=server.serve_forever,daemon=True).start()
    try: yield f'http://127.0.0.1:{server.server_port}/{path.name}'
    finally: server.shutdown();server.server_close()


class Touch:
    def __init__(self,page):
        self.p=page;self.cdp=page.context.new_cdp_session(page);self.pts={}
    def event(self,type_,points):
        self.cdp.send('Input.dispatchTouchEvent',{'type':type_,'touchPoints':points})
    def down(self,id,x,y):
        p={'id':id,'x':x,'y':y,'radiusX':5,'radiusY':5,'force':.7}
        self.pts[id]=p;self.event('touchStart',[p])
    def move(self,id,x,y):
        p=self.pts[id];p.update(x=x,y=y);self.event('touchMove',[p])
    def up(self,id):
        self.event('touchEnd',[self.pts.pop(id)])
    def cancel(self):
        self.event('touchCancel',[]);self.pts.clear()
    def pose(self):
        return self.p.evaluate(STATE)
    def stable(self,seconds=.42):
        a=self.pose();self.p.wait_for_timeout(seconds*1000);b=self.pose()
        assert math.dist(a['p'],b['p'])<.0015 and math.dist(a['v'],b['v'])<.0002, (a,b)
        return b
    def moved(self,a,distance=.027):
        try:
            self.p.wait_for_function("([p,d])=>Math.hypot(...flexReview.state().pos.map((x,i)=>x-p[i]))>d",arg=[a['p'],distance],timeout=12000)
        except Exception as error:
            raise AssertionError({'before':a,'now':self.pose(),'events':self.p.evaluate('touchProof.contacts')}) from error
        return self.pose()


def geom(p):
    return p.evaluate("""()=>{const r={};for(const id of ['pad','stickThumb','deckHudOpen','touchAction','nextAction','exitWalk']) {
      const e=document.getElementById(id);if(!e||!e.getClientRects().length)continue;
      const b=e.getBoundingClientRect(),x=b.x+b.width*.5,y=b.y+b.height*.5;
      r[id]={x,y,w:b.width,h:b.height,hit:e.contains(document.elementFromPoint(x,y))};
    }return r;}""")


def check_layout(p):
    r=geom(p);w=p.evaluate('innerWidth');h=p.evaluate('innerHeight')
    for key,v in r.items():
        assert v['x']-v['w']/2>=-.51 and v['x']+v['w']/2<=w+.51 and v['y']-v['h']/2>=-.51 and v['y']+v['h']/2<=h+.51,(key,v,w,h)
        if key!='stickThumb':assert v['hit'],(key,'obstructed',v)
    required={'pad','stickThumb','deckHudOpen','exitWalk'}
    assert required<=r.keys(),r
    buttons=[(k,v) for k,v in r.items() if k!='stickThumb']
    for i,(key,a) in enumerate(buttons):
        for other,b in buttons[i+1:]:
            assert abs(a['x']-b['x'])>=(a['w']+b['w'])/2-1 or abs(a['y']-b['y'])>=(a['h']+b['h'])/2-1,(key,other,'overlap')
    return r


def drive(t,i,dx,dy):
    r=geom(t.p)['pad'];x,y=r['x'],r['y']
    t.down(i,x,y);t.move(i,x+dx*r['w'],y+dy*r['h'])


def look_point(p):
    pt=p.evaluate("""()=>{const e=document.querySelector('#view');
      for(const y of [.42,.32,.5,.23])for(const x of [.75,.65,.84])if(document.elementFromPoint(innerWidth*x,innerHeight*y)===e)return [innerWidth*x,innerHeight*y];
      return null;}""")
    assert pt,'Right look surface covered'
    return pt


def run(entry,output,chromium,screenshot,profile):
    entry=entry.resolve();output.mkdir(parents=True,exist_ok=True)
    report={'html':entry.name,'sha256':sha256(entry.read_bytes()).hexdigest(),'checks':{},'errors':[]}
    def save(): (output/'touch.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    def passed(name,value=True):
        report['checks'][name]=value;save();print(name,flush=True)
    with serve(entry) as url,sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=chromium,args=['--no-sandbox','--disable-dev-shm-usage','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-gpu-watchdog'])
        ctx=b.new_context(viewport={'width':844,'height':390},has_touch=True,is_mobile=True,
                          device_scale_factor=1.35 if profile=='picture' else .42,reduced_motion='reduce',locale='zh-CN')
        ctx.add_init_script(INIT);p=ctx.new_page();p.set_default_timeout(90000)
        p.on('pageerror',lambda e: report['errors'].append(str(e)));p.goto(url,wait_until='domcontentloaded')
        p.wait_for_function("window.flexReview?.state().ready && flexWalkControls.state().input==='touch' && document.querySelector('#stickThumb')",timeout=180000)
        p.wait_for_function("document.querySelector('#startup').hidden && flexReview.state().doorProgress>.99",timeout=160000)
        report['browser']=b.version;report['coarse']=p.evaluate("matchMedia('(pointer:coarse)').matches")
        t=Touch(p)
        passed('landscape-controls',check_layout(p))
        if profile in ('all','picture'):
            # Check physical dead zone and graduated output before the review frame.
            pad=geom(p)['pad'];x0,y0=pad['x'],pad['y']
            t.down(7,x0,y0);t.move(7,x0+1,y0+1)
            assert t.pose()['t']['magnitude']==0
            t.move(7,x0+pad['w']*.13,y0)
            analog=t.pose()['t'];assert 0<analog['magnitude']<.9,analog
            t.up(7);passed('analog-dead-zone-and-partial-throw',analog)
            # Use the same phone CSS viewport at a higher pixel density for the review image.
            t.cdp.send('Emulation.setDeviceMetricsOverride',{'width':844,'height':390,'deviceScaleFactor':1.35,'mobile':True})
            p.wait_for_timeout(240);drive(t,4,.23,-.23);t.moved(t.pose(),.01)
            value=t.pose();assert value['t']['magnitude']>.1 and not value['locked'],value
            jpeg=t.cdp.send('Page.captureScreenshot',{'format':'jpeg','quality':88,'captureBeyondViewport':False})['data']
            target=screenshot or output/'mobile.jpg';target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(b64decode(jpeg))
            t.up(4);passed('joystick-held-photo',value)
            t.cdp.send('Emulation.setDeviceMetricsOverride',{'width':844,'height':390,'deviceScaleFactor':.62,'mobile':True})
        if profile=='picture':
            report['passed']=True;save();b.close();return
        if profile in ('all','behavior','collision'):
            # Start from the real entry pose, so the backwards path cannot meet
            # the side of a cabinet before reaching the wall.
            drive(t,4,0,.48)
            initial=t.pose();samples=[initial]
            for _ in range(70):
                p.wait_for_timeout(650)
                measured=t.pose();samples.append(measured)
                if len(samples)%5==0: print('wall progress',measured['p'],measured['t'],flush=True)
                if measured['p'][2]>1.85 and len(samples)>4 and abs(samples[-4]['p'][2]-measured['p'][2])<.004:break
            after=samples[-1];prev=samples[-4]
            assert 1.85<after['p'][2]<=1.9801 and abs(after['p'][2]-prev['p'][2])<.025,(initial,prev,after)
            t.up(4);t.stable();passed('room-wall-collision',{'from':initial['p'],'to':after['p'],'lastTravelNormal':after['p'][2]-prev['p'][2]})
            if profile=='collision':
                report['passed']=True;save();b.close();return
        if profile!='menu':
            # Steering and diagonal translation occur on two distinct trusted contacts.
            drive(t,4,.33,-.33);x,y=look_point(p);t.down(9,x,y)
            start=t.pose();t.move(9,x-55,y+13);after=t.moved(start)
            assert abs(after['t']['x'])>.2 and after['t']['forward']>.2 and math.dist(after['v'],start['v'])>.06,(start,after)
            assert after['t']['stickPointer']!=after['t']['lookPointer'] and after['t']['lookPointer'] is not None,after
            assert p.evaluate('Math.max(...touchProof.counts)')>=2
            passed('simultaneous-diagonal-and-look',{'before':start,'after':after})
            t.up(9);a=t.pose();after=t.moved(a)
            assert a['t']['lookPointer'] is None and math.dist(after['v'],a['v'])<.0003
            passed('release-look-keeps-motion')
            t.down(9,x,y);t.up(4);a=t.stable();t.move(9,x+45,y-15);after=t.pose()
            assert math.dist(a['v'],after['v'])>.04 and math.dist(a['p'],after['p'])<.0015
            t.up(9);t.stable();passed('release-stick-keeps-look-and-full-release-stops')
            drive(t,4,-.28,.28);t.down(9,x,y);t.cancel();s=t.stable()
            assert s['t']['magnitude']==0 and s['t']['lookPointer'] is None and p.evaluate('touchProof.cancels')>=2
            passed('native-two-pointer-cancel')
            # Browser focus moves to a same-origin test frame, yielding a trusted main-window blur.
            drive(t,4,-.35,0);cnt=p.evaluate('touchProof.blur');base=t.pose();t.moved(base,.012)
            p.evaluate("""()=>{let f=document.createElement('iframe');f.id='touchTestBlur';f.style.cssText='position:fixed;left:-200px;width:80px;height:40px';f.srcdoc='<input>';document.body.append(f)}""")
            p.frame_locator('#touchTestBlur').locator('input').focus()
            p.wait_for_function("n=>touchProof.blur>n",arg=cnt);s=t.stable()
            assert s['t']['magnitude']==0
            t.up(4);p.evaluate("document.getElementById('touchTestBlur').remove()")
            passed('trusted-window-blur-stops')
        # Keep the physical stick finger down while a second contact hits the F HUD.
        drive(t,4,0,-.31);t.moved(t.pose(),.01);button=geom(p)['deckHudOpen']
        t.down(9,button['x'],button['y']);t.up(9)
        p.wait_for_function("document.querySelector('#deckHud').open",timeout=9000)
        s=t.stable();assert s['t']['magnitude']==0 and s['input']=='suspended',s
        t.up(4);passed('touch-F-stops-held-stick')
        p.locator('#deckHud [data-slot="A2"]').tap()
        p.locator('#deckHud [data-kind="labware"]').tap()
        p.locator(f'#deckHud [data-candidate="{PLATE}"]').tap();p.locator('#dhApply').tap()
        p.wait_for_function("id=>flexReview.state().placed.some(r=>r.assetId===id&&r.slot==='A2')",arg=PLATE)
        assert PLATE in p.evaluate('flexReview.poses().additions.map(o=>o.id)')
        p.locator('#dhClose').tap();p.wait_for_function("flexWalkControls.state().input==='touch'")
        passed('installed-real-plate-by-touch',PLATE)
        t.cdp.send('Emulation.setDeviceMetricsOverride',{'width':390,'height':844,'deviceScaleFactor':.62,'mobile':True})
        p.wait_for_function('innerHeight>innerWidth');passed('portrait-controls',check_layout(p))
        drive(t,4,.33,0);before=t.pose();after=t.moved(before,.01);t.up(4);t.stable()
        p.locator('#deckHudOpen').tap();assert p.locator('#dhClose').is_visible()
        p.locator('#dhClose').tap();s=t.pose()
        assert s['locks']==0 and not s['locked'] and report['coarse'] and not report['errors'],report
        passed('portrait-motion-and-no-mouse-lock',{'lockRequests':s['locks'],'contacts':p.evaluate('touchProof.contacts')})
        b.close()
    report['passed']=True;save()


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('entry',type=Path);ap.add_argument('output',type=Path)
    ap.add_argument('--chromium');ap.add_argument('--screenshot',type=Path)
    ap.add_argument('--profile',choices=['all','behavior','picture','menu','collision'],default='all')
    a=ap.parse_args();run(a.entry,a.output,a.chromium,a.screenshot,a.profile)
