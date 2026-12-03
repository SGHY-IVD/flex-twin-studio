"""Compact exported geometry, restore semantic slots and filter fine-grain LOD1 maps."""
from collections import defaultdict
from pathlib import Path
import io
import json
import re
import sys

import numpy as np
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'heater_shaker_master'/'Sources'))
from shaker_glb import read, write, compact_binary, values, remap,texture_refs


def finish(file,lod,asset_key='flex_bare_host', micro_maps=('anodized','molded','polymer','brush_normal','plastic_normal')):
    doc,buf=read(file)
    for m in doc['meshes']:
        slots=json.loads(m.get('extras',{}).pop('host_material_slots','{}'))
        for p in m['primitives']:
            mat=doc['materials'][p['material']]['name']
            name=re.sub(r'\.\d{3}$','',mat)
            if name in slots:p.setdefault('extras',{})['fdt_material_slot']=slots[name]
    # Compact a material family's actual UV sets to a contiguous glTF range.
    # The default and every optional paint variant use the same geometry.
    def texture_infos(obj):
        if isinstance(obj,dict):
            for key,v in obj.items():
                if key.endswith('Texture') and isinstance(v,dict) and 'index' in v:yield v
                elif key!='extras':yield from texture_infos(v)
        elif isinstance(obj,list):
            for v in obj:yield from texture_infos(v)
    parent=list(range(len(doc['materials'])))
    def root(i):
        while parent[i]!=i:i=parent[i]
        return i
    for mesh in doc['meshes']:
        for p in mesh['primitives']:
            for binding in p.get('extensions',{}).get('KHR_materials_variants',{}).get('mappings',[]):
                parent[root(binding['material'])]=root(p['material'])
    sets=defaultdict(set)
    def coord(info):
        return info.get('extensions',{}).get('KHR_texture_transform',{}).get('texCoord',info.get('texCoord',0))
    for i,mat in enumerate(doc['materials']):
        sets[root(i)].update(coord(t) for t in texture_infos(mat))
    for mesh in doc['meshes']:
        for p in mesh['primitives']:
            a=p['attributes'];uv={int(k[9:]):a.pop(k) for k in list(a) if k.startswith('TEXCOORD_')}
            for j,old in enumerate(sorted(sets[root(p['material'])])):
                a['TEXCOORD_'+str(j)]=uv[old]
    for i,mat in enumerate(doc['materials']):
        required=sorted(sets[root(i)])
        for t in texture_infos(mat):
            j=required.index(coord(t))
            t['texCoord']=j
            trans=t.get('extensions',{}).get('KHR_texture_transform',{})
            if 'texCoord' in trans:trans['texCoord']=j
    if lod:
        for image in doc['images']:
            name=image.get('name','').lower()
            if not any(s in name for s in micro_maps):continue
            old=doc['bufferViews'][image['bufferView']]
            start=old.get('byteOffset',0);im=Image.open(io.BytesIO(buf[start:start+old['byteLength']])).convert('RGB')
            if max(im.size)<=96:continue
            im.thumbnail(tuple(max(1,int(x/2)) for x in im.size),Image.Resampling.LANCZOS)
            if 'normal' in name or name == 'silver coating fine grain':
                n=np.asarray(im).astype(float)/127.5-1
                n/=np.maximum(np.linalg.norm(n,axis=2,keepdims=True),1e-8)
                im=Image.fromarray(np.uint8(np.clip((n+1)*127.5,0,255)))
            stream=io.BytesIO();im.save(stream,format='PNG',optimize=True)
            data=stream.getvalue();buf.extend(bytes(-len(buf)%4))
            image['bufferView']=len(doc['bufferViews']);image['mimeType']='image/png'
            doc['bufferViews'].append({'buffer':0,'byteOffset':len(buf),'byteLength':len(data)});buf.extend(data)
    doc['asset'].setdefault('extras',{}).update(assetKey=asset_key,lod=lod)
    write(file,*compact_binary(doc,buf))


if __name__=='__main__':
    for i in (0,1):finish(Path(sys.argv[1])/f'Flex_Bare_Host_LOD{i}.glb',i)
