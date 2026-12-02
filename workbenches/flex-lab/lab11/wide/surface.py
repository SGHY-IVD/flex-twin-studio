"""Flex 96-channel detachable rear interface and its independent bridge plate."""
from copy import deepcopy
import math
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont
import json
from pathlib import Path
import numpy as np

from .geometry import Faces, accessor, circle, holes, values

TOOLS=('R04/pipette/flex_96channel_200','R04/pipette/flex_96channel_1000')
PLATE='R04/pipette/flex_96channel_mounting_plate'
ASSEMBLIES=('room','R05/device/flex')
POCKET='REAR_MOUNT_POCKET__MODELLED_FOR_R03'
TOP,LOW=.0172,-.1163
GUIDES=((-0.046,TOP),(.073,TOP))
# The narrower upper pair and wider lower pair coincide with the existing
# four front screw axes, independently visible in the detached rear photograph.
SCREWS=((-0.02185,TOP),(.04885,TOP),(-.04780,LOW),(.07480,LOW))
LEFT_PAIRS=((0.,0.),(0.,-.1005))
RIGHT_PAIRS=((.054,-.003),(.054,-.1058))
FACE=.00760


def rect(x,y,w,h,r=0):
    if not r:return [(x-w/2,y-h/2),(x+w/2,y-h/2),(x+w/2,y+h/2),(x-w/2,y+h/2)]
    p=[]
    for ux,uy,a in ((1,1,0),(-1,1,90),(-1,-1,180),(1,-1,270)):
        for k in range(4):
            ang=math.radians(a+30*k)
            p.append((x+ux*(w/2-r)+r*math.cos(ang),y+uy*(h/2-r)+r*math.sin(ang)))
    return p


def materials(doc,source):
    mats=doc['materials']
    out={}
    # The R10 chassis uses per-mesh baked UV1 while the bare bridge rails
    # only have UV0. A shared intrinsic coating retains its finish off robot.
    graphite={'name':'MAT_FLEX_96_BACK_GRAPHITE_R11','pbrMetallicRoughness':
              {'baseColorFactor':[.054,.056,.058,1],'roughnessFactor':.54,'metallicFactor':.62}}
    out['graphite']=len(mats);mats.append(graphite)
    for key,base,metal,rough in (
        ('charcoal',[.030,.031,.032],.30,.48),('bore',[.012,.013,.014],.05,.70),
        ('steel',[.22,.225,.225],.77,.43),('gold',[.62,.38,.11],.78,.34)):
        out[key]=len(mats)
        mats.append({'name':'MAT_FLEX_96_'+key.upper()+'_R11','pbrMetallicRoughness':
                    {'baseColorFactor':[*base,1],'metallicFactor':metal,'roughnessFactor':rough}})
    return out


def owned(doc,root):
    ids=[i for i,n in enumerate(doc['nodes']) if n.get('name')==root]
    if len(ids)!=1:raise ValueError(f'Expected one {root}, found {len(ids)}')
    todo=ids[:];out={}
    while todo:
        n=doc['nodes'][todo.pop()];todo.extend(n.get('children',[]))
        if 'mesh' in n:
            out[n.get('name')]=doc['meshes'][n['mesh']]
    return out


def cap_faces(doc,data,mesh,material):
    # Color only triangles on the outward rear return of the shell. Retain the
    # original white side walls, original inside faces, UVs and all animation.
    for p in list(mesh['primitives']):
        pos=values(doc,data,p['attributes']['POSITION'])
        idx=values(doc,data,p['indices']).reshape(-1,3);tri=pos[idx]
        normals=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        last_z=tri[:,:,2].max(1)
        centre=tri.mean(1)
        # Include the recessed opening's rear returns and inside bevel so the
        # dark backing does not acquire a silver outline at a grazing angle.
        aperture=(centre[:,0]>-.0625)&(centre[:,0]<.0895)&(centre[:,1]>-.134)&(centre[:,1]<.106)
        m=((last_z<.008)&(normals[:,2]<-.35*np.linalg.norm(normals,axis=1))) | (aperture&(last_z<.011))
        if not np.any(m):continue
        q=deepcopy(p);q['material']=material
        q['indices']=accessor(doc,data,idx[m].ravel(),True)
        p['indices']=accessor(doc,data,idx[~m].ravel(),True)
        mesh['primitives'].append(q)


def receiver(b,x,y,r,depth,lip):
    ring=circle(x,y,r)
    wall=circle(x,y,r*.84)
    b['charcoal'].join(ring,lip,wall,lip+.00055)
    b['bore'].join(wall,lip+.00055,wall,depth)
    b['bore'].disk(wall,depth)


def screw(b,x,y,r,z):
    # Hex socket in the captive end. Three annuli and a real dark floor.
    a=circle(x,y,r);bb=circle(x,y,r*.82)
    b['charcoal'].join(a,z,bb,z+.00032)
    h=circle(x,y,r*.40,6)
    ring=[h[i//4] for i in range(24)]
    b['steel'].join(bb,z+.00032,ring,z+.00038)
    b['bore'].join(h,z+.00038,h,z+.0010);b['bore'].disk(h,z+.0010)


def connector(b,x,y):
    # Sectioned inset carrier and protected, keyed vertical contact strip.
    carrier=rect(x,y,.0238,.071,.0045)
    inner=rect(x,y,.0222,.0694,.004)
    b['bore'].join(carrier,FACE-.00007,inner,FACE+.00044)
    throat=rect(x,y-.006,.0060,.043,.001)
    throat_outer=rect(x,y-.006,.0072,.0444,.0014)
    # Fill the rectangular carrier around the opening without a masking face.
    # Both rounded perimeters have identical segment counts and centres nest.
    b['charcoal'].join(inner,FACE+.00044,throat_outer,FACE+.00044)
    b['charcoal'].join(throat_outer,FACE+.00044,throat,FACE+.0010)
    b['bore'].join(throat,FACE+.0010,throat,FACE+.0036)
    b['bore'].disk(throat,FACE+.0036)
    b['charcoal'].disk(rect(x-.00165,y-.006,.00125,.0430,.0004),FACE+.00132)
    for j in range(10):
        yy=y-.018+j*.00252
        cap=rect(x+.00055,yy,.00235,.00096,.0003)
        base=rect(x+.00055,yy,.00272,.00112,.00034)
        b['gold'].join(base,FACE+.00345,cap,FACE+.00170)
        b['gold'].disk(cap,FACE+.00170)
    key=rect(x+.00060,y+.0118,.00270,.00140,.00035)
    b['gold'].disk(key,FACE+.00210)


def emit(out,doc,data,mesh,mats):
    for k,b in out.items():
        if b.indices:mesh['primitives'].append(b.emit(doc,data,mats[k]))


def pocket_boundaries(position):
    outer=np.unique(position[abs(position[:,2]-FACE)<1e-6,:2],axis=0)
    center=np.array([.0135,-.014])
    outer=outer[np.argsort(np.arctan2(outer[:,1]-center[1],outer[:,0]-center[0]))].tolist()
    sites=[(x,y,.00555) for x,y in GUIDES]+[(x,y,.00355) for x,y in SCREWS]
    sites.extend((x,y,.00435) for x,y in RIGHT_PAIRS)
    sites.extend((x,y,.0048) for x,y in LEFT_PAIRS)
    return [outer,*[circle(x,y,r) for x,y,r in sites],
            rect(-.0255,-.026,.0238,.071,.0045),rect(.0338,-.0407,.0115,.0355,.0018)]


def pocket_faces(doc,data,pocket,group):
    # Triangulate the complete plane (including all openings) as one welded
    # surface. The exported topology avoids fine cracks between clipped faces.
    pos=values(doc,data,group['attributes']['POSITION'])
    src=values(doc,data,group['indices']).reshape(-1,3)
    z=pos[src][:,:,2];walls=np.ptp(z,axis=1)>.001
    group['indices']=accessor(doc,data,src[walls].ravel(),True)
    loops=pocket_boundaries(pos)
    xy=np.asarray([v for ring in loops for v in ring])
    faces=np.asarray(json.loads(Path(__file__).with_name('pocket-indices.json').read_text()))
    if len(xy)!=faces.max()+1:raise ValueError('Changed Flex 96 back-panel perimeter')
    verts=[];indices=[];norm=[]
    for height,n in [(FACE,-1),(.01025,1)]:
        row=faces[:,[0,2,1]] if n<0 else faces
        indices.extend((row+len(verts)).ravel())
        verts.extend(np.column_stack((xy,np.full(len(xy),height))))
        norm.extend([(0,0,n)]*len(xy))
    pocket['primitives'].append({'attributes':{'POSITION':accessor(doc,data,verts),'NORMAL':accessor(doc,data,norm)},
                    'indices':accessor(doc,data,indices,True),'material':group['material']})


def front_screws(doc,data,parts,mats):
    shell=parts['MAIN_SHELL__CURVED_CORNERS']['primitives'][0]
    openings=[(x,y,.00305) for x,y in SCREWS]
    holes(doc,data,shell,openings,zmin=.11215,zmax=.11225)
    for level,row in [('UPPER',SCREWS[:2]),('LOWER',SCREWS[2:])]:
        for suffix in ('RECESS','RETAINER'):
            p=parts[f'{level}_CAPTIVE_RAIL_{suffix}']['primitives'][0]
            holes(doc,data,p,[(x,y,.00305) for x,y in row])
        for j,(x,y) in zip((-1,1),row):
            rim=Faces();head=Faces();dark=Faces()
            outer=circle(x,y,.00305);wall=circle(x,y,.00260)
            rim.join(outer,.112425,wall,.11186)
            rim.join(wall,.11186,wall,.11018)
            a=circle(x,y,.00243);head.join(wall,.11018,a,.11056)
            h=circle(x,y,.001443,6);v=[h[i//4] for i in range(24)]
            head.join(a,.11056,v,.11056)
            dark.join(h,.11056,h,.10943);dark.disk(h,.10943)
            suffix=str(j)
            parts[f'{level}_CAPTIVE_RAIL_SOCKET_BUSH_{suffix}']['primitives']=[
                rim.emit(doc,data,mats['charcoal']),head.emit(doc,data,mats['steel'])]
            parts[f'{level}_CAPTIVE_RAIL_SOCKET_HEX_{suffix}']['primitives']=[dark.emit(doc,data,mats['bore'])]


def product_label(doc,data,mesh,capacity):
    # Preserve the position and stock of the photographed serial label.
    # A reusable tool is identified by its variant rather than a real serial.
    img=Image.new('RGB',(480,112),(187,187,180));d=ImageDraw.Draw(img)
    f=ImageFont.load_default(size=33)
    d.text((18,57),'FLEX   96-CHANNEL',font=f,fill=(52,54,54),anchor='lm')
    d.text((459,57),str(capacity)+' µL',font=ImageFont.load_default(size=27),fill=(52,54,54),anchor='rm')
    out=BytesIO();img.save(out,'PNG');payload=out.getvalue();data.extend(bytes(-len(data)%4))
    doc['bufferViews'].append({'buffer':0,'byteOffset':len(data),'byteLength':len(payload)})
    data.extend(payload)
    doc['images'].append({'name':'Flex 96 variant label','bufferView':len(doc['bufferViews'])-1,'mimeType':'image/png'})
    doc['textures'].append({'source':len(doc['images'])-1})
    doc['materials'].append({'name':'MAT_FLEX_96_VARIANT_LABEL_R11','pbrMetallicRoughness':{
        'baseColorTexture':{'index':len(doc['textures'])-1},'metallicFactor':0,'roughnessFactor':.70}})
    x=.0135;y=-.235;w=.042;h=.0105;z=-.00019
    xyz=[(x+w/2,y+h/2,z),(x+w/2,y-h/2,z),(x-w/2,y-h/2,z),(x-w/2,y+h/2,z)]
    attrs={'POSITION':accessor(doc,data,xyz),'NORMAL':accessor(doc,data,[(0,0,-1)]*4),
           'TEXCOORD_0':accessor(doc,data,[(0,0),(0,1),(1,1),(1,0)])}
    mesh['primitives'].append({'attributes':attrs,'indices':accessor(doc,data,[0,1,2,0,2,3],True),
                               'material':len(doc['materials'])-1})


def back(doc,data,parts,mats,capacity):
    pocket=parts[POCKET]
    group=pocket['primitives'][0];group['material']=mats['graphite']
    cap_faces(doc,data,parts['MAIN_SHELL__CURVED_CORNERS'],mats['graphite'])
    cap_faces(doc,data,parts['EJECTOR__SILVER_FASCIA'],mats['graphite'])
    b={key:Faces(-1) for key in ('bore','charcoal','steel','gold','label')}
    cx,cy=-.0255,-.026
    key=rect(.0338,-.0407,.0115,.0355,.0018)
    pocket_faces(doc,data,pocket,group)
    front_screws(doc,data,parts,mats)
    for x,y in GUIDES:receiver(b,x,y,.00555,.0165,FACE)
    for x,y in SCREWS:screw(b,x,y,.00355,FACE)
    for x,y in RIGHT_PAIRS:receiver(b,x,y,.00435,FACE+.0046,FACE)
    for x,y in LEFT_PAIRS:
        outer=circle(x,y,.0066);lip=circle(x,y,.00595);seat=circle(x,y,.0048)
        b['charcoal'].join(outer,FACE,lip,FACE-.00125)
        b['charcoal'].join(lip,FACE-.00125,seat,FACE-.00125)
        receiver(b,x,y,.0048,FACE+.0050,FACE-.00125)
    inner=rect(.0338,-.0407,.0105,.0344,.0016)
    b['charcoal'].join(key,FACE,inner,FACE+.0029);b['bore'].disk(inner,FACE+.0029)
    connector(b,cx,cy)
    # Black return from the exterior rim into the rear pocket. The source
    # shell left a hairline gap exposing the white housing at an oblique angle.
    outer=rect(.0135,-.014,.1516,.2352,.0042)
    inner=rect(.0135,-.014,.1465,.2285,.0036)
    def outer_z(x):
        return -.00022 + max(0,abs(x-.0135)-.0684)*.64
    collar=Faces(-1)
    for i,a in enumerate(outer):
        j=(i+1)%len(outer);bb=outer[j]
        collar.polygon([(*a,outer_z(a[0])),(*bb,outer_z(bb[0])),
                        (*inner[j],FACE-.00013),(*inner[i],FACE-.00013)])
    pocket['primitives'].append(collar.emit(doc,data,mats['graphite']))
    emit(b,doc,data,pocket,mats)
    # Six dark perimeter fasteners belong to the stationary rear skin. The
    # lower edge and serial-label stock travel with the existing ejector fascia.
    skin=parts['MAIN_SHELL__CURVED_CORNERS']
    fix=Faces(-1)
    for y in (.125,.116):
        for x in (-.052,.0135,.080):
            a=circle(x,y,.00245,12);c=circle(x,y,.00135,12)
            fix.join(a,-.00011,c,-.00032)
            fix.disk(c,-.00031)
    skin['primitives'].append(fix.emit(doc,data,mats['charcoal']))
    low={k:Faces(-1) for k in ('charcoal','label')}
    for x in (-.052,.0135,.080):
        low['charcoal'].disk(circle(x,-.242,.0027,16),-.00012)
    emit(low,doc,data,parts['EJECTOR__SILVER_FASCIA'],mats)
    product_label(doc,data,parts['EJECTOR__SILVER_FASCIA'],capacity)
    pocket.setdefault('extras',{})['wideRearInterfaceR11']={
        'toolBackNormal':[0,0,-1],'guideReceiverCenters':[[x,y,FACE] for x,y in GUIDES],
        'electricalContactCenter':[cx,cy-.006,FACE+.0017],
        'captiveFastenerAxesXY':[list(xy) for xy in SCREWS]}


def plate(doc,data,parts,mats):
    for key in ('LOWER_BRIDGE_CROSSBAR','UPPER_BRIDGE_CROSSBAR','VERTICAL_SIDE_RAIL_-48.5','VERTICAL_SIDE_RAIL_75.5'):
        for p in parts[key]['primitives']:p['material']=mats['graphite']
    low=parts['LOWER_BRIDGE_CROSSBAR']
    openings=[(x,y,.00248) for x,y in SCREWS if y==LOW]
    holes(doc,data,low['primitives'][0],openings)
    b=Faces(1)
    for x,y,r in openings:
        a=circle(x,y,r);inner=circle(x,y,r-.00045)
        b.join(a,0,inner,-.0005);b.join(inner,-.0005,inner,-.0046)
        b.join(inner,-.0046,a,-.005)
    low['primitives'].append(b.emit(doc,data,mats['charcoal']))
    for key in ('UPPER_GUIDE_DOWEL_1','UPPER_GUIDE_DOWEL_2'):
        for p in parts[key]['primitives']:
            # Reflect each existing pin through the mid-plane of its bar.
            # The front and rear of the existing five-millimetre bar are 0/-5 mm.
            for attr in ('POSITION','NORMAL','TANGENT'):
                if attr not in p['attributes']:continue
                a=values(doc,data,p['attributes'][attr])
                a[:,2]=-a[:,2]-(.005 if attr=='POSITION' else 0)
                if attr=='TANGENT':a[:,3]*=-1
                p['attributes'][attr]=accessor(doc,data,a)
            idx=values(doc,data,p['indices']).reshape(-1,3)
            p['indices']=accessor(doc,data,idx[:,[0,2,1]].ravel(),True)
    low.setdefault('extras',{})['wideBridgeR11']={'towardHead':[0,0,1],
        'receiverMountAxes':2,'forwardDowelCount':2,'lowerFastenerAxesXY':[list(xy) for xy in SCREWS[2:]]}


def apply(doc,binary,asset_id):
    if asset_id not in (*TOOLS,PLATE,*ASSEMBLIES):return doc,binary
    has_head=asset_id!=PLATE;has_plate=asset_id not in TOOLS
    head_parts=(owned(doc,'FLEX_96CHANNEL_'+('200' if asset_id==TOOLS[0] else '1000')+'_ROOT')
                if has_head else {})
    plate_parts=owned(doc,'FLEX_96CHANNEL_MOUNTING_PLATE_ROOT') if has_plate else {}
    if (not has_head or 'wideRearInterfaceR11' in head_parts[POCKET].get('extras',{})) and (
            not has_plate or 'wideBridgeR11' in plate_parts['LOWER_BRIDGE_CROSSBAR'].get('extras',{})):
        return doc,binary
    source=(head_parts[POCKET] if has_head else plate_parts['LOWER_BRIDGE_CROSSBAR'])['primitives'][0]['material']
    data=bytearray(binary[:doc['buffers'][0]['byteLength']]);mats=materials(doc,source)
    if has_head:back(doc,data,head_parts,mats,200 if asset_id==TOOLS[0] else 1000)
    if has_plate:plate(doc,data,plate_parts,mats)
    data.extend(bytes(-len(data)%4));doc['buffers'][0]['byteLength']=len(data)
    return doc,bytes(data)
