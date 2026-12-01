"""Build the R10 mechanism library from verified R09 exports and produce an isolated workbench."""
import argparse
import json
from pathlib import Path
import shutil
import sys
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np

HERE=Path(__file__).resolve().parent
LAB=HERE.parent
R09=LAB/'lab09'
sys.path[:0]=[str(LAB),str(HERE)]
from lab09.build import legacy_pack, read_json, run, sha, stage_renderer, triangles, validate_gltf, write_json


def rest_anchors(doc):
    """Existing interface datums must keep their rest transform even after mesh regrouping."""
    nodes=doc['nodes']
    parents={child:i for i,node in enumerate(nodes) for child in node.get('children',[])}
    cache={}
    def matrix(i):
        if i not in cache:
            n=nodes[i]
            if 'matrix' in n: local=np.array(n['matrix']).reshape(4,4).T
            else:
                x,y,z,w=n.get('rotation',[0,0,0,1])
                q=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                            [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                            [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
                local=np.eye(4);local[:3,:3]=q@np.diag(n.get('scale',[1,1,1]));local[:3,3]=n.get('translation',[0,0,0])
            cache[i]=matrix(parents[i])@local if i in parents else local
        return cache[i]
    return {i:(n.get('name',''),matrix(i)) for i,n in enumerate(nodes)
            if 'ANCHOR' in n.get('name','').upper() or n.get('extras',{}).get('fdt_role')=='anchor'}


def build_models(source,out,layers):
    pack=legacy_pack()
    base=read_json(source/'assets-r09.json')
    catalog=[]
    for entry in base['assets']:
        aid=entry['id'];src=source/entry['model']
        if sha(src.read_bytes())!=entry['sha256']:raise ValueError('Invalid R09 model '+aid)
        doc,binary=pack.read_glb(src)
        original=rest_anchors(doc)
        layers_used=[]
        for name,fn in layers:
            before=(sha(pack.compact(doc).encode()),sha(binary))
            doc,binary=fn(doc,binary,aid)
            if before!=(sha(pack.compact(doc).encode()),sha(binary)):layers_used.append(name)
        after=rest_anchors(doc)
        for i,(name,mat) in original.items():
            if i not in after or after[i][0]!=name or not np.allclose(mat,after[i][1],atol=2e-6,rtol=0):
                raise ValueError(f'R09 interface datum changed at rest: {aid}/{name}')
        validate_gltf(doc,binary)
        target=out/entry['model'];target.parent.mkdir(parents=True,exist_ok=True)
        data=pack.encode_glb(pack.compact(doc),binary) if layers_used else src.read_bytes()
        target.with_suffix('.new').write_bytes(data);target.with_suffix('.new').replace(target)
        roots=[{'root':'scene','spec':doc['scenes'][doc.get('scene',0)].get('extras',{}).get('fdt_module_motion')}]
        roots.extend({'root':n.get('name',''),'spec':n.get('extras',{}).get('fdt_module_motion')} for n in doc['nodes'])
        roots=[r for r in roots if r['spec']]
        clips=[a['name'] for a in doc.get('animations',[])]
        if len(set(clips))!=len(clips):raise ValueError('Duplicate clip name: '+aid)
        for r in roots:
            ids=set()
            for a in r['spec']['actions']:
                if a['id'] in ids or a.get('clip') and a['clip'] not in clips:raise ValueError((aid,a['id']))
                ids.add(a['id'])
        catalog.append({'id':aid,'title':entry['title'],'family':entry['family'],'model':entry['model'],
            'r09Sha256':entry['sha256'],'sha256':sha(data),'bytes':len(data),'layers':layers_used,
            'triangles':triangles(doc),'verifiedR09Datums':len(original),'clips':clips,'motionRoots':roots})
    result={'revision':'R10','r09ManifestSHA256':sha((source/'assets-r09.json').read_bytes()),'studioHDRSha256':sha((LAB/'lab08/pack/studio.hdr').read_bytes()),'assets':catalog}
    write_json(out/'assets-r10.json',result)
    print('Models',len(catalog),'updated',sum(bool(r['layers']) for r in catalog),'clips',sum(len(r['clips']) for r in catalog),flush=True)
    return result


def renderer(out,index):
    from lab09.immersive.prepare import prepare as walk
    from lab09.chamber.prepare import prepare as chamber
    from lab09.shadows.prepare import prepare as shadows
    from lab09.reference.prepare import prepare as reference
    from lab10.runtime.mounts import prepare as mounts
    from lab10.runtime.prepare import prepare as actions
    from lab10.lights.prepare import prepare as lights
    from lab10.runtime import stream
    stage=stage_renderer(out,[walk,chamber,shadows,reference])
    mounts(stage);actions(stage);lights(stage);stream.prepare(stage)
    catalog_path=stage/'pack/catalog.json'
    catalog=read_json(catalog_path); rows={r['id']:r for r in index['assets']}
    for entry in catalog:
        model=rows[entry['id']];entry['clips']=model['clips']
        spec=next((r['spec'] for r in model['motionRoots'] if r['root']=='scene'),None)
        if spec: entry['motion']={'initialState':spec['initialState'],'actions':[{'id':a['id'],'label':a['label'],'requires':a.get('requires',{})} for a in spec['actions']]}
    write_json(catalog_path,catalog)
    run(shutil.which('npm') or 'npm','ci','--no-audit','--no-fund',cwd=stage)
    fragment=stage/'pack/cache/assets.fragment';report=out/'pack-verification.json'
    run(sys.executable,stage/'pack/build.py','--published','--base',out/'models','--patched',stage/'patched/models','--fragment',fragment,'--report',report)
    photo=HERE/'review/scene.jpg'
    if not photo.exists(): photo=R09/'review/scene.jpg'
    run(sys.executable,stage/'ui/build.py','--pack',fragment,'--photo',photo)
    page=out/'Flex_Lab_R10.html';shutil.copyfile(stage/'output/Flex_Lab_R08.html',page)
    run(sys.executable,stage/'pack/verify.py','--fragment',page,'--report',report,'--models',out/'models')
    shutil.copyfile(stage/'pack/studio.hdr',out/'studio.hdr')
    external=stream.fragment(out,stage,index['assets'],read_json(report)['environmentHash'])
    run(sys.executable,stage/'ui/build.py','--pack',external,'--photo',photo)
    shutil.copyfile(stage/'output/Flex_Lab_R08.html',out/'Flex_Lab_R10_Stream.html')
    return page


def archive(out,index):
    with ZipFile(out/'Flex_Lab_R10_Offline.zip','w',ZIP_DEFLATED,compresslevel=6) as z:
        z.write(out/'Flex_Lab_R10.html','Flex_Lab_R10.html')
        z.write(LAB/'lab08/ui/THIRD_PARTY_LICENSES.txt','THIRD_PARTY_LICENSES.txt')
        z.write(HERE/'extract_models.py','extract_models.py')
        z.write(out/'assets-r10.json','assets-r10.json')
        z.write(out/'Flex_Lab_R10_Stream.html','Flex_Lab_R10_Stream.html')
        z.write(HERE/'README.md','README.md')
    with ZipFile(out/'Flex_Lab_R10_Assets.zip','w',ZIP_DEFLATED,compresslevel=6) as z:
        z.write(out/'assets-r10.json','assets-r10.json');z.write(HERE/'README.md','README.md')
        z.write(out/'Flex_Lab_R10_Stream.html','Flex_Lab_R10_Stream.html')
        z.write(LAB/'lab08/pack/studio.hdr','studio.hdr')
        z.write(LAB/'lab08/ui/THIRD_PARTY_LICENSES.txt','THIRD_PARTY_LICENSES.txt')
        for r in index['assets']:
            if sha((out/r['model']).read_bytes())!=r['sha256']:raise ValueError(r['id'])
            z.write(out/r['model'],r['model'])


def main():
    from lab10.modules.apply import apply as modules
    from lab10.tools.surface import apply as tools
    from lab10.enclosure.surface import apply as enclosure
    from lab10.lights.surface import apply as lights
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--out',type=Path,default=HERE/'out');ap.add_argument('--r09',type=Path,default=R09/'out')
    ap.add_argument('--models-only',action='store_true');ap.add_argument('--archives',action='store_true');ap.add_argument('--reuse-models',action='store_true',help='Rebuild the renderer from the current R10 manifest and GLBs')
    args=ap.parse_args();out=args.out.resolve();source=args.r09.resolve()
    if out in (source,LAB,LAB/'lab08',R09):raise ValueError('Select an independent R10 output directory')
    if not (source/'assets-r09.json').exists():run(sys.executable,R09/'build.py','--out',source,'--models-only')
    out.mkdir(parents=True,exist_ok=True)
    if args.reuse_models:index=read_json(out/'assets-r10.json')
    else:index=build_models(source,out,[('mechanisms',modules),('tools',tools),('enclosure',enclosure),('lights',lights)])
    if args.models_only:return
    renderer(out,index)
    if args.archives:archive(out,index)


if __name__=='__main__':main()
