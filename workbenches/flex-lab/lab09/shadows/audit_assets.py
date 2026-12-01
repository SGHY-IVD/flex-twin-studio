"""Inventory glTF AO, vertex colours and colour texture provenance, plus room bake receivers."""
import argparse
import collections
import json
from pathlib import Path
import struct


def document(path):
    with path.open('rb') as f:
        magic,version,_,size,kind=struct.unpack('<4sIII4s',f.read(20))
        if (magic,version,kind)!=(b'glTF',2,b'JSON'):
            raise ValueError(path)
        return json.loads(f.read(size))


def audit(models,lab):
    total=collections.Counter()
    ao=collections.Counter()
    images=collections.Counter()
    room={}
    for path in sorted(models.rglob('*.glb')):
        d=document(path); materials=d.get('materials',[])
        base_names=set(); ao_names=set(); vertex=0; nonwhite=0
        for m in materials:
            pbr=m.get('pbrMetallicRoughness',{})
            texture=pbr.get('baseColorTexture')
            if texture:
                source=d['textures'][texture['index']]['source']
                base_names.add(d['images'][source].get('name','unnamed'))
            if 'occlusionTexture' in m:
                source=d['textures'][m['occlusionTexture']['index']]['source']
                ao_names.add(d['images'][source].get('name','unnamed'))
        for mesh in d.get('meshes',[]):
            for prim in mesh.get('primitives',[]):
                if 'COLOR_0' not in prim['attributes']: continue
                vertex+=1
                acc=d['accessors'][prim['attributes']['COLOR_0']]
                nonwhite+=int(acc.get('min')!=acc.get('max'))
        total.update({'models':1,'withBaseColorTextures':bool(base_names),'withOcclusionTexture':bool(ao_names),
            'withVertexColors':bool(vertex),'vertexColorPrimitives':vertex,'withVariableVertexColorBounds':bool(nonwhite)})
        ao.update(ao_names);images.update(base_names)
        if path.name=='room.glb':room={'vertexColorPrimitives':vertex,'baseColorTextureNames':sorted(base_names),'occlusionTextureNames':sorted(ao_names)}
    baked=lab/'lighting/baked'
    surfaces=json.loads((baked/'surfaces.json').read_text())
    contact=json.loads((baked/'contact.json').read_text())
    return {'assetSummary':dict(total),'modelsByOcclusionImageName':dict(sorted(ao.items())),
        'roomGlb':room,'fixedAtlasInstances':dict(sorted(collections.Counter(x['instance'] for x in surfaces['objects']).items())),
        'benchContact':{k:contact[k] for k in ['root','occluder','receiver','triangles','radius','samplesPerTexel']},
        'note':'Counts inspect GLB channels and image identities. Pixel content of arbitrary photographic decals cannot be classified from these fields alone.'}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('models',type=Path);p.add_argument('lab',type=Path);p.add_argument('output',type=Path)
    args=p.parse_args();args.output.write_text(json.dumps(audit(args.models,args.lab),indent=2,ensure_ascii=False)+'\n')
