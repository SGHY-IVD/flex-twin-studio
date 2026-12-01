"""Fit a camera to four visible well centers, then compare images of R08/R09 at the same pose."""
import argparse
import base64
import json
import os
from pathlib import Path
import subprocess
import io
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright
from scipy.optimize import least_squares

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
LAB=HERE.parents[1]
# Hand-annotated top-opening centers on a 640 px wide copy of the catalog image.
# Point order: far-left, far-right, near-right, near-left. No color fitting is
# performed on the output captures. All columns use the unadjusted output pixels.
PLATES={
    "nest_96_wellplate_200ul_flat":("NEST 96孔 · 200 µL 平底",["A1","A12","H12","H1"],[(147,51),(572,115),(536,373),(76,292)]),
    "corning_384_wellplate_112ul_flat":("Corning 384孔 · 112 µL 平底",["A1","A24","P24","P1"],[(129,26),(589,84),(573,329),(61,264)]),
}


def fit(points, pixels, size):
    points = np.array(points)
    center=points.mean(axis=0)
    def camera(params):
        yaw,elev,roll,dist,dx,dy,focal=params
        back=np.array([np.sin(yaw)*np.cos(elev),np.sin(elev),np.cos(yaw)*np.cos(elev)])
        right=np.cross([0,1,0],back);right/=np.linalg.norm(right)
        up=np.cross(back,right)
        right,up=right*np.cos(roll)+up*np.sin(roll),up*np.cos(roll)-right*np.sin(roll)
        eye=center+dist*back+right*dx+up*dy
        local=(points-eye) @ np.array([right,up,back]).T
        uv=local[:,:2]/-local[:,2:]*[focal,-focal]+np.array(size)/2
        return uv, dict(eye=eye.tolist(),target=(eye-back*dist).tolist(),up=up.tolist(),fov=float(np.rad2deg(2*np.arctan(size[1]/(2*focal)))))
    result=least_squares(lambda x:(camera(x)[0]-pixels).ravel(), [.12,.97,.09,.32,0,0,1600],
                         bounds=([-1,.15,-.5,.075,-.05,-.05,500],[1,1.55,.5,2,.05,.05,9000]),max_nfev=4000)
    uv,pose=camera(result.x)
    return pose,float(np.sqrt(np.mean(np.sum((uv-pixels)**2,axis=1))))


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('models',type=Path);ap.add_argument('out',type=Path)
    ap.add_argument('--chromium',default=os.getenv('CHROMIUM','chromium'));ap.add_argument('--font',type=Path,default=Path('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'))
    args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    regular=lambda size:ImageFont.truetype(str(args.font),size)
    sheet=Image.new('RGB',(1500,840),'#f4f4f1');draw=ImageDraw.Draw(sheet)
    draw.text((32,15),'孔板透光与孔缘',font=regular(32),fill='#132522')
    for col,label in enumerate(['Opentrons 耗材库参考图','R08 · 中性台面','R09 · 同机位 / 同光照']):
        draw.text((32+col*490,71),label,font=regular(23),fill='#41594e')
    with tempfile.TemporaryDirectory() as tmp,sync_playwright() as pw:
        js=Path(tmp)/'viewer.js'
        es=LAB/'lab08/node_modules/.bin/esbuild'
        subprocess.run([str(es),'--bundle','--minify','--format=iife','--loader=js','--outfile='+str(js)],input=(HERE/'plate-view.js').read_bytes(),cwd=es.parents[2],check=True)
        browser=pw.chromium.launch(executable_path=args.chromium,args=['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
        page=browser.new_page()
        sources={}
        def route(req):
            name=req.request.url.rsplit('/',1)[-1]
            if name=='index':req.fulfill(body='<body style="margin:0"><script src="/viewer.js"></script>',content_type='text/html')
            elif name=='viewer.js':req.fulfill(path=js,content_type='text/javascript')

            else:req.fulfill(path=sources[name],content_type='model/gltf-binary')
        page.route('http://review.local/**',route);page.goto('http://review.local/index')
        audit={}
        for row,(name,(title,anchors,points)) in enumerate(PLATES.items()):
            ref=Image.open(ROOT/'assets/labware-images'/(name+'.jpg')).convert('RGB')
            size=(640,round(640*ref.height/ref.width));ref=ref.resize(size,Image.Resampling.LANCZOS)
            inputs=[ref]
            for revision,base in [('R08',LAB/'models'),('R09',args.models)]:
                key=revision+'-'+name+'.glb';sources[key]=base/'R04/core'/(name+'.glb')
                corners=page.evaluate('a=>window.loadPlate(...a)',[key,anchors])
                if revision=='R08':pose,error=fit(corners,np.array(points),size)
                payload=page.evaluate('a=>window.takePlate(...a)',[pose,size])
                inputs.append(Image.open(io.BytesIO(base64.b64decode(payload))).convert('RGB'))
            for tag,img in zip(('ref','r08','r09'),inputs):
                img.save(args.out/(name+'-'+tag+'.png'))
            y=112+row*349
            draw.text((32,y),title,font=regular(21),fill='#182c25')
            for col,img in enumerate(inputs):
                img.thumbnail((462,297),Image.Resampling.LANCZOS)
                sheet.paste(img,(32+col*490+(462-img.width)//2,y+41))
            audit[name]={'anchors':anchors,'sourceImageAt640px':points,'fitRmsPixels':round(error,2),'pose':pose,
                         'reference':'assets/labware-images/'+name+'.jpg',
                         'studio':{'toneMapping':'Linear','exposure':1,'environment':'neutral softboxes and black flags',
                                   'floorHeightM':-0.00003,'keyIntensity':2.8,'approximateShadowStrength':.32},
                         'opticalLimit':'WebGL transmission samples the opaque tabletop, excluding other transmissive well walls.'}
        browser.close()
        (args.out/'plate-camera-fit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
    draw.text((32,811),'四角孔心拟合机位。左右两版共用摄影棚灯、黑旗与承影台面。透明孔壁间的多次折射超出此实时渲染器的能力。',font=regular(16),fill='#45564f')
    sheet.save(args.out/'plate-reference-comparison.jpg',quality=91,subsampling=0)
if __name__=='__main__':main()
