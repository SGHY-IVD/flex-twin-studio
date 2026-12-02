"""Clear only the movable stool's historical contact imprint from the composed room's floor AO."""
from io import BytesIO
import math

from PIL import Image, ImageFilter

# Projected stool centre and the outer edge of its soft imprint in R07_AO_floor.
# UV1 floor dimensions correspond to 5.82 x 4.52 m. The stool footprint is 0.48 m.
CENTER = (.257692, .379958)
RADIUS = (.46 / 5.82, .46 / 4.52)


def clear_stool(image):
    source=image.convert('L')
    result=source.copy()
    w,h=source.size
    cx,cy=CENTER[0]*w,CENTER[1]*h
    rx,ry=RADIUS[0]*w,RADIUS[1]*h
    pixel=source.load()
    smooth=source.filter(ImageFilter.GaussianBlur(3)).load()
    dest=result.load()
    for y in range(math.floor(cy-ry),math.ceil(cy+ry)+1):
        for x in range(math.floor(cx-rx),math.ceil(cx+rx)+1):
            u,v=(x-cx)/rx,(y-cy)/ry
            d=math.hypot(u,v)
            if d>=1:continue
            dx=rx*math.sqrt(1-v*v);dy=ry*math.sqrt(1-u*u)
            xa,xb=round(cx-dx),round(cx+dx)
            ya,yb=round(cy-dy),round(cy+dy)
            across=(smooth[xa,y]*(xb-x)+smooth[xb,y]*(x-xa))/max(1,xb-xa)
            vertical=(smooth[x,ya]*(yb-y)+smooth[x,yb]*(y-ya))/max(1,yb-ya)
            # Interpolate from the surrounding measured floor. Feather the outer
            # 20% so the static cabinet/wall gradients continue across this patch.
            blend=max(0,min(1,(1-d)/.20))
            blend=blend*blend*(3-2*blend)
            old=pixel[x,y]
            grain=max(-2,min(2,pixel[x+150,y]-smooth[x+150,y]))
            floor=min(255,(across+vertical)*.5+grain)
            dest[x,y]=round(old+max(0,floor-old)*blend)
    return result


def apply(doc,binary,asset_id):
    if asset_id!='room':return doc,binary
    mat=next((m for m in doc['materials'] if m.get('name')=='MAT_LAB_FLOOR_R06__floor_AO'),None)
    if not mat or 'occlusionTexture' not in mat:return doc,binary
    image=doc['images'][doc['textures'][mat['occlusionTexture']['index']]['source']]
    if image.get('name')!='R07_AO_floor':return doc,binary
    view=doc['bufferViews'][image['bufferView']]
    offset=view.get('byteOffset',0)
    with Image.open(BytesIO(binary[offset:offset+view['byteLength']])) as source:
        if source.size!=(896,696):raise ValueError('R07 floor AO layout changed')
        revised=clear_stool(source)
    stream=BytesIO()
    revised.save(stream,format='PNG',optimize=True)
    out=bytearray(binary[:doc['buffers'][0]['byteLength']])
    out.extend(bytes(-len(out)%4))
    data=stream.getvalue()
    image['bufferView']=len(doc['bufferViews'])
    image['name']='R09_AO_floor_fixed_furnishings'
    image['mimeType']='image/png'
    doc['bufferViews'].append({'buffer':0,'byteOffset':len(out),'byteLength':len(data)})
    out.extend(data)
    doc['buffers'][0]['byteLength']=len(out)
    return doc,bytes(out)
