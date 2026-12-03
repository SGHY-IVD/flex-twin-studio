"""Fit rear-panel, bare gantry and 96-channel ID details in existing asset frames."""
from collections import Counter
import math
from pathlib import Path

import numpy as np

from lab10.enclosure import surface as r10
from lab10.enclosure.geometry import Frame, Hardware, accessor, append_view, circ, linear, read, rect
from lab11.wide.geometry import holes
from . import artwork

HOSTS = r10.HOSTS
WIDE = {'R04/pipette/flex_96channel_200', 'R04/pipette/flex_96channel_1000'}
REAR = r10.REAR
PLATE_BOX = (.312, .247, .120, .048)
POWER_X = .339
PORT_X = (-.184, -.153, -.121, -.080)
WELL_DEPTH = .034
MOUNT_DATUM = {
    'LEFT': (.37686017, .52044922, -.44552034),
    'RIGHT': (.43086016, .52044922, -.44552034),
}
# In the instrument-mount coordinate system used by the narrow pipette rear face.
PIN_X = -.0012
PIN_Y = (-.0002, -.105)
PIN_TIP = .00412
CONTACT_X, CONTACT_Y = -.0243, -.0367


def mesh_at(doc, name):
    node = next(n for n in doc['nodes'] if n.get('name') == name)
    return doc['meshes'][node['mesh']]


def material(doc, name, metal, rough, tint=None):
    pbr = {'metallicFactor': metal, 'roughnessFactor': rough}
    if tint:
        pbr['baseColorFactor'] = [*(linear(c) for c in tint), 1]
    doc['materials'].append({'name': name, 'pbrMetallicRoughness': pbr})
    return len(doc['materials']) - 1


def specular_response(doc, index, factor):
    doc['materials'][index]['extensions'] = {'KHR_materials_specular': {'specularFactor': factor}}
    used = doc.setdefault('extensionsUsed', [])
    if 'KHR_materials_specular' not in used:
        used.append('KHR_materials_specular')


def hardware_materials(doc, data):
    mats = {
        'polymer': material(doc, 'R125_HOST_SOCKET_POLYMER', .025, .57),
        'well': material(doc, 'R125_HOST_RECESS_LINER', .00, .77),
        'metal': material(doc, 'R125_HOST_CONNECTOR_STEEL', .79, .32),
        'contact': material(doc, 'R125_HOST_CONTACT', .67, .35),
        'mark': material(doc, 'R125_HOST_SCREENPRINT', .015, .56),
        'ink': material(doc, 'R125_HOST_PRINT_ATLAS', 0., .56),
    }
    specular_response(doc, mats['well'], .16)
    view = append_view(doc, data, Path(__file__).with_name('rear-print.png').read_bytes())
    doc['images'].append({'name':'R125 Flex rear service print', 'mimeType':'image/png', 'bufferView':view})
    sampler = {'magFilter':9729, 'minFilter':9987, 'wrapS':33071, 'wrapT':33071}
    samplers = doc.setdefault('samplers', [])
    if sampler not in samplers:
        samplers.append(sampler)
    doc['textures'].append({'source':len(doc['images'])-1, 'sampler':samplers.index(sampler)})
    ink = doc['materials'][mats['ink']]
    ink.update(alphaMode='MASK', alphaCutoff=.30)
    ink['pbrMetallicRoughness']['baseColorTexture'] = {'index':len(doc['textures'])-1}
    return mats


def remove_old_rear_details(doc, data, mesh):
    """Remove the R10 wells, labels and the one quad bearing its rear graphic."""
    old = Hardware()
    r10.bays(old)
    r10.decal(old,REAR,(0,.288,.8,.77),r10.artwork.REAR,.00033)
    for finish, faces in old.faces.items():
        name = 'MAT_FLEX_ENCLOSURE_' + finish.upper() + '_R10'
        primitive, = (p for p in mesh['primitives'] if doc['materials'][p['material']]['name'] == name)
        expected = np.asarray([vertex[0] for vertex in faces], dtype='<f4').reshape(-1, 3, 3)
        remaining = Counter(tri.tobytes() for tri in expected)
        points = read(doc, data, primitive['attributes']['POSITION'])
        indices = read(doc, data, primitive['indices']).reshape(-1, 3)
        keep = []
        for ids in indices:
            key = points[ids].tobytes()
            if remaining[key]:
                remaining[key] -= 1
            else:
                keep.append(ids)
        if any(remaining.values()) or not keep:
            raise ValueError('Unrecognized R10 enclosure geometry: ' + finish)
        primitive['indices'] = accessor(doc, data, np.asarray(keep).ravel(), indices=True)


def restore_rear_print(doc, data, mesh):
    # Photo 04 and the STEP rear sheet (415-00319) both show continuous metal
    # at the two old fan centres. Only the two unsupported patches of the
    # original graphic are cropped; all other R10 artwork samples its own UVs.
    u0,u1,y0,y1=-.40,.40,-.097,.673
    cut_low,cut_high=.253,.381
    l,t,r,b=r10.artwork.REAR
    def emit(left,right,low,high):
        region=(l+(left-u0)/(u1-u0)*(r-l),t+(y1-high)/(y1-y0)*(b-t),
                l+(right-u0)/(u1-u0)*(r-l),t+(y1-low)/(y1-y0)*(b-t))
        r10.decal(h,REAR,((left+right)/2,(low+high)/2,right-left,high-low),region,.00033)
    h=Hardware()
    emit(u0,u1,y0,cut_low)
    emit(u0,u1,cut_high,y1)
    for left,right in ((u0,-.171),(-.043,.043),(.171,u1)):
        emit(left,right,cut_low,cut_high)
    ink=next(i for i,m in enumerate(doc['materials']) if m['name']=='MAT_FLEX_ENCLOSURE_INK_R10')
    h.emit(doc,data,mesh,{'ink':ink})


def print_decal(h, frame, box, region, depth):
    x, y, w, height = box
    l,t,r,b = [v/artwork.SIZE for v in region]
    corners = [(x-w/2,y+height/2), (x-w/2,y-height/2),
               (x+w/2,y-height/2), (x+w/2,y+height/2)]
    h.face('ink', [frame.point(u,v,depth) for u,v in corners], (255,255,255),
           [(l,t),(l,b),(r,b),(r,t)])


def drive(h, frame, x, y, r, base):
    """A dark fastener with a narrow steel land and a recessed six-sided drive."""
    flange, head = circ(x,y,r,18), circ(x,y,r*.79,18)
    h.join(frame,'metal',flange,base,head,base+.00050,(79,82,82))
    mouth = circ(x,y,r*.45,6)
    # Match the circular head to the six corners without blanketing the drive.
    for i in range(6):
        j=(i+1)%6
        edge = [head[(i*3+s)%18] for s in range(4)]
        h.face('metal',[frame.point(*p,base+.00050) for p in [*edge,mouth[j],mouth[i]]],
               (47,49,50))
    h.join(frame,'polymer',mouth,base+.00050,mouth,base+.00005,(34,35,35))
    h.fill(frame,'polymer',mouth,base+.00005,(23,25,25))


def rocker(h):
    x, y = POWER_X, .150
    outside, inner = rect(x,y,.0165,.0258,.0015), rect(x,y,.0135,.0223,.0011)
    skirt = rect(x,y,.0175,.0267,.0016)
    h.join(REAR,'polymer',skirt,.00038,outside,.00130,(44,45,45))
    h.join(REAR,'polymer',outside,.00130,inner,.00130,(64,65,65))
    h.join(REAR,'polymer',inner,.00130,inner,.00047,(32,33,33))
    h.fill(REAR,'polymer',inner,.00047,(21,22,22))
    cap = rect(x,y,.0123,.0206,.0008)
    top = rect(x,y,.0115,.0198,.0007)
    def depth(v):
        return .00238 + (v-y)*.136
    for i, a in enumerate(cap):
        j=(i+1)%len(cap)
        h.face('polymer',[REAR.point(*a,.00052),REAR.point(*cap[j],.00052),
                          REAR.point(*top[j],depth(top[j][1])),REAR.point(*top[i],depth(top[i][1]))],
               (59,61,61))
    h.face('polymer',[REAR.point(u,v,depth(v)) for u,v in top],(54,56,56))
    def printed(points):
        return [REAR.point(u,v,depth(v)+.000055) for u,v in points]
    h.face('mark',printed(rect(x,y+.0049,.00069,.0032)),(226,226,222))
    outer, inner = circ(x,y-.0049,.00170,20), circ(x,y-.0049,.00112,20)
    for i in range(20):
        j=(i+1)%20
        h.face('mark',printed([outer[i],outer[j],inner[j],inner[i]]),(225,226,222))
    return REAR.point(x,y,depth(y)).tolist()


def aux_sleeve(h, ceiling, x):
    outer, tip, bore = circ(x,0,.0062,22),circ(x,0,.0059,22),circ(x,0,.0045,22)
    h.join(ceiling,'metal',outer,.00024,outer,.0070,(152,155,154))
    h.join(ceiling,'metal',outer,.0070,tip,.0076,(184,185,182))
    h.join(ceiling,'metal',tip,.0076,bore,.0076,(160,163,161))
    h.join(ceiling,'metal',bore,.0076,bore,.0049,(87,91,92))
    h.fill(ceiling,'polymer',bore,.0049,(38,41,42))
    for dx,dy in ((-.0015,-.0015),(.0015,-.0015),(-.0015,.0015),(.0015,.0015)):
        h.fill(ceiling,'contact',circ(x+dx,dy,.00048,8),.00535,(142,135,102))


def rounded_profile(x, y, w, height, radius):
    result = []
    for dx, dy, phase in ((1,1,0),(-1,1,90),(-1,-1,180),(1,-1,270)):
        for degree in range(phase, phase+91, 15):
            angle = math.radians(degree)
            result.append((x+dx*(w/2-radius)+radius*math.cos(angle),
                           y+dy*(height/2-radius)+radius*math.sin(angle)))
    return result


def rear_hardware(h):
    top, low = r10.BAY_HIGH, r10.BAY_LOW
    cy, height = (top+low)/2, top-low
    for x,w in r10.BAYS:
        outer = rounded_profile(x,cy,w+.00165,height+.00165,.00018)
        bevel = rounded_profile(x,cy,w-.001,height-.001,.0038)
        throat = rounded_profile(x,cy,w-.0046,height-.0046,.0050)
        h.join(REAR,'well',outer,.00046,bevel,.00069,(52,54,54))
        h.join(REAR,'well',bevel,.00069,throat,-.00245,(47,49,49))
        h.join(REAR,'well',throat,-.00245,throat,-WELL_DEPTH,(40,42,43))
        h.fill(REAR,'well',throat,-WELL_DEPTH,(36,38,39))
    # On the photographed unit the connectors are on the horizontal ceiling.
    # A face halfway into the pocket leaves room for the full IEC shell.
    ceiling = Frame((r10.CENTER,top-.0024,r10.BACK+.0177),(-1,0,0),(0,0,-1))
    ports = {}
    for x, kind, label in zip(PORT_X,('aux','aux','usbB','ethernet'),('AUX-1','AUX-2','USB-B','Ethernet')):
        if kind=='aux':
            aux_sleeve(h,ceiling,x)
        else:
            r10.socket(h,ceiling,x,0,.00025,kind)
        ports[label] = ceiling.point(x,0,.0076 if kind=='aux' else .0018).tolist()
    r10.socket(h,ceiling,.296,0,.00025,'iec')
    ports['IEC-C14'] = ceiling.point(.296,0,.0018).tolist()
    ports['power-switch'] = rocker(h)
    print_decal(h,REAR,PLATE_BOX,artwork.PLATE,.00048)
    print_decal(h,REAR,(-.128,.177,.160,.022),artwork.DATA,.00051)
    print_decal(h,REAR,(.296,.180,.021,.0145),artwork.INLET,.00051)
    print_decal(h,REAR,(POWER_X,.180,.0128,.0128),artwork.POWER,.00051)
    for x,y in ((.278,.198),(.374,.201),(.358,.178),(.337,.049)):
        drive(h,REAR,x,y,.0028,.00040)
    return ports


def mount_hardware(h, side):
    f = Frame(MOUNT_DATUM[side],(1,0,0),(0,1,0))
    lo, hi = (-.05105,.00895) if side=='LEFT' else (-.04105,.01895)
    # Printed white registration tracks and stop ticks. The right service cover
    # interrupts its track. The clear over-label on the photographed unit is unverified.
    stripe = lo+.0097 if side=='LEFT' else hi-.0085
    spans = [(.027,.094),(-.094,.016)] if side=='LEFT' else [
        (.0701,.094),(.027,.0688),(-.012,.016),(-.094,-.065)]
    for y0,y1 in spans:
        h.fill(f,'mark',rect(stripe,(y0+y1)/2,.00105,y1-y0),.00022,(207,213,212))
    sign = -1 if side=='LEFT' else 1
    for y in (.0019,-.0836):
        h.fill(f,'mark',rect(stripe+sign*.00185,y,.0044,.00090),.00023,(207,213,212))
    if side=='RIGHT':
        h.fill(f,'polymer',rect((lo+hi)/2,.0695,.057,.00059),.00023,(24,26,26))
        x,y=lo+.019,.0907
        h.fill(f,'mark',rect(x,y-.00115,.0016,.0023),.00023,(196,202,202))
        h.fill(f,'mark',[(x-.0016,y),(x+.0016,y),(x,y+.0022)],.00023,(196,202,202))
        for cy in (-.0090,-.0493):
            drive(h,f,hi-.0035,cy,.00195,.00018)
    for x in ((-.0320,.0020) if side=='LEFT' else (.004,)):
        drive(h,f,x,.0225,.0031,-.00272)
    for x,y in [(lo+.0042,.0899),(hi-.0042,.0899),(lo+.005,-.109),(hi-.005,-.109)]:
        drive(h,f,x,y,.00235,.00018)
    # Narrow tools use the same mounting interface on either Z stage.
    for y in PIN_Y:
        collar, post = circ(PIN_X,y,.00325,20), circ(PIN_X,y,.00257,20)
        end = circ(PIN_X,y,.00223,20)
        h.join(f,'metal',collar,.00016,post,.00060,(107,115,114))
        h.join(f,'metal',post,.00060,post,PIN_TIP-.00046,(174,181,180))
        h.join(f,'metal',post,PIN_TIP-.00046,end,PIN_TIP,(194,200,198))
        h.fill(f,'metal',end,PIN_TIP,(172,181,178))
    for y in (.0015,-.0854):
        outer = circ(-.0320,y,.00255,24)
        bore = circ(-.0320,y,.00188,24)
        h.join(f,'metal',outer,.00017,bore,-.00028,(77,82,83))
        h.join(f,'metal',bore,-.00028,bore,-.00165,(46,50,52))
        h.fill(f,'polymer',bore,-.00165,(22,25,26))
    x, y = CONTACT_X, CONTACT_Y
    lip=rect(x,y,.00645,.0271,.0020)
    mouth=rect(x,y,.00535,.0249,.0015)
    h.join(f,'polymer',lip,.00016,mouth,.00141,(57,59,57))
    h.join(f,'polymer',mouth,.00141,mouth,.00032,(41,44,43))
    h.fill(f,'polymer',mouth,.00032,(27,30,30))
    # The broad ring at each end belongs to the contact carrier.
    for cy in (y-.0172,y+.0172):
        drive(h,f,x,cy,.00232,.00021)
    h.fill(f,'polymer',rect(x,y+.0108,.0038,.0015,.00055),.00066,(45,48,47))
    for i in range(11):
        cy=y+(i-5)*.00188-.0011
        for cx in (x-.00098,x+.00098):
            for v0,v1,z0,z1 in ((cy-.00039,cy,.00048,.00087),(cy,cy+.00039,.00087,.00052)):
                h.face('contact',[f.point(cx-.00066,v0,z0),f.point(cx+.00066,v0,z0),
                                  f.point(cx+.00066,v1,z1),f.point(cx-.00066,v1,z1)],(144,133,103))
    return f


def move_stock_mount_face(doc, data, mesh, side):
    # R12.4's broad cap was ~2.06 mm past the tool anchor, inside the tool's
    # +0.42 mm mating face. Seat only the inherited mount solids into the
    # carriage, leaving both tool anchors and all stage transforms untouched.
    remapped = {}
    for primitive in mesh['primitives']:
        attr = primitive['attributes']['POSITION']
        if attr not in remapped:
            points=read(doc,data,attr)
            points[:,2] -= np.float32(.00195)
            remapped[attr]=accessor(doc,data,points)
        primitive['attributes']['POSITION']=remapped[attr]
    # Open the solid cap at the two screw receivers on the tool-mating face.
    f = MOUNT_DATUM[side]
    sites = [(f[0]-.0320, f[1]+y, .00248) for y in (.0015,-.0854)]
    solid, = (p for p in mesh['primitives']
              if np.ptp(read(doc,data,p['attributes']['POSITION'])[:,1]) > .18)
    holes(doc,data,solid,sites,zmin=f[2]-.00018,zmax=f[2]+.00020)


def wide_identity(doc):
    names = {n.get('name') for n in doc['nodes']}
    if not any(name and name.startswith('FLEX_96CHANNEL_') and name.endswith('_ROOT')
               and 'MOUNTING_PLATE' not in name for name in names):
        return
    plate = material(doc,'R125_96_ID_PLATE',.015,.54,(26,29,30))
    specular_response(doc,plate,.35)
    ink = material(doc,'R125_96_ID_INK',.025,.56,(217,220,218))
    targets = {'IDENTITY_FLEX','IDENTITY_96-CHANNEL','IDENTITY_200 µL','IDENTITY_1000 µL',
               'LASER_MARK__DROPLET','LASER_MARK__OPEN_RING'}
    for node in doc['nodes']:
        name=node.get('name')
        if name=='IDENTIFICATION_PLATE' or name in targets:
            for primitive in doc['meshes'][node['mesh']]['primitives']:
                primitive['material']=plate if name=='IDENTIFICATION_PLATE' else ink


def apply(doc, binary, asset_id):
    if asset_id not in HOSTS | WIDE:
        return doc,binary
    extras=doc['asset'].setdefault('extras',{})
    if extras.get('hostSurfaceR125'):
        return doc,binary
    data=bytearray(binary[:doc['buffers'][0]['byteLength']])
    if asset_id in HOSTS:
        body=mesh_at(doc,'FLEX_BODY_MESH')
        remove_old_rear_details(doc,data,body)
        restore_rear_print(doc,data,body)
        mats=hardware_materials(doc,data)
        h=Hardware()
        ports=rear_hardware(h)
        h.emit(doc,data,body,mats)
        body['extras']['enclosureR10']['portFaces'].update(ports)
        for side in MOUNT_DATUM:
            mount=mesh_at(doc,'CARRIAGE_X_'+side+'_MOUNT_MESH')
            move_stock_mount_face(doc,data,mount,side)
            hardware=Hardware()
            mount_hardware(hardware,side)
            hardware.emit(doc,data,mount,mats)
    wide_identity(doc)
    extras['hostSurfaceR125']=True
    data.extend(bytes(-len(data)%4))
    doc['buffers'][0]['byteLength']=len(data)
    return doc,bytes(data)
