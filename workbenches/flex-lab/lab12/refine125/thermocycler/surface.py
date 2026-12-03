"""Photo-registered exterior details for the GEN2 cycler, Magnetic Block and reusable calibration block."""
from io import BytesIO
from math import cos, pi, sin
from pathlib import Path

import numpy as np
from PIL import Image

from lab10.enclosure.geometry import Frame, append_view, circ, rect
from lab11.wide.geometry import Faces, accessor, holes, values
from lab12.caddies.surface import positions
from lab12.hardware_finishes.surface import coating, material_index
from . import artwork

TC = 'R03/modules/flex_thermocycler_module_v2'
MAG = 'R03/modules/flex_magnetic_block_v1'
CAL = 'R04/other/opentrons_calibration_adapter_thermocycler_module'
ASSETS = {TC, MAG, CAL}
HERE = Path(__file__).resolve().parent
MARK = 'r125ThermocyclerSurface'
VENT_Y, VENT_Z = -57.2, -63.3  # side aperture centre in module-local mm
REAR_CENTER = 43.87


def named_primitives(doc, node):
    return doc['meshes'][node['mesh']]['primitives']


def single(doc, node):
    prim, = named_primitives(doc, node)
    return prim


def mat(doc, name, rgb, metal, roughness):
    return material_index(doc, {'name': name, 'pbrMetallicRoughness': {
        'baseColorFactor': [*rgb, 1], 'metallicFactor': metal, 'roughnessFactor': roughness}})


def texture(doc, data, name, payload, nearest=False):
    filt = {'magFilter': 9728, 'minFilter': 9728} if nearest else {'magFilter': 9729, 'minFilter': 9987}
    samplers = doc.setdefault('samplers', [])
    sampler = {'wrapS': 33071, 'wrapT': 33071, **filt}
    if sampler not in samplers:
        samplers.append(sampler)
    images = doc.setdefault('images', [])
    images.append({'name': name, 'bufferView': append_view(doc, data, payload), 'mimeType': 'image/png'})
    textures = doc.setdefault('textures', [])
    textures.append({'source': len(images)-1, 'sampler': samplers.index(sampler)})
    return len(textures)-1


def print_material(doc, data):
    index = texture(doc, data, 'R125_TC_HARDWARE_PRINTS', (HERE/'prints.png').read_bytes())
    return material_index(doc, {'name': 'R125_TC_SURFACE_PRINT', 'alphaMode': 'MASK', 'alphaCutoff': .40,
                               'pbrMetallicRoughness': {'baseColorTexture': {'index': index},
                                                        'metallicFactor': .0, 'roughnessFactor': .60}})


def child(doc, parent, name, primitives):
    parent.setdefault('children', []).append(len(doc['nodes']))
    doc['nodes'].append({'name': name, 'mesh': len(doc['meshes']), 'extras': {'fdt_role': 'surface_detail'}})
    doc['meshes'].append({'name': name, 'primitives': primitives})


def decal(doc, data, material, x, y, z, width, depth, box, rear=False):
    # glTF (0,0) is the top-left texel. Rotate both in-plane axes for a rear-facing symbol.
    sign = -1 if rear else 1
    frame = np.array(((-1,-1), (1,-1), (1,1), (-1,1))) * (width/2, depth/2) * sign
    xyz = np.array([(x+dx, y, z+dz) for dx,dz in frame])/1000
    l,t,r,b = np.array(box) / np.array(artwork.SIZE*2)
    return {'attributes': {'POSITION': accessor(doc, data, xyz), 'NORMAL': accessor(doc, data, [[0,1,0]]*4),
                           'TEXCOORD_0': accessor(doc, data, [(l,t),(r,t),(r,b),(l,b)])},
            'indices': accessor(doc, data, [0,2,1,0,3,2], True), 'material': material}


def project_cut(doc, data, node, origin, axes, perimeter):
    # Clip the original indexed triangles in the aperture plane, keeping finish UVs/normals.
    # Source buffer views may be shared, so their projected coordinates are temporary.
    p = single(doc, node)
    src = p['attributes']['POSITION']
    before = values(doc, data, src)
    origin = np.asarray(origin)
    projected_ring = (np.asarray(perimeter) - origin[list(axes[:2])])/1000
    positions(doc, data, src)[:] = before[:, axes]
    try:
        holes(doc, data, p, [], cutouts=[projected_ring])
    finally:
        positions(doc, data, src)[:] = before
    index = p['attributes']['POSITION']
    xyz = values(doc, data, index)[:, np.argsort(axes)]
    positions(doc, data, index)[:] = xyz
    doc['accessors'][index].update(min=xyz.min(0).tolist(), max=xyz.max(0).tolist())


def pose_offset(node, parent_mm=(0,0,0)):
    return np.asarray(node.get('translation', (0,0,0)))*1000 + parent_mm


def recover_flat_sheet(doc, data, primitive, xyz, rim):
    # Moving an internal contour can fold a diagonal left by the previous tessellation.
    # Reuse the indexed face vertices on both sheets, keeping both fillet boundaries intact.
    from scipy.spatial import Delaunay

    triangles = values(doc, data, primitive['indices']).reshape(-1,3)
    retain = np.ones(len(triangles),dtype=bool)
    faces = []
    for side,wall in [(-1,xyz[:,0].min()),(1,xyz[:,0].max())]:
        flat = (abs(xyz[triangles,0]-wall)<1e-5).all(axis=1)
        retain[flat] = False
        ids = np.unique(triangles[flat])
        yz, first = np.unique(xyz[ids,1:],axis=0,return_index=True)
        ids = ids[first]
        patch = ids[Delaunay(yz).simplices]
        patch = patch[~rim[patch].all(axis=1)]
        if len(patch) != flat.sum():
            raise ValueError('Side panel no longer has the original inner and outer perimeter')
        faces.append(patch if side > 0 else patch[:,::-1])
    primitive['indices'] = accessor(doc,data,np.vstack([triangles[retain], *faces]).ravel(),True)


def vent_profile_edit(doc, data, node, side, backing=False):
    p = single(doc, node)
    origin = pose_offset(node)
    xyz = values(doc, data, p['attributes']['POSITION'])*1000 + origin
    mask = np.ones(len(xyz), dtype=bool) if backing else (
        (xyz[:,1] > -92) & (xyz[:,1] < -40) & (xyz[:,2] > -105) & (xyz[:,2] < -4))
    if not mask.any() or (not backing and mask.all()):
        raise ValueError('Could not isolate the existing side aperture')
    sy, sz = 57.4/45.2, 101.8/91.0
    xyz[mask,1] = VENT_Y + (xyz[mask,1]+66.0)*sy
    xyz[mask,2] = VENT_Z + (xyz[mask,2]+52.21)*sz
    if backing:
        xyz[:,0] -= side*3.45
    else:
        recover_flat_sheet(doc,data,p,xyz,mask)
    p['attributes']['POSITION'] = accessor(doc, data, (xyz-origin)/1000)
    normals = values(doc, data, p['attributes']['NORMAL'])
    normals[mask] /= (1, sy, sz)
    normals[mask] /= np.linalg.norm(normals[mask], axis=1, keepdims=True)
    p['attributes']['NORMAL'] = accessor(doc, data, normals)


def rounded8(u, v, width, height, radius):
    x0,x1 = u-width/2,u+width/2
    y0,y1 = v-height/2,v+height/2
    r = radius
    return [(x1-r,y1),(x0+r,y1),(x0,y1-r),(x0,y0+r),
            (x0+r,y0),(x1-r,y0),(x1,y0+r),(x1,y1-r)]


def band(faces, frame, outer, height, inner, depth):
    for i in range(len(outer)):
        j = (i+1) % len(outer)
        faces.polygon([frame.point(*outer[i], height)/1000, frame.point(*outer[j], height)/1000,
                       frame.point(*inner[j], depth)/1000, frame.point(*inner[i], depth)/1000])


def plate(faces, frame, outline, height):
    faces.polygon([frame.point(*p, height)/1000 for p in outline])


def grille(doc, data, node, side, material):
    # 15 columns running fore–aft, eight tiers. Front skin and dark return share a single draw.
    edge_x = 129.87 if side > 0 else -42.13
    frame = Frame(np.array((edge_x,VENT_Y,VENT_Z))-pose_offset(node), (0,0,-side), (0,1,0))
    shell = Faces()
    outer = rounded8(0,0,101.65,57.25,3.15)
    front = rounded8(0,0,100.90,56.50,2.8)
    rim = rounded8(0,0,93.0,49.6,0)
    band(shell,frame,outer,-1.80,outer,-.34)
    band(shell,frame,outer,-.34,front,-.03)
    band(shell,frame,front,-.03,rim,-.10)
    for col in range(15):
        for row in range(8):
            u,v = (col-7)*6.2,(row-3.5)*6.2
            tile = rounded8(u,v,6.2,6.2,0)
            mouth = rounded8(u,v,4.52,4.52,.36)
            throat = rounded8(u,v,4.38,4.38,.32)
            band(shell,frame,tile,-.10,mouth,-.10)
            band(shell,frame,mouth,-.10,throat,-1.83)
    doc['meshes'][node['mesh']]['primitives'] = [shell.emit(doc, data, material)]


def cut_lid(doc, data, named, dark, silver):
    # A fixed central shroud fits between the moving rear cheeks. The slot must clear the
    # lift stroke beyond the 90-degree open position as well as ordinary lid opening.
    pivot = pose_offset(named['HEATED_LID_HINGE'])
    front = -166.5
    width = 124.0
    outline = rect(REAR_CENTER, (front-300)/2, width, front+300, 4.0)
    for name in ('LID_CAP_MESH','LID_INNER_PLATEN_MESH','LID_BACK_BRIDGE_MESH'):
        node = named[name]
        project_cut(doc, data, node, pose_offset(node,pivot), (0,2,1), outline)
    # Original trim node keeps its transform and animation ancestry. Its new cross-section
    # dresses the notch, so that the exposed cut edge remains solid when seen with the lid up.
    accent = named['LID_REAR_ACCENT_MESH']
    origin = pose_offset(accent,pivot)
    left,right = REAR_CENTER-width/2,REAR_CENTER+width/2
    edge = [(left,-231.75), (left,front-4)]
    for angle in (135,90):
        a=angle*pi/180
        edge.append((left+4+4*cos(a),front-4+4*sin(a)))
    edge.append((right-4,front))
    for angle in (45,0):
        a=angle*pi/180
        edge.append((right-4+4*cos(a),front-4+4*sin(a)))
    edge.append((right,-231.75))
    dark_face, silver_lip = Faces(),Faces()
    def wall(mesh, a, b, lo, hi):
        pts = [(a[0],lo,a[1]),(a[0],hi,a[1]),(b[0],hi,b[1]),(b[0],lo,b[1])]
        mesh.polygon((np.asarray(pts)-origin)/1000)
    for a,b in zip(edge,edge[1:]):
        wall(dark_face,a,b,31.0,53.34)
        wall(silver_lip,a,b,53.34,54.0)
    for x,z0,z1 in [(left,-231.75,-229.0),(right,-229.0,-231.75)]:
        wall(dark_face,(x,z0),(x,z1),14.8,31.0)
    doc['meshes'][accent['mesh']]['primitives'] = [dark_face.emit(doc,data,dark),silver_lip.emit(doc,data,silver)]
    # Photo 09 puts the slide about 11 mm farther toward the front than the R12.4 casting.
    # Its height and its motion parent retain the published closed-height datum.
    slide = single(doc,named['LID_COMPRESSION_SLIDE_MESH'])
    xyz = values(doc,data,slide['attributes']['POSITION'])
    xyz[:,2] += .011
    slide['attributes']['POSITION'] = accessor(doc,data,xyz)


def rear_guard(doc, data, parent, dark, silver, print_id):
    frame = Frame((REAR_CENTER,0,-215.9), (1,0,0),(0,0,-1))
    body,trim = Faces(),Faces()
    outside = rect(0,0,116.8,52,2.6)
    inset = rect(0,0,110.8,46.0,1.3)
    top = rect(0,0,110.2,45.4,1.05)
    # Front and narrow side returns form the satin-silver U. The exit-side wall is black.
    for i in range(len(outside)):
        j = (i+1)%len(outside)
        a,b = outside[i],outside[j]
        skin = body if min(a[1],b[1]) > 24.5 else trim
        skin.polygon([frame.point(*a,10.96)/1000,frame.point(*b,10.96)/1000,
                      frame.point(*b,54.62)/1000,frame.point(*a,54.62)/1000])
        skin.polygon([frame.point(*a,54.62)/1000,frame.point(*b,54.62)/1000,
                      frame.point(*inset[j],54.62)/1000,frame.point(*inset[i],54.62)/1000])
    band(body,frame,inset,54.62,top,55.08)
    plate(body,frame,top,55.08)
    # Two dark raised heads with central recesses are visible from the outlet. The drive
    # profile is indistinct in photo 07; keep the recess round until a close-up resolves it.
    heads = Faces()
    back = Frame((REAR_CENTER,48.6,-241.9),(-1,0,0),(0,1,0))
    for x in [-52.6,52.6]:
        base = circ(x,0,2.95,24)
        neck = circ(x,0,2.65,24)
        inner = circ(x,0,1.05,24)
        floor = circ(x,0,.82,24)
        band(heads,back,base,.02,neck,.63)
        band(heads,back,neck,.63,inner,.77)
        band(heads,back,inner,.77,floor,.10)
        plate(heads,back,floor,.10)
    finish = mat(doc,'R125_TC_DARK_FASTENER',(.028,.030,.032),.63,.40)
    child(doc,parent,'R125_TC_FIXED_REAR_GUARD',[body.emit(doc,data,dark),trim.emit(doc,data,silver),
                                                heads.emit(doc,data,finish)])
    child(doc,parent,'R125_TC_REAR_WARNINGS',[
        decal(doc,data,print_id,REAR_CENTER,55.115,-215.9,23.0,20.2,artwork.PINCH,rear=True),
        decal(doc,data,print_id,REAR_CENTER,11.0,-181.8,12.4,10.9,artwork.HOT,rear=True)])


def seal_pin_heads(doc,data,named):
    pivot = pose_offset(named['HEATED_LID_HINGE'])
    steel = mat(doc,'R125_TC_SEAL_PIN_STEEL',(.56,.55,.52),.90,.31)
    for index in (1,2):
        pin = named[f'LID_TRIM_PIN_{index:02d}_MESH']
        origin = pose_offset(pin,pivot)
        # The earlier pins end inside the platen. Finish their exposed ends at the seal trim,
        # inheriting each existing pin's independent pre-opening retraction channel.
        frame = Frame((0,16.55-origin[1],0),(1,0,0),(0,0,1))
        head = Faces()
        outer, lip, crown = circ(0,0,2.05,28),circ(0,0,1.92,28),circ(0,0,1.30,28)
        band(head,frame,outer,0,lip,.52)
        band(head,frame,lip,.52,crown,.84)
        plate(head,frame,crown,.84)
        child(doc,pin,f'R125_TC_EXPOSED_SEAL_PIN_{index}',[head.emit(doc,data,steel)])


def patch_cycler(doc, data, named, print_id):
    case = single(doc,named['CASE_LEFT_PANEL_MESH'])['material']
    black = single(doc,named['FRONT_FASCIA_MESH'])['material']
    trim_silver = coating(doc,'silver')  # new surfaces have no UVs
    trim_black = coating(doc,'black')
    grille_mat = mat(doc,'R125_TC_INTAKE_GRAPHITE',(.023,.023,.024),.06,.55)
    duct_mat = mat(doc,'R125_TC_EXHAUST_MATTE',(.014,.0145,.015),.02,.70)
    void = mat(doc,'R125_TC_INTAKE_SHADOW',(.006,.0065,.007),0,.72)
    lens = mat(doc,'R125_TC_BUTTON_LIGHT_GUIDE',(.38,.39,.38),.04,.39)
    for name in ('LID_CAP_MESH','LID_LEFT_SKIRT_MESH','LID_RIGHT_SKIRT_MESH','LID_COMPRESSION_SLIDE_MESH'):
        single(doc,named[name])['material'] = case
    for name in ('LID_FRONT_CHIN_MESH','CHAMBER_SURROUND_MESH'):
        single(doc,named[name])['material'] = black
    single(doc,named['CADDY_REAR_EXHAUST_DUCT_MESH'])['material'] = duct_mat
    # The R124 duct vertex and normal streams contain the STEP rear-brace clearance correction.
    core = named['CASE_CORE_MESH']
    project_cut(doc,data,core,pose_offset(core),(2,1,0),rect(VENT_Z,VENT_Y,97.5,53.8,1.9))
    for prefix,side in [('LEFT',-1),('RIGHT',1)]:
        vent_profile_edit(doc,data,named['CASE_'+prefix+'_PANEL_MESH'],side)
        back = named[prefix+'_INTAKE_RECESS_MESH']
        vent_profile_edit(doc,data,back,side,backing=True)
        single(doc,back)['material'] = void
        grille(doc,data,named[prefix+'_INTAKE_GRID_MESH'],side,grille_mat)
    cut_lid(doc,data,named,trim_black,trim_silver)
    seal_pin_heads(doc,data,named)
    rear_guard(doc,data,named['MODULE_BODY'],trim_black,trim_silver,print_id)
    # The circular control is distinct from the elongated, runtime-controlled LED strip.
    bezel = named['LID_BUTTON_BEZEL_MESH']
    single(doc,bezel)['material'] = grille_mat
    control = Faces()
    frame = Frame((114.27,11.31,-17.61),(1,0,0),(0,0,-1))
    band(control,frame,circ(0,0,4.95,40),0,circ(0,0,4.55,40),-.03)
    child(doc,named['MODULE_BODY'],'R125_TC_BUTTON_ANNULUS',[control.emit(doc,data,lens)])


def patch_magnet(doc,data,named,print_id):
    # All 96 rings instance one indexed CAD mesh. Use a single draw per original ring,
    # sampling a three-texel roughness strip on the outer wall, lapped top and inside wall.
    node = named['MAGNET_A1_MESH']
    p = single(doc,node)
    xyz = values(doc,data,p['attributes']['POSITION'])
    normal = values(doc,data,p['attributes']['NORMAL'])
    wall = np.sum(xyz[:,(0,2)]*normal[:,(0,2)],axis=1)
    region = np.where(abs(normal[:,1])>.63,1,np.where(wall < 0,2,0))
    uv = np.column_stack(((region+.5)/3, np.full(len(region),.5)))
    p['attributes']['TEXCOORD_1'] = accessor(doc,data,uv)
    raw = BytesIO()
    rgb = np.array([[(255,83,246),(255,103,246),(255,119,246)]],dtype='uint8')
    Image.fromarray(rgb).save(raw,format='PNG')
    tex = texture(doc,data,'R125_MAGNET_CROWN_ROUGHNESS',raw.getvalue(),nearest=True)
    source = doc['materials'][p['material']]
    finish = {'name':'R125_MAGNET_FINISHED_RING', 'normalTexture':{**source['normalTexture']},
              'pbrMetallicRoughness':{'baseColorFactor':[.55,.525,.48,1],'metallicFactor':1,
                                      'roughnessFactor':1,'metallicRoughnessTexture':{'index':tex,'texCoord':1}}}
    p['material'] = material_index(doc,finish)
    # The molded/printed product legend already spells “Magnetic Block”. Use the mark beside it.
    child(doc,named['PRINTED_LEGEND'],'R125_MAGNET_PRODUCT_MARK',[
        decal(doc,data,print_id,50.25,30.835,-.02,4.35,4.35,artwork.PALE_LOGO)])


def patch_calibration(doc,data,named,print_id):
    # Refill the source's abbreviated cut lettering with matching stock before printing the
    # two-line wording in the calibration drawing. Existing target wells and bezel stay in place.
    single(doc,named['ENGRAVED_LABEL'])['material'] = single(doc,named['PROBE_BODY_MESH'])['material']
    child(doc,named['CALIBRATION_BLOCK'],'R125_TC_CALIBRATION_IDENTIFICATION',[
        decal(doc,data,print_id,56.4,26.427,-8.3,48,9.95,artwork.CAL_TEXT),
        decal(doc,data,print_id,58.0,26.427,-68.3,8.6,8.6,artwork.DARK_LOGO)])


def apply(doc,binary,asset_id):
    if asset_id not in ASSETS:
        return doc,binary
    scene = doc['scenes'][doc.get('scene',0)]
    if scene.get('extras',{}).get(MARK):
        return doc,binary
    data = bytearray(binary[:doc['buffers'][0]['byteLength']])
    named = {n.get('name'):n for n in doc['nodes']}
    fn = {TC:patch_cycler,MAG:patch_magnet,CAL:patch_calibration}[asset_id]
    fn(doc,data,named,print_material(doc,data))
    scene.setdefault('extras',{})[MARK] = True
    doc['buffers'][0]['byteLength'] = len(data)
    return doc,bytes(data)
