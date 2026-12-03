"""Build ordinary deck tile assets from the unmodified tile masters."""
from io import BytesIO
import sys
from pathlib import Path
from copy import deepcopy
import numpy as np
from scipy.ndimage import gaussian_filter
from PIL import Image
from interface import HERE,AXES,center_axes,fit,fit_center
from shaker_glb import read,write,locate,values,remap,texture_refs,compact_binary
from frame_surface import stream
from tile_saddle import trim,saddle
from tile_geometry import Surfaces,fastener,pockets,rect,circle

def texture(doc,buf,label,image):
    dst=BytesIO();Image.fromarray(image).save(dst,format='PNG',optimize=True)
    blob=dst.getvalue()
    buf.extend(bytes(-len(buf)%4))
    view=len(doc['bufferViews'])
    doc['bufferViews'].append(dict(buffer=0,byteOffset=len(buf),byteLength=len(blob)))
    buf.extend(blob)
    img=len(doc['images']);doc['images'].append(dict(name=label,bufferView=view,mimeType='image/png'))
    idx=len(doc['textures']);doc['textures'].append(dict(source=img))
    return idx

def finishes(d,b):
    def material(name,props,**extra):
        index=len(d['materials']);d['materials'].append(dict(name=name,pbrMetallicRoughness=props,**extra));return index
    rng=np.random.default_rng(41500401);shape=(384,384)
    grain=gaussian_filter(rng.standard_normal(shape),(.55,20),mode='wrap')
    grain=np.clip(grain/grain.std(),-2.7,2.7)
    orm=np.full((*shape,3),255,dtype='u1');orm[:,:,1]=(99+11*grain).astype('u1');orm[:,:,2]=247
    rough=texture(d,b,'Brushed insert roughness',orm)
    albedo=texture(d,b,'Brushed insert base',np.stack([(c+4*grain).astype('u1') for c in (211,209,202)],axis=-1))
    brushed=material('MAT_FLEX_BRUSHED_METAL_INSERT',dict(baseColorTexture={'index':albedo},metallicRoughnessTexture={'index':rough}),
                     extensions={'KHR_materials_anisotropy':{'anisotropyStrength':.43}},extras={'fdt_material_token':'flex.metal.brushed_insert'})
    if 'KHR_materials_anisotropy' not in d.setdefault('extensionsUsed',[]):d['extensionsUsed'].append('KHR_materials_anisotropy')
    metal=material('FLEX_LOCATOR_SCREW',dict(baseColorFactor=[.52,.58,.57,1],metallicFactor=.90,roughnessFactor=.26))
    dark=material('FLEX_RECESSED_SOCKET',dict(baseColorFactor=[.10,.12,.115,1],metallicFactor=.63,roughnessFactor=.42))
    paint=next(i for i,m in enumerate(d['materials']) if m['name']=='MAT_FLEX_PAINT_SILVER')
    grain2=gaussian_filter(rng.normal(size=(256,256)),.63,mode='wrap')
    dy,dx=np.gradient(grain2)
    vectors=np.stack([-dx*.40,-dy*.40,np.ones_like(dx)],axis=-1)
    vectors/=np.linalg.norm(vectors,axis=-1,keepdims=True)
    micro=texture(d,b,'Silver coating fine grain',np.uint8(np.clip((vectors+1)*127.5,0,255)))
    for material_def in d['materials']:
        if material_def['name'].startswith('MAT_FLEX_PAINT_SILVER'):
            material_def['normalTexture']=dict(index=micro,texCoord=1,scale=.24)
    clips={}
    for key,tint,tr,r in [('BLUE',[.24,.54,.84,1],.91,.13),('CLEAR',[.966,.977,.976,1],.96,.115)]:
        i=next(i for i,m in enumerate(d['materials']) if m['name']==f'R125_DECK_CLIP_{key}')
        m=d['materials'][i];m['pbrMetallicRoughness'].update(baseColorFactor=tint,roughnessFactor=r)
        ext=m['extensions'];ext['KHR_materials_transmission']['transmissionFactor']=tr
        vol=ext['KHR_materials_volume'];vol['thicknessFactor']=.0022
        if key=='BLUE':vol.update(attenuationColor=[.24,.58,.91],attenuationDistance=.007)
        clips[key]=i
    return paint,brushed,metal,dark,clips

def install_screws(d,b,col,base):
    src,data=read(HERE.parent/'caddies/Flex_Deck_Socket_Head.glb')
    prim=src['meshes'][0]['primitives'][0];mat=deepcopy(src['materials'][prim['material']])
    idx=len(d['materials']);d['materials'].append(mat)
    attrs={key:stream(d,b,base['attributes'][key],values(src,data,acc)) for key,acc in prim['attributes'].items()}
    indices=stream(d,b,base['indices'],values(src,data,prim['indices']),indices=True)
    mesh=len(d['meshes'])
    d['meshes'].append(dict(name='STANDARD_DECK_SOCKET_HEAD',primitives=[dict(material=idx,attributes=attrs,indices=indices)]))
    root=d['nodes'][d['scenes'][d['scene']]['nodes'][0]]
    for side,x in zip(('LEFT','RIGHT'),(AXES,center_axes(),128-AXES[::-1])[col-1]):
        root['children'].append(len(d['nodes']))
        d['nodes'].append(dict(name='DECK_INSTALL_SCREW_'+side,mesh=mesh,translation=[float(x)/1000,0,-.043]))

def finish(model,col):
    d,b=model
    if d['asset'].get('extras',{}).get('ordinaryTileFinish')==1:return model
    paint,brushed,metal,dark,clips=finishes(d,b)
    def mesh(name):return d['meshes'][d['nodes'][locate(d,name)]['mesh']]['primitives']
    chassis=mesh('STANDARD_CHASSIS_MESH');base=chassis[0]
    axes=(AXES,center_axes(),128-AXES[::-1])[col-1]
    footprint=trim(d,b,base,axes)
    sculpt=Surfaces();voids=pockets(col)
    for axis,side in zip(axes,(1,-1)):
        footprint.extend(saddle(sculpt,paint,axis,side,4.5 if col==2 else 4.75))
    sculpt.plane(paint,footprint,voids,-6,-1)
    for p in voids:
        sculpt.wall(paint,p,-6,-3.95,True);sculpt.plane(paint,[p],[],-3.95,-1)
    bracket=rect(41.5,86.5,-66.1,-19.9,3.9)
    sculpt.wall(paint,bracket,-7.25,-6);sculpt.plane(paint,[bracket],[],-7.25,-1)
    for x in (11.,117.):
        for z in (-11.,-75.):
            outer=circle(x,z,6.5);inner=circle(x,z,1.25)
            sculpt.wall(paint,outer,-9.,-6.);sculpt.plane(paint,[outer],[inner],-9.,-1)
            sculpt.wall(metal,inner,-9.,-6.,True)
    for z in (-28.5,-57.5):
        boss=circle(64,z,4.25)
        sculpt.wall(paint,boss,-8.4,-7.25);sculpt.plane(paint,[boss],[],-8.4,-1)
        fastener(sculpt,64,z,-8.4,2.35,1.45,-1,metal,dark)
    chassis.extend(sculpt.primitives(d,b,base))
    ring=Surfaces();outer=rect(44.21,83.79,-62.79,-23.21,3.65);center=rect(54.1,73.9,-52.9,-33.1,2.3)
    holes=[circle(64,z,1.35) for z in (-28.5,-57.5)]
    ring.plane(brushed,[outer],[center,*holes],-.035,1)
    ring.wall(brushed,outer,-3.97,-.035);ring.wall(brushed,center,-3.97,-.035,True)
    for z,hole in zip((-28.5,-57.5),holes):
        ring.wall(brushed,hole,-3.97,-.035,True);pin=circle(64,z,1.12)
        ring.plane(metal,[pin],[],-.28,1);ring.wall(metal,pin,-3.97,-.28)
    mesh('STANDARD_CENTER_INSERT_MESH')[:]=ring.primitives(d,b,base)
    for name,key,seats in [('STANDARD_BLUE_SPRING_CLIP_MESH','BLUE',[(11,-75)]),
                           ('STANDARD_PASSIVE_CLIPS_MESH','CLEAR',[(11,-11),(117,-11),(117,-75)])]:
        parts=mesh(name);plastic=next(p for p in parts if p['material']==clips[key])
        pts=values(d,b,plastic['attributes']['POSITION']).astype(float)*1000
        faces=values(d,b,plastic['indices']).reshape(-1,3);coords=pts[faces]
        remove=np.zeros(len(faces),bool)
        for x,z in seats:
            ox=0 if x==11 else 128;oz=0 if z==-11 else -86
            remove|=((np.hypot(coords[:,:,0]-ox,coords[:,:,2]-oz).max(1)<4.82)&(coords[:,:,1].min(1)>1.87)&(coords[:,:,1].max(1)<2.80))
        plastic['indices']=stream(d,b,plastic['indices'],faces[~remove].reshape(-1,1),indices=True)
        locator=Surfaces()
        for x,z in seats:
            rim=circle(x,z,5.32);bore=circle(x,z,2.2)
            locator.wall(clips[key],bore,-.045,1.15,True);locator.plane(clips[key],[rim],[bore],1.15,1)
            fastener(locator,x,z,1.15,3.12,1.42,1,metal,dark)
        parts[:]=[plastic,*locator.primitives(d,b,base)]
    # Keep the paint grain continuous across the rebuilt top and lip.
    for p in chassis:
        if p['material']==paint:
            a=p['attributes'];v=values(d,b,a['POSITION'])*1000
            uv=(v[:,[0,2]]+v[:,1,None]*np.array([.45,.68]))/39.58
            a['TEXCOORD_1']=stream(d,b,a['TEXCOORD_1'],uv)
    install_screws(d,b,col,base)
    primitives=[p for m in d['meshes'] for p in m['primitives']]
    variants=base.get('extensions',{}).get('KHR_materials_variants')
    if variants:
        for p in primitives:
            if p is not base and p['material']==paint:
                p.setdefault('extensions',{})['KHR_materials_variants']=deepcopy(variants)
    variant_refs=[(variant,'material') for p in primitives for variant in p.get('extensions',{}).get('KHR_materials_variants',{}).get('mappings',[])]
    remap(d,'materials',[(p,'material') for p in primitives]+variant_refs)
    remap(d,'textures',texture_refs(d['materials']))
    remap(d,'images',[(t,'source') for t in d['textures']])
    d['asset'].setdefault('extras',{})['ordinaryTileFinish']=1
    return compact_binary(d,b)

if __name__=='__main__':
    # Preserve the historical command while keeping a single release writer.
    import subprocess
    subprocess.run([sys.executable, str(HERE.parent/'deck_assets/Sources/release.py')], check=True)
