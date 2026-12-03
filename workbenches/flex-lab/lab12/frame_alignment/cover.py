"""Author the removable A1 plate in FLEX_BODY_MESH local coordinates (mm)."""
from io import BytesIO
import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from lab10.enclosure.geometry import accessor, append_view
from lab12.deck_fit.tile_planar import circle, plane, rect
from lab12.hardware_finishes.black_powder import LOOK, TOKEN, coated_sheet
from lab12.hardware_finishes.surface import material_index
sys.path[:0]=[str(HERE.parent/'deck_fit'),str(HERE.parent/'heater_shaker_master/Sources')]
from deck_mount import BEARING, WIDE_LENGTH as LENGTH
from standard_screw import SOURCE
from shaker_glb import read, values

NAME = 'R124_A1_EXPANSION_COVER'
TOP = -5.0
THICKNESS = 1.0
WIDTH = json.loads((HERE/'measured-profiles.json').read_text())['expansionCover']['widthMm']
REVISION = 2
LEGEND = 'A1 EXPANSION SLOT'
FILE = HERE / 'Flex_A1_Expansion_Cover.glb'


def finish(doc, data):
    img = coated_sheet(LENGTH, WIDTH)
    width, height = img.size
    font = ImageFont.truetype('LiberationSans-Bold.ttf', 29)
    ImageDraw.Draw(img).text((width/2, height/2), LEGEND, fill=(224, 224, 216), font=font, anchor='mm')
    stream = BytesIO()
    img.save(stream, 'PNG', optimize=True)
    image = len(doc.setdefault('images', []))
    doc['images'].append(dict(name='A1 expansion slot print', mimeType='image/png',
                              bufferView=append_view(doc, data, stream.getvalue())))
    tex = len(doc.setdefault('textures', []))
    doc['textures'].append({'source': image})
    mat = len(doc.setdefault('materials', []))
    doc['materials'].append({'name':'A1 fine black powder coat with print','extras':{'fdt_material_token':TOKEN},
        'pbrMetallicRoughness':{'baseColorTexture':{'index':tex},'roughnessFactor':LOOK['roughness'],'metallicFactor':LOOK['metalness']}})
    return mat


def parts(doc, data):
    profile = json.loads((HERE / 'measured-profiles.json').read_text())
    centres = np.array(profile['capScrewCentresXZ'])
    cx,cz = centres.mean(axis=0)
    x0,x1=cx-LENGTH/2,cx+LENGTH/2
    z0,z1=cz-WIDTH/2,cz+WIDTH/2
    outline = rect(x0, x1, z0, z1, 3.1)
    upper = [circle(x,z,2.50,96) for x,z in centres]
    lower = [circle(x,z,2.40,96) for x,z in centres]
    stock = []
    bottom = TOP - THICKNESS

    def layer(poly, y):
        return np.stack((poly[...,0], np.full(poly.shape[:-1],y), poly[...,1]),axis=-1)

    def emit(t, coated=False):
        n = np.cross(t[1]-t[0],t[2]-t[0])
        n /= np.linalg.norm(n)
        uv = (t[:,[0,2]]-[x0,z0])/[x1-x0,z1-z0] if coated else np.zeros((3,2))
        stock.extend(np.column_stack((t/1000,np.tile(n,(3,1)),uv)))

    for y, holes, sign in [(TOP,upper,1),(bottom,lower,-1)]:
        for t in layer(plane([outline],holes), y):
            if np.cross(t[1]-t[0],t[2]-t[0])[1]*sign < 0:
                t=t[::-1]
            emit(t, y==TOP)
    for outer,inner in [(outline[::-1],outline[::-1]),*zip(upper,lower)]:
        a,b = layer(outer,TOP),layer(inner,bottom)
        for i in range(len(a)):
            j=(i+1)%len(a)
            emit(np.array([a[i],b[i],b[j]]))
            emit(np.array([a[i],b[j],a[j]]))
    verts,idx=np.unique(np.asarray(stock).round(8),axis=0,return_inverse=True)
    plate={'attributes':{'POSITION':accessor(doc,data,verts[:,:3]),'NORMAL':accessor(doc,data,verts[:,3:6]),
                         'TEXCOORD_0':accessor(doc,data,verts[:,6:])},
           'indices':accessor(doc,data,idx.ravel(),indices=True),'material':finish(doc,data)}
    # Seat the production deck screw on this thin sheet, using its own flat bearing face.
    src,buf=read(SOURCE)
    original=src['meshes'][0]['primitives'][0]
    attrs=original['attributes']
    pos=values(src,buf,attrs['POSITION'])
    normals=values(src,buf,attrs['NORMAL'])
    idx=values(src,buf,original['indices']).ravel()
    points=np.concatenate([pos+np.array([x,TOP-BEARING,z])/1000 for x,z in centres])
    screws={'attributes':{'POSITION':accessor(doc,data,points),'NORMAL':accessor(doc,data,np.tile(normals,(2,1)))},
            'indices':accessor(doc,data,np.concatenate([idx,idx+len(pos)]),indices=True),
            'material':material_index(doc,src['materials'][original['material']])}
    return plate,screws


def upgrade(doc,data,asset_id):
    from lab12.frame_alignment.surface import ASSETS
    if asset_id not in ASSETS:
        return doc,data
    node=next(n for n in doc['nodes'] if n.get('name')==NAME)
    mesh=doc['meshes'][node['mesh']]
    if mesh.get('extras',{}).get('coverRevision')==REVISION:
        return doc,data
    data=bytearray(data)
    mesh['primitives']=list(parts(doc,data))
    mesh.setdefault('extras',{}).update(coverThicknessMm=THICKNESS,coverRevision=REVISION)
    doc['buffers'][0]['byteLength']=len(data)
    return doc,data


def export():
    from subprocess import run
    run([sys.executable, str(HERE.parent/'deck_assets/Sources/release.py')], check=True)


if __name__=='__main__':
    export()
