"""Install the three ordinary deck tiles using the official cutout positions."""
import json
from pathlib import Path
from base64 import b64encode
import argparse
import numpy as np
from verify import HERE, triangles
from verify_official import device
from shaker_glb import read, locate, worlds

FILES = ('Flex_Wide_Tile_Col1','Flex_Short_Tile_Col2','Flex_Wide_Tile_Col3')
FIXTURES = ('singleLeftSlot','singleCenterSlot','singleRightSlot')
CORNERS = ('ORIGIN','FRONT_RIGHT','REAR_LEFT','OPPOSITE_CORNER','CENTER')
DECK = HERE.parents[3]/'shared-data/deck/definitions/5/ot3_standard.json'


def placement(files=None):
    deck=json.loads(DECK.read_text())
    fixtures={f['id']:f for f in deck['cutoutFixtures']}
    areas={a['id']:a for a in deck['locations']['addressableAreas']}
    cutouts={c['id']:c['position'] for c in deck['locations']['cutouts']}
    result=[]
    for col,(fixture,file) in enumerate(zip(FIXTURES,FILES),1):
        model=read(files[col-1] if files is not None else HERE/'GLB'/f'{file}.glb')
        world=worlds(model[0])
        points=np.array([device(world[locate(model[0],f'WORK_SLOT_{name}_ANCHOR')][:3,3]*1000) for name in CORNERS])
        chassis=triangles(model,{'STANDARD_CHASSIS_MESH'})
        for cutout in fixtures[fixture]['mayMountTo']:
            slot,=fixtures[fixture]['providesAddressableAreas'][cutout]
            area=areas[slot]
            width,depth=[area['boundingBox'][k] for k in ('xDimension','yDimension')]
            origin=np.array(cutouts[cutout])
            expected=origin+area['offsetFromCutoutFixture']+np.array([[0,0,0],[width,0,0],[0,depth,0],[width,depth,0],[width/2,depth/2,0]])
            err=float(np.max(abs(expected-origin-points)))
            assert err<.001,(slot,err)
            x,y,z=origin
            result.append(dict(slot=slot,col=col,translationM=[x/1000,z/1000,-y/1000],maxWorkspaceErrorMm=err,
                               xRangeMm=(np.array([chassis[:,:,0].min(),chassis[:,:,0].max()])+x).round(3).tolist()))
    return result


def build(out, initial='tiles', cycler=None):
    template=(HERE.parent/'heater_shaker_master/Sources/review-shell.html.in').read_text()
    engine=template[template.index('<script>'):template.index('var Di=document.querySelector("main")')]
    style=template[template.index('<style>'):template.index('</style>')]
    style+='body{grid-template-rows:auto auto minmax(100px,1fr) auto}main{background:#dce2e3}footer{justify-content:flex-start}</style>'
    files=[HERE/'GLB'/f'{f}.glb' for f in FILES]+[HERE.parent/'bare_host/GLB/Flex_Bare_Host_LOD1.glb']
    files.append(HERE.parent/'frame_alignment/Flex_A1_Expansion_Cover.glb')
    views=[('tiles','三块甲板'),('row','横梁试装'),('center','中间短板'),('back','长短板背面'),('insert','拉丝嵌件'),('clip','蓝色限位件'),('saddle','U 形安装槽'),('fastener','螺丝单件'),('beam','横梁承托面'),('exit','底部穿出'),('full','整机 · 十二槽位')]
    cover_views=[('a1','盖板装回'),('opening','盖板拆下'),('loose','盖板单件')]
    if initial=='perimeter':
        views=[('perimeter','甲板全貌'),('frontRim','前沿'),('a1','A1 转角'),('opening','拆下盖板')]
    elif initial=='a1':
        views=cover_views.copy()
        if cycler:
            files.append(cycler)
            views.append(('cycler','安装热循环模块'))
    else:
        views+=cover_views
    title='Flex A1 后扩展槽' if initial=='a1' else 'Flex 普通甲板'
    if initial=='perimeter':title='Flex 甲板外缘'
    nav=''.join(f'<button data-view="{view}">{label}</button>' for view,label in views)
    blocks=''.join('<script type="application/octet-stream" data-model>'+b64encode(f.read_bytes()).decode()+'</script>' for f in files)
    body=f'<header><h1>{title}</h1></header><div class="toolbar"><nav>{nav}</nav><button id="light" aria-pressed="true">安装螺丝</button></div><main data-initial="{initial}"><output>正在载入甲板…</output></main><footer>拖动旋转 · 滚轮缩放 · 右键平移</footer>'
    out.write_text('<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+title+'</title>'+style+'<body>'+body+blocks+engine+'const slots='+json.dumps(placement())+';'+(HERE/'ordinary.js').read_text()+'})();</script></body></html>')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('output',type=Path)
    cli.add_argument('--initial', choices=('tiles','row','fastener','beam','exit','a1','perimeter'), default='tiles')
    cli.add_argument('--cycler',type=Path,help='Optional registered B1-local thermocycler GLB for the A1 comparison')
    args=cli.parse_args()
    build(args.output,args.initial,args.cycler)
