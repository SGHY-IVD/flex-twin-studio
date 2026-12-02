"""Compare display-referred readings and camera poses from two production workbench captures."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

VIEWS = {'wide':'Room overview', 'device':'Installed Flex', 'tips':'D1 deck close-up', 'inspect':'Gripper inspector'}
# Fractions of the WebGL canvas. Painted samples exclude edges and foreground items.
REGIONS = {
    'wide': {'back_wall':(.42,.125,.64,.23), 'vinyl_floor':(.40,.89,.68,.98),
             'sage_drawer':(.77,.75,.87,.87)},
    'device': {'back_wall':(.40,.07,.63,.17), 'resin_worktop':(.84,.71,.96,.84),
               'lower_door_frame':(.33,.797,.47,.815)},
    'tips': {'chamber_rear':(.44,.07,.71,.18), 'blue_rack':(.4,.40,.51,.43),
             'rack_base':(.38,.62,.55,.68)},
    'inspect': {'front_housing':(.45,.30,.52,.55), 'background':(.17,.26,.28,.35)},
}


def readings(image):
    rgb = np.asarray(image.convert('RGB'), dtype=float)
    y = rgb @ np.array([.2126,.7152,.0722])  # display-referred sRGB code values, not lux
    return {
        'displayLumaP05P50P95':np.round(np.percentile(y,[5,50,95]),2).tolist(),
        'medianRGB':np.median(rgb.reshape(-1,3),axis=0).tolist(),
        'percentBelow12':round(100*float(np.mean(y<12)),3),
        'percentAbove245':round(100*float(np.mean(y>245)),3),
        'percentClippedAnyChannel':round(100*float(np.mean(np.any(rgb==255,axis=2))),3),
    }


def compare(before, after, out):
    out.mkdir(parents=True,exist_ok=True)
    records = [json.loads((p/'capture.json').read_text()) for p in (before,after)]
    result = {'method':'Y-prime = .2126R + .7152G + .0722B on the 8-bit sRGB WebGL framebuffer. '
                       'Region coordinates are normalized left, top, right, bottom.',
              'pages':[{'entry':r['entry'],'sha256':r['htmlSHA256'],'browser':r['browser']} for r in records],
              'views':{}}
    width = 520
    stages = (before,after)
    probe = Image.open(before/'wide.png')
    thumb_h = round(probe.height/probe.width*width)
    board = Image.new('RGB',(width*2+30, 36+len(VIEWS)*(thumb_h+36)), '#f6f6f3')
    draw = ImageDraw.Draw(board)
    try:
        font = ImageFont.truetype('DejaVuSans.ttf',17)
    except OSError:
        font = ImageFont.load_default()
    draw.text((10,9),'R11',font=font,fill='#202825')
    draw.text((width+20,9),'R12',font=font,fill='#202825')
    for row,(view,label) in enumerate(VIEWS.items()):
        data = result['views'][view] = {'stages':{},'fixedRegions':REGIONS.get(view,{})}
        states = [r['views'][view] for r in records]
        delta = np.asarray(states[1]['position']) - states[0]['position']
        angular = np.max(np.abs(np.asarray(states[1]['direction']) - states[0]['direction']))
        assert states[0]['size'] == states[1]['size']
        assert angular<1e-4, (view,angular)
        # D1 is a native preset attached to the installed rack. Its camera follows
        # the 14 mm support correction. Other cameras must match in absolute space.
        if view == 'tips':
            assert np.max(np.abs(delta[[0,2]]))<2e-5 and abs(delta[1])<.0141, (view,delta)
        else:
            assert np.max(np.abs(delta))<2e-5, (view,delta)
        data.update(cameraShiftMetres=delta.tolist(),directionMaxDelta=float(angular),size=states[0]['size'])
        for col,(stage,state) in enumerate(zip(stages,states)):
            im = Image.open(stage/(view+'.png')).convert('RGB')
            samples = {'frame':readings(im)}
            for name,rect in REGIONS.get(view,{}).items():
                box = tuple(round(f*s) for f,s in zip(rect,(im.width,im.height)*2))
                samples[name] = readings(im.crop(box))
            data['stages'][('R11','R12')[col]] = {
                'pngSHA256':state['pngSHA256'],'position':state['position'],'direction':state['direction'],
                'samples':samples,'atlasSurfaces':state['atlas']['count'],'contact':state['contact']}
            y = 35+row*(thumb_h+36)
            board.paste(im.resize((width,thumb_h),Image.Resampling.LANCZOS),(10+col*(width+10),y))
        draw.text((10,y+thumb_h+5),label,font=font,fill='#202825')
    board.save(out/'room-lighting.webp',quality=88,method=6)
    (out/'readings.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__ == '__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('before','after','out'):
        cli.add_argument(name,type=Path)
    args=cli.parse_args()
    compare(args.before,args.after,args.out)
