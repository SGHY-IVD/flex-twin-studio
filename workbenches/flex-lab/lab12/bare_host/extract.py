"""One-time migration from the registered R12.5 complete Flex device GLB."""
import argparse
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'heater_shaker_master'/'Sources'))
from shaker_glb import read, write, remap, compact_binary, texture_refs, locate, descendants


def migrate(src, dst):
    doc, buf = read(src)
    nodes = doc['nodes']
    root = locate(doc,'FLEX_LAB_DEVICE')
    roots = ['JUNE_BODY_AND_GANTRY','ENCLOSURE_CLEAR_PARTS','FRAME_ANCHORS']
    keep = {root}
    for name in roots:
        keep.update(descendants(doc,locate(doc,name)))
    keep.remove(locate(doc,'R124_A1_EXPANSION_COVER'))
    ids = {i:j for j,i in enumerate(sorted(keep))}
    doc['nodes'] = [nodes[i] for i in sorted(keep)]
    for n in doc['nodes']:
        if 'children' in n:
            n['children'] = [ids[c] for c in n['children'] if c in ids]
    doc['scenes']=[{'name':'Flex bare host','nodes':[ids[root]]}]
    doc['scene']=0
    nodes[root]['extras'].update(fdt_visual_model_key='flex_bare_host',fdt_visual_model_version=1)
    doc['animations']=[a for a in doc['animations'] if a['name'].startswith('R12_Front_Door_')]
    for a in doc['animations']:
        for ch in a['channels']:
            t=ch['target'];t['node']=ids[t['node']]
    remap(doc,'meshes',((n,'mesh') for n in doc['nodes'] if 'mesh' in n))
    ref=[]
    for m in doc['meshes']:
        for p in m['primitives']:
            ref.append((p,'material'))
            for variant in p.get('extensions',{}).get('KHR_materials_variants',{}).get('mappings',[]):
                ref.append((variant,'material'))
    remap(doc,'materials',ref)
    remap(doc,'textures',texture_refs(doc['materials']))
    remap(doc,'images',((t,'source') for t in doc['textures']))
    remap(doc,'samplers',((t,'sampler') for t in doc['textures'] if 'sampler' in t))
    write(dst,*compact_binary(doc,buf))

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('original',type=Path);cli.add_argument('out',type=Path)
    args=cli.parse_args();migrate(args.original,args.out)
