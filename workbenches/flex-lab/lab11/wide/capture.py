from pathlib import Path
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from threading import Thread
from playwright.sync_api import sync_playwright
from PIL import Image,ImageDraw,ImageFont
import json
import argparse
import os
import tempfile

HERE=Path(__file__).resolve().parent
LAB=HERE.parents[1]
cli=argparse.ArgumentParser(description='Render the two wide pipettes and their bridge at fixed camera poses.')
cli.add_argument('before_models',type=Path)
cli.add_argument('after_models',type=Path)
cli.add_argument('output',type=Path)
cli.add_argument('--three',type=Path,default=LAB/'lab10/qa/node_modules/three')
cli.add_argument('--chromium',default=os.environ.get('CHROMIUM'))
args=cli.parse_args()
args.output.mkdir(parents=True,exist_ok=True)
tmp=tempfile.TemporaryDirectory()
p=Path(tmp.name)
(p/'three').symlink_to(args.three.resolve(),True)
for name,src in [('before',args.before_models),('after',args.after_models)]:
 for label,tail in [('1000','1000'),('200','200'),('plate','mounting_plate')]:
  (p/(name+label+'.glb')).symlink_to((src/'R04/pipette'/('flex_96channel_'+tail+'.glb')).resolve())
html=(LAB/'lab10/enclosure/viewer.html').read_text()
html=html[:html.index('const model=await')]+"""
const loader=new GLTFLoader();let model;
window.useWide=async u=>{if(model)scene.remove(model);model=(await loader.loadAsync(u)).scene;scene.add(model);};
const key=new T.DirectionalLight(0xfff9ed,1.35);key.position.set(-.22,.40,-.4);scene.add(key);
window.captureHardware=({eye,look,fov})=>{cam.position.set(...eye);cam.lookAt(new T.Vector3(...look));cam.fov=fov;cam.updateProjectionMatrix();r.render(scene,cam);};
</script></body></html>"""
(p/'view.html').write_text(html)
class Quiet(SimpleHTTPRequestHandler):
 def log_message(self,*args):pass
http=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(p)));Thread(target=http.serve_forever,daemon=True).start()
shots={'rear':('1000',[.137,.012,-.62],[.0135,-.06,.02],38),'contact':('1000',[-.031,-.011,-.115],[-.0245,-.026,.007],38),'plate':('plate',[.110,.042,.245],[.0135,-.050,.006],43),'wide200':('200',[-.122,.030,-.565],[.0135,-.059,.023],42),'front':('1000',[-.019,.051,.205],[-.018,.011,.112],27)}
with sync_playwright() as pw:
 br=pw.chromium.launch(headless=True,executable_path=args.chromium,args=['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
 page=br.new_page(viewport={'width':600,'height':520},device_scale_factor=1);page.on('pageerror',lambda e:print('ERR',e,flush=True));page.goto(f'http://127.0.0.1:{http.server_port}/view.html');page.wait_for_function('typeof useWide==="function"')
 for ver in ['before','after']:
  last=None
  for n,(label,eye,look,fov) in shots.items():
   if last!=label:page.evaluate('u=>useWide(u)',f'/{ver}{label}.glb');last=label
   page.evaluate('p=>captureHardware(p)',{'eye':eye,'look':look,'fov':fov});page.screenshot(path=str(args.output/(ver+'-'+n+'.png')),timeout=90000);print(ver,n,flush=True)
 br.close()
http.shutdown()
pairs=[('rear','96-channel 1000 µL • rear'),('contact','Electrical interface'),('plate','96-channel bridge • head-facing side'),('wide200','96-channel 200 µL • rear'),('front','Front captive screw • access rail')]
out=Image.new('RGB',(802,40+len(pairs)*359),'#1a1c1e');dr=ImageDraw.Draw(out);font=ImageFont.load_default(size=19)
for k,v in enumerate(('R10','R11')):dr.text((8+k*399,8),v,font=font,fill='white')
for i,(k,t) in enumerate(pairs):
 for ix,v in enumerate(('before','after')):
  im=Image.open(args.output/(v+'-'+k+'.png'));im.thumbnail((392,333),Image.Resampling.LANCZOS);out.paste(im,(8+399*ix,40+i*359))
 dr.text((8,40+i*359+335),t,font=font,fill='white')
out.save(args.output/'comparison.webp',method=6,quality=90)
