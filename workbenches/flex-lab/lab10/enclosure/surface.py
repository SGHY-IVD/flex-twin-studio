"""Refine the exterior of every catalog occurrence of the physical Flex chassis."""
from pathlib import Path

from . import artwork
from .geometry import Frame, Hardware, append_view, circ, punch, rect

HOSTS = {'room','R05/device/flex','R03/robot/flex_robot_base_deck_rim_r02'}
CENTER, BACK, FRONT = .231212, -.60571194, .08428811
REAR = Frame((CENTER,0,BACK),(-1,0,0),(0,1,0))
FORE = Frame((CENTER,0,FRONT),(1,0,0),(0,1,0))
LEFT = Frame((-.203788,0,-.562),(0,0,1),(0,1,0))
RIGHT = Frame((.666212,0,-.562),(0,0,-1),(0,1,0))
# (centre, width), horizontal from the rear observer's left to right.
BAYS = ((-.128,.160),(.296,.066))
BAY_LOW, BAY_HIGH = .046, .165


def decal(h,frame,box,region,depth):
    u,v,w,height=box
    xy=[(u-w/2,v+height/2),(u-w/2,v-height/2),(u+w/2,v-height/2),(u+w/2,v+height/2)]
    l,t,r,b=(c/artwork.SIZE for c in region)
    uv=[(l,t),(l,b),(r,b),(r,t)]
    pts=[frame.point(x,y,depth(y) if callable(depth) else depth) for x,y in xy]
    h.face('ink',pts,(255,255,255),uv)


def socket(h,f,x,y,d,kind):
    """Shallow protective rim, sloped inner wall and visible insert/pins."""
    if kind=='aux':
        outer, rim, inner = circ(x,y,.0071,12),circ(x,y,.0065,12),circ(x,y,.0048,12)
    else:
        shapes={
            'usbA':(.0143,.0064), 'usb9':(.0064,.0143), 'usbB':(.0121,.0115),
            'ethernet':(.0169,.0142),'iec':(.032,.022),
        }
        w,height=shapes[kind]
        def shape(w,ht):
            if kind in ('usbB','iec'):
                c=min(w,ht)*.24
                return [(x-w/2,y-ht/2),(x+w/2,y-ht/2),(x+w/2,y+ht/2-c),
                        (x+w/2-c,y+ht/2),(x-w/2+c,y+ht/2),(x-w/2,y+ht/2-c)]
            return rect(x,y,w,ht,min(w,ht)*.15)
        outer,rim,inner=shape(w,height),shape(w-.0007,height-.0007),shape(w-.0022,height-.0022)
    metal=kind!='iec'
    m='metal' if metal else 'polymer'
    h.join(f,m,outer,d,rim,d+.0018,(122,125,123) if metal else (54,55,54))
    h.join(f,m,rim,d+.0018,inner,d+.0016,(166,169,168) if metal else (68,68,67))
    h.join(f,'polymer',inner,d+.0016,inner,d-.00015,(56,57,56))
    h.fill(f,'polymer',inner,d-.00015,(24,25,25))
    if kind in ('usbA','usb9','usbB'):
        if kind=='usb9':
            tongue=rect(x+.0008,y,.0016,.0095)
        elif kind=='usbB':
            tongue=rect(x,y,.0051,.0030)
        else:
            tongue=rect(x,y-.0012,.0105,.0011)
        h.fill(f,'polymer',tongue,d+.0004,(154,154,145) if kind!='usbB' else (86,88,85))
    elif kind=='aux':
        for dx,dy in ((.0017,.0017),(-.0017,.0017),(.0017,-.0017),(-.0017,-.0017)):
            h.fill(f,'metal',circ(x+dx,y+dy,.00055,6),d+.0005,(151,148,128))
    elif kind=='ethernet':
        for i in range(8):
            h.fill(f,'metal',rect(x+(i-3.5)*.0013,y-.0029,.00045,.0039),d+.00045,(162,150,110))
        h.fill(f,'polymer',rect(x,y+.0041,.0065,.0022),d+.00042,(56,58,56))
    elif kind=='iec':
        for dx,dy in ((-.0069,-.0034),(.0069,-.0034),(0,.0040)):
            h.fill(f,'metal',rect(x+dx,y+dy,.0017,.0045),d+.0011,(159,161,157))


def carrying_caps(h):
    for frame in (FORE,REAR):
        for x in (-.407,.407):
            y=-.100
            a,b,c=(circ(x,y,r,32) for r in (.0113,.0105,.0088))
            h.join(frame,'polymer',a,.0001,b,.0008,(34,35,35))
            h.join(frame,'polymer',b,.0008,c,.00035,(48,49,49))
            d=circ(x,y,.0083,32)
            h.join(frame,'polymer',c,.00035,d,.00095,(28,29,28))
            h.fill(frame,'polymer',d,.00095,(38,39,38))
            # Shallow drive in the head of the installed transport plug.
            h.fill(frame,'polymer',rect(x,y,.0080,.0011,.0004),.00104,(28,29,28))



def bays(h):
    for x,w in BAYS:
        y=(BAY_HIGH+BAY_LOW)/2
        height=BAY_HIGH-BAY_LOW
        outer=rect(x,y,w+.0014,height+.0014)
        edge=rect(x,y,w-.002,height-.002)
        inner=rect(x,y+.0005,w-.009,height-.008)
        h.join(REAR,'polymer',outer,.00032,edge,-.0006,(56,56,55))
        # Slightly splayed throat and reverse bevel intercept grazing angles.
        h.join(REAR,'polymer',edge,-.0006,inner,-.015,(48,49,48))
        h.fill(REAR,'polymer',inner,-.015,(43,44,43))
        # Bottom cable landing rises toward the outside edge.
        lo=BAY_LOW+.001; hi=lo+.037; left=x-w/2+.0038; right=x+w/2-.0038
        h.face('polymer',[REAR.point(left,lo,-.001),REAR.point(right,lo,-.001),
                          REAR.point(right,hi,-.0148),REAR.point(left,hi,-.0148)],(54,54,53))
    ports = {}
    for x,kind,name in ((-.184,'aux','AUX-1'),(-.153,'aux','AUX-2'),(-.121,'usbB','USB-B'),
                        (-.080,'ethernet','Ethernet'),(.296,'iec','IEC-C14')):
        socket(h,REAR,x,.146,-.0148,kind)
        ports[name]=REAR.point(x,.146,-.014).tolist()
    decal(h,REAR,(.284,.019,.114,.038),artwork.PLATE,.00048)
    decal(h,REAR,(-.128,.176,.16,.024),artwork.PORTS,.0004)
    x=.351;y=.148
    rim=rect(x,y,.017,.027,.002)
    h.fill(REAR,'polymer',rim,.0005,(28,30,29))
    face=rect(x,y,.013,.023,.001)
    h.join(REAR,'polymer',rim,.0005,face,.0018,(67,68,66))
    h.fill(REAR,'polymer',face,.0019,(49,49,49))
    decal(h,REAR,(x,.172,.019,.013),artwork.POWER,.0004)
    ports['power-switch']=REAR.point(x,y,.002).tolist()
    return ports


def usb_banks(h,ports):
    for f,start,region in ((LEFT,1,artwork.SIDE_L),(RIGHT,5,artwork.SIDE_R)):
        y=.0266
        outline=rect(0,y,.030,.082,.007)
        face=rect(0,y,.028,.080,.006)
        h.join(f,'polymer',outline,.0002,face,.00095,(54,55,56))
        h.fill(f,'polymer',face,.00095,(35,36,36))
        decal(h,f,(0,y,.028,.077),region,.0012)
        for i in range(4):
            sy=y+.023-i*.01925
            socket(h,f,0,sy,.00148,'usbA')
            ports['USB-'+str(i+start)]=f.point(0,sy,.0025).tolist()
    # Product front view shows USB-9 mounted vertically on the right stile.
    x=.414;y=.250
    socket(h,FORE,x,y,.00055,'usb9')
    ports['USB-9']=FORE.point(x,y,.0018).tolist()


def materials(doc,data):
    atlas=Path(__file__).with_name('enclosure-atlas.png').read_bytes()
    doc['images'].append({'name':'Flex enclosure print and relief R10','mimeType':'image/png',
                          'bufferView':append_view(doc,data,atlas)})
    doc.setdefault('samplers',[]).append({'magFilter':9729,'minFilter':9987,'wrapS':33071,'wrapT':33071})
    doc['textures'].append({'source':len(doc['images'])-1,'sampler':len(doc['samplers'])-1})
    out={}
    for key,metal,rough in [('polymer',0,.62),('metal',.68,.39),('ink',0,.62)]:
        pbr={'metallicFactor':metal,'roughnessFactor':rough}
        m={'name':'MAT_FLEX_ENCLOSURE_'+key.upper()+'_R10','pbrMetallicRoughness':pbr}
        if key=='ink':
            pbr['baseColorTexture']={'index':len(doc['textures'])-1}
            m.update(alphaMode='MASK',alphaCutoff=.27)
        out[key]=len(doc['materials'])
        doc['materials'].append(m)
    return out


def apply(doc,binary,asset_id):
    if asset_id not in HOSTS:
        return doc,binary
    node=next(n for n in doc['nodes'] if n.get('name')=='FLEX_BODY_MESH')
    mesh=doc['meshes'][node['mesh']]
    if 'enclosureR10' in mesh.get('extras',{}):
        return doc,binary
    data=bytearray(binary[:doc['buffers'][0]['byteLength']])
    boxes=[(CENTER-x-w/2,CENTER-x+w/2,BAY_LOW,BAY_HIGH) for x,w in BAYS]
    punch(doc,data,mesh,boxes,BACK)
    h=Hardware()
    carrying_caps(h)
    ports=bays(h)
    usb_banks(h,ports)
    decal(h,REAR,(0,.288,.8,.77),artwork.REAR,.00033)
    # The upper front fascia rolls away above the status lens. Fit its measured
    # curve with three short patches to avoid burying the wordmark at the edges.
    ys=(.6472,.6530,.6590,.6650)
    zs=(.08429,.08429,.08423,.08391)
    x,w=-.1740,.118
    left,top,right,bottom=artwork.LOGO
    for k in range(3):
        y1,y2=ys[k],ys[k+1]
        v1=bottom+(top-bottom)*(y1-ys[0])/(ys[-1]-ys[0])
        v2=bottom+(top-bottom)*(y2-ys[0])/(ys[-1]-ys[0])
        def lift(y):
            return .00032+(zs[k]+(zs[k+1]-zs[k])*(y-y1)/(y2-y1))-FRONT
        decal(h,FORE,(x,(y1+y2)/2,w,y2-y1),(left,v2,right,v1),lift)
    h.emit(doc,data,mesh,materials(doc,data))
    mesh.setdefault('extras',{})['enclosureR10']={
        'frame':'FLEX_BODY_MESH local metres','rearNormal':[0,0,-1],
        'carryHandleState':'four screw-in caps installed','portFaces':ports}
    data.extend(bytes(-len(data)%4))
    doc['buffers'][0]['byteLength']=len(data)
    return doc,bytes(data)
