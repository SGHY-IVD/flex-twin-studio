"""Replay live assembly/hinges/clips and compare actual PCF depth maps on one light-space grid."""
import argparse
import base64
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

HERE=Path(__file__).resolve().parent


def qa_page(lab, dest):
    # The test hook and captures are separate from the shipping HTML.
    with TemporaryDirectory() as d:
        stage=Path(d)
        for name in ('ui','review'):
            shutil.copytree(lab/name,stage/name,ignore=shutil.ignore_patterns('*.review.html','__pycache__'))
        for name in ('lighting','assembly','pack','node_modules','package.json'):
            (stage/name).symlink_to((lab/name).resolve(),target_is_directory=(lab/name).is_dir())
        (stage/'output').mkdir()
        photo='Flex_Lab_Product_R08.jpg'
        cover=lab/'output'/photo
        if not cover.exists(): cover=HERE.parents[1]/'lab08'/'output'/photo
        (stage/'output'/photo).symlink_to(cover.resolve())
        with (stage/'review/hook.js').open('a') as fp:
            fp.write('\n'+(HERE/'review-hook.js').read_text())
        subprocess.run([sys.executable,str(stage/'ui/build.py'),'--review'],check=True)
        pages=list((stage/'review').glob('*.html'))
        assert len(pages)==1,pages
        shutil.copyfile(pages[0],dest)


def diff(first,second):
    d=np.abs(first.astype('i4')-second.astype('i4'))
    return {'changed':int((d>0).sum()),'changedOver8':int((d>8).sum()),'max16':int(d.max())}


def verify(lab, out, executable):
    out.mkdir(parents=True,exist_ok=True)
    html=out/'shadow-review.html'
    qa_page(lab,html)
    images={};marks={};errors=[];external=[]
    def add(row):
        label=row['label']
        img=np.frombuffer(base64.b64decode(row.pop('depth')),dtype='>u2').reshape(row['size'],row['size'])[::-1].copy()
        if len(np.unique(img))<3: raise ValueError('Invalid depth readback '+label)
        marks[label]=row;images[label]=img
        Image.fromarray(img.astype('uint16')).save(out/(label+'.png'))
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=executable,args=['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage','--ignore-gpu-blocklist','--disable-gpu-watchdog'])
        page=b.new_page(viewport={'width':660,'height':460},device_scale_factor=.55,offline=True)
        page.set_default_timeout(240000)
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
        page.on('request',lambda r:external.append(r.url) if r.url.startswith(('http:','https:')) else None)
        page.goto(html.resolve().as_uri(),wait_until='domcontentloaded')
        page.wait_for_function('window.flexReview?.state().ready && flexReview.state().calls>0')
        page.evaluate('shadowProof.init()');print('depth probe ready',flush=True)
        rec=page.evaluate('shadowProof.receivers()')
        idle=page.evaluate('shadowProof.idle()')
        add(page.evaluate("shadowProof.mark('empty')"))
        for slot in ['A2','B2']:
            ident=page.evaluate('slot=>shadowProof.mount(slot)',slot)
            add(page.evaluate('s=>shadowProof.mark(s)',slot))
            page.evaluate('id=>shadowProof.remove(id)',ident)
            add(page.evaluate('s=>shadowProof.mark(s)',slot+'-removed'))
        print('mount/remove complete',flush=True)
        for kind in ['flex','room']:
            for row in page.evaluate('name=>shadowProof.door(name)',kind):add(row)
        print('hinges complete',flush=True)
        for row in page.evaluate('shadowProof.stacker()'):add(row)
        version=b.version
        b.close()
    pairs=[('empty','A2'),('empty','A2-removed'),('A2','B2'),('empty','B2-removed')]
    for kind,steps in [('flex',['0','115','230','345','475']),('room',['0','115','230','345','475']),('stacker',['0','0.25','0.5','0.75','1.01'])]:
        pairs.extend((kind+'-'+a,kind+'-'+b) for a,b in zip(steps,steps[1:]))
    deltas={a+' to '+b:diff(images[a],images[b]) for a,b in pairs}
    report={'chromium':version,'backend':'SwiftShader WebGL2, PCF','sampleGrid':[192,192],
            'stationaryTwoRedraws':idle,'receiverAudit':rec,'captures':marks,'depthDifferences':deltas,'errors':errors,'network':external}
    (out/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    assert not errors and not external,(errors,external)
    assert not any(idle.values()),idle
    for slot in ('A2','B2'):
        assert diff(images['empty'],images[slot])['changedOver8']>0,slot
        assert diff(images['empty'],images[slot+'-removed'])['changedOver8']==0,slot+'-removed'
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('lab',type=Path);p.add_argument('out',type=Path);p.add_argument('--chromium',default='/tmp/chromium')
    a=p.parse_args();print(json.dumps(verify(a.lab.resolve(),a.out.resolve(),a.chromium),ensure_ascii=False))
