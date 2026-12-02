"""Portable view panes for the Flex enclosure. Use core glTF alpha blending."""
from copy import deepcopy

import numpy as np

from lab10.enclosure.geometry import accessor, read


FRONT = {'FRONT_DOOR_CLEAR_PC_UPPER', 'FRONT_DOOR_CLEAR_PC_LOWER'}
ORDINARY = FRONT | {'WINDOW_L_UPPER','WINDOW_L_LOWER','WINDOW_R_UPPER',
                    'WINDOW_R_LOWER','TOP_TRANSPARENT_ACCESS_PANEL'}
STACKER = 'R03/windows/flex_stacker_right_lower_window'
CHUTE = 'R03/chute/flex_waste_chute_front_half_panel'
TARGETS = {
    'R03/robot/flex_robot_base_deck_rim_r02':FRONT,
    'R05/device/flex':ORDINARY,
    'room':ORDINARY,
    STACKER:{'POLYCARBONATE_OUTER_PANE_MESH','POLYCARBONATE_INSET_MESH'},
    CHUTE:{'REPLACEMENT_POLYCARBONATE_LEAF_MESH'}
}
PROFILES = {
    'face':('MAT_FLEX_VIEW_PC_R12', [.83,.90,.92,.078],.13),
    'edge':('MAT_FLEX_VIEW_PC_EDGE_R12', [.54,.64,.67,.23],.20),
    'laminate':('MAT_FLEX_VIEW_PC_INSET_R12', [.76,.84,.86,.017],.14)
}


def material(profile):
    name,rgba,roughness=PROFILES[profile]
    return {'name':name,'alphaMode':'BLEND','doubleSided':False,
            'extras':{'flexViewPane':True,'material_key':'flex_view_polycarbonate',
                      'paneSurface':profile},
            'pbrMetallicRoughness':{'baseColorFactor':list(rgba),'metallicFactor':0,
                                    'roughnessFactor':roughness}}


def apply(doc,binary,asset_id):
    expected=TARGETS.get(asset_id)
    if not expected:return doc,binary
    targets={n['name']:n['mesh'] for n in doc['nodes']
             if n.get('name') in expected and 'mesh' in n}
    if targets.keys()!=expected:
        raise ValueError('Enclosure panes missing from '+asset_id+': '+str(expected-targets.keys()))
    meshes=doc['meshes']
    mats=doc['materials']
    if all(mats[p['material']].get('extras',{}).get('flexViewPane')
           for index in targets.values() for p in meshes[index]['primitives']):
        return doc,binary
    # Reuse exclusively owned material slots. A shared screen or coated metal
    # slot can also serve a screw/hinge and must survive unchanged.
    unrelated={p['material'] for i,m in enumerate(meshes) if i not in targets.values()
               for p in m['primitives'] if 'material' in p}
    source_slots={p['material'] for i in targets.values() for p in meshes[i]['primitives']}
    reusable=sorted(source_slots-unrelated)
    ids={}
    def finish(profile):
        if profile not in ids:
            if reusable:
                i=reusable.pop(0)
                mats[i]=material(profile)
            else:
                i=len(mats)
                mats.append(material(profile))
            ids[profile]=i
        return ids[profile]

    data=bytearray(binary)
    for name,index in targets.items():
        output=[]
        for p in meshes[index]['primitives']:
            points=read(doc,data,p['attributes']['POSITION'])
            triangles=read(doc,data,p['indices']).reshape(-1,3)
            tri=points[triangles].astype(float)
            # The source is a closed CAD sheet with opposing, outward-facing
            # broad sides. Only the entering side draws at each viewing angle.
            axis=np.argmin(points.max(0)-points.min(0))
            normal=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
            area=np.linalg.norm(normal,axis=1)
            broad=abs(normal[:,axis])>.95*area
            face='laminate' if name=='POLYCARBONATE_INSET_MESH' else 'face'
            for mask,profile in ((broad,face),(~broad,'edge')):
                if not np.any(mask):continue
                part=deepcopy(p)
                part['material']=finish(profile)
                if not np.all(mask):
                    part['indices']=accessor(doc,data,triangles[mask].ravel(),indices=True)
                output.append(part)
        meshes[index]['primitives']=output
    doc['buffers'][0]['byteLength']=len(data)
    return doc,bytes(data)
