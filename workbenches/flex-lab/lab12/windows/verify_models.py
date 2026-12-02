"""Check native shell geometry, material scoping and assembly membership against the previous release."""
import argparse
from collections import Counter
from pathlib import Path
import sys

import numpy as np

LAB=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(LAB))
from lab09.build import legacy_pack, validate_gltf
from lab10.enclosure.geometry import read
from lab12.windows.surface import TARGETS

ACCESS_COVER='R03/windows/flex_stacker_window_access_cover'
TOWER='R03/stacker/flex_stacker_gen1'
CONTENTS={'flat96','tip_holder','tips','deep96','head'}


def triangles(doc,data,mesh):
    faces=Counter()
    for p in mesh['primitives']:
        # Each tested shell reuses all original vertex streams, UVs and winding.
        attr=tuple(sorted(p['attributes'].items()))
        indices=read(doc,data,p['indices']).reshape(-1,3)
        faces.update((attr,tuple(t.tolist())) for t in indices)
    return faces


def verify(before,after):
    pack=legacy_pack()
    for asset,names in TARGETS.items():
        old,ob=pack.read_glb(before/(asset+'.glb'))
        new,nb=pack.read_glb(after/(asset+'.glb'))
        validate_gltf(new,nb)
        assert new['nodes']==old['nodes'] and new.get('animations')==old.get('animations'),asset
        scopes={n['mesh'] for n in new['nodes'] if n.get('name') in names}
        for i,(m0,m1) in enumerate(zip(old['meshes'],new['meshes'])):
            if i not in scopes:
                assert m0==m1,asset
                for p in m0['primitives']:
                    if 'material' in p:
                        k=p['material']
                        assert old['materials'][k]==new['materials'][k],asset
                continue
            assert triangles(old,ob,m0)==triangles(new,nb,m1),asset
            for p in m1['primitives']:
                mat=new['materials'][p['material']]
                assert mat['alphaMode']=='BLEND' and mat['doubleSided'] is False
                assert mat['extras']['flexViewPane'] is True
                assert 'KHR_materials_transmission' not in mat.get('extensions',{})
                alpha=mat['pbrMetallicRoughness']['baseColorFactor'][3]
                if mat['extras']['paneSurface']=='face': assert .065<=alpha<=.10
        if asset in ('R05/device/flex','room'):
            instances={n.get('extras',{}).get('fdt_instance_id') for n in new['nodes']}
            assert CONTENTS.issubset(instances)
        print(asset,len(scopes),'pane meshes',flush=True)
    for asset in (ACCESS_COVER,TOWER):
        assert (before/(asset+'.glb')).read_bytes()==(after/(asset+'.glb')).read_bytes()
        print(asset,'unchanged',flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('original',type=Path,help='Original R12 models directory')
    ap.add_argument('revised',type=Path,help='Revised R12 models directory')
    args=ap.parse_args()
    verify(args.original,args.revised)
