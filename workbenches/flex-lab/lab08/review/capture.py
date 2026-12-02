"""Deterministic WebGL capture from the original offline pages with a QA hook."""
import argparse, base64, json, math, os, shutil, time
from pathlib import Path
from playwright.sync_api import sync_playwright

D=Path(__file__).resolve().parent
parser=argparse.ArgumentParser()
parser.add_argument('name')
parser.add_argument('html',type=Path)
parser.add_argument('--width',type=int,default=912)
parser.add_argument('--height',type=int,default=512)
parser.add_argument('--shots',nargs='+',default=['device','tips','shaker'])
parser.add_argument('--orbit-frames',type=int,default=0)
parser.add_argument('--grazing-frames',type=int,default=0)
parser.add_argument('--no-dump',action='store_true')
parser.add_argument('--combined-film',action='store_true',help='Render 640×360 exterior then 512×288 grazing passes in the open browser')
args=parser.parse_args()
out=D/args.name
out.mkdir(exist_ok=True)
meters=json.loads((D/'shots.json').read_text())
log={'source':args.html.name,'size':[args.width,args.height],'camera':{},'error':[]}
argschrom=['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage','--ignore-gpu-blocklist','--js-flags=--max-old-space-size=4096','--disable-background-timer-throttling']
start=time.monotonic()
def say(*s):print(round(time.monotonic()-start,2),*s,flush=True)
def orbit(i,count,target,radius,ang0,ang1,y0,y1,fov):
    u=i/max(1,count-1);t=u*u*(3-2*u)
    angle=math.radians(ang0+(ang1-ang0)*t)
    return {'target':target,'eye':[target[0]+radius*math.sin(angle),y0+(y1-y0)*t,target[2]+radius*math.cos(angle)],'fov':fov}
with sync_playwright() as p:
    executable=os.environ.get('FLEX_CHROMIUM_BINARY')
    if not executable:
        candidates=[Path('/tmp/chromium'), Path(p.chromium.executable_path)]
        executable=next((str(f) for f in candidates if f.is_file()),None) or shutil.which('chromium')
    browser=p.chromium.launch(executable_path=executable,args=argschrom)
    page=browser.new_page(viewport={'width':args.width,'height':args.height},device_scale_factor=1)
    page.set_default_timeout(240000)
    page.on('pageerror',lambda e:(log['error'].append(str(e)),say('ERROR',str(e)[:300])))
    page.on('console',lambda m: say(m.type,m.text[:300]) if m.type=='error' else None)
    # Set stage layout before init; no overlays, or post effects beyond the original app.
    css='#stage{position:fixed!important;inset:0!important;width:100vw!important;height:100vh!important;z-index:9999!important} #stage>*:not(canvas){display:none!important}#view{width:100%!important;height:100%!important}'
    page.add_init_script('document.addEventListener("DOMContentLoaded",()=>{const s=document.createElement("style");s.textContent='+json.dumps(css)+';document.head.appendChild(s)});')
    page.goto(args.html.resolve().as_uri(),wait_until='domcontentloaded',timeout=240000)
    say("DOMContentLoaded")
    page.wait_for_function("window.flexReview && (flexReview.state().ready || flexReview.state().failed)")
    state=page.evaluate("flexReview.state()");assert state['ready'],state
    page.wait_for_function("window.flexProof && flexReview.state().calls>0")
    log['installed']=state['placed'];say('ready',len(state['placed']))
    assert page.evaluate("document.getElementById('view').width")==args.width
    if not args.no_dump:
        log['bounds']=page.evaluate('flexProof.bounds?.()')
        (out/'bounds.json').write_text(json.dumps(log['bounds'],indent=1))
        (out/'shaker-nodes.json').write_text(json.dumps(page.evaluate("flexProof.centers?.('heater_shaker_module')"),indent=1))
    def capture(view,key,pose,*,movie=False,folder=out):
        data=page.evaluate("""async ({pose,movie})=>{await flexProof.setCamera(pose);return await flexProof.capture({format:movie?'image/jpeg':'image/png',quality:.94})}""",{'pose':pose,'movie':movie})
        filename=key+('.jpg' if movie else '.png')
        (folder/filename).write_bytes(base64.b64decode(data.split(',',1)[1]))
        if not movie:log['camera'][filename]=pose
    for view in args.shots:
        if view=='none':continue
        page.evaluate("v=>flexProof.prepare(v)",view)
        capture(view,view,meters[view])
        say('still',view)
    for view,n in [('device',args.orbit_frames),('shaker',args.grazing_frames)]:
        if n<=0:continue
        movie_out=out
        if args.combined_film:
            dim=(640,360) if view=='device' else (512,288)
            page.set_viewport_size({'width':dim[0],'height':dim[1]})
            page.wait_for_function("w=>document.getElementById('view').width===w",arg=dim[0])
            movie_out=D/(args.name+('orbit' if view=='device' else 'motion'))
            movie_out.mkdir(exist_ok=True)
        (movie_out/(view+'-frames')).mkdir(exist_ok=True)
        page.evaluate("v=>flexProof.prepare(v)",view)
        trajectory=[]
        for i in range(n):
            if view=='device':
                pose=orbit(i,n,[.61,1.37,-1.33],1.75,1,68,1.65,1.78,43)
            else:
                pose=orbit(i,n,[.372,1.050,-1.286],.211,27,80,1.115,1.096,33)
            trajectory.append(pose)
            capture(view,f'{view}-frames/{i:04}',pose,movie=True,folder=movie_out)
            if i%6==0:say('motion',view,i+1,'/',n)
        (movie_out/(view+'-camera-path.json')).write_text(json.dumps(trajectory,indent=1))
    log['duration_s']=round(time.monotonic()-start,2)
    (out/'capture.json').write_text(json.dumps(log,ensure_ascii=False,indent=1))
    browser.close()
