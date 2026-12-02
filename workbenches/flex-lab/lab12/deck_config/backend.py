"""Extend only the staged workbench with transactional in-place deck replacements."""
from pathlib import Path
from shutil import copyfile


def prepare(stage):
    root = Path(stage)/'assembly'
    for name in ('deck.js','placement.js'):
        copyfile(Path(__file__).with_name(name), root/name)
    path = root/'assembly.js'
    s = path.read_text()
    if "import {createDeckConfig}" in s:
        return
    def edit(a,b):
        nonlocal s
        if s.count(a)!=1:
            raise ValueError('Unrecognized staged assembly near '+a[:100])
        s=s.replace(a,b,1)

    s="import {createDeckConfig} from './deck.js';\nimport {createPlacementInstaller} from './placement.js';\n"+s
    edit('let nextId=0,generation=0,disposed=false;', 'let generation=0,disposed=false;')
    edit('function slotFree(slot) {','function slotFree(slot,skip) {')
    edit('some(r=>!r.parentId && r.occupied.includes(slot))',
         'some(r=>r.id!==skip && !r.parentId && r.occupied.includes(slot))')
    edit('function resolveOption(assetId, targetId) {','function resolveOption(assetId, targetId, skip, scope) {')
    edit('const choices=options(assetId), exact=', 'const choices=options(assetId,skip,scope), exact=')
    edit('function options(assetId) {','function options(assetId,skip,scope) {')
    edit('if(f)for(const slot of f.at)', 'if(f && scope==null)for(const slot of f.at)')
    edit('.every(slotFree)', '.every(s=>slotFree(s,skip))')
    edit('const links=mounts.links[r.assetId]?.[assetId]||[];',
         'if(r.id===skip || (scope!==undefined && scope!==r.id))continue;\n      const links=mounts.links[r.assetId]?.[assetId]||[];')
    edit('if(exclusiveTaken(r.id,p))continue;', 'if(exclusiveTaken(r.id,p,skip))continue;')
    edit('filter(x=>x.parentId===r.id).map(x=>x.port)', 'filter(x=>x.id!==skip && x.parentId===r.id).map(x=>x.port)')
    edit('some(x=>x.parentId===r.id&&x.port===p.port)', 'some(x=>x.id!==skip && x.parentId===r.id&&x.port===p.port)')
    # The installer spans the old asynchronous load and synchronous attachment
    # stages. Its dependencies remain the release's own ports and scene objects.
    start=s.index('  async function mount(assetId,targetId) {')
    end=s.index('  function removeQuiet(id) {',start)
    previous=s[start:end]
    if 'mountAux(p)' not in previous or 'attachChild(hostRec' not in previous:
        raise ValueError('Staged mount no longer has the expected helper or anchor transaction')
    edit(previous, """  const install=createPlacementInstaller({THREE,host,records,cv,tile,component,mountAux,
    resolveOption,attachChild,addRecord,refresh,releaseAsset,generation:()=>generation,deck:()=>deck});
  const mount=(assetId,targetId)=>install(assetId,targetId);
""")
    edit('function removeQuiet(id) {','function removeQuiet(id,release=releaseAsset) {')
    edit('if(child.parentId===id)removeQuiet(child.id);','if(child.parentId===id)removeQuiet(child.id,release);')
    edit('else {r.object.removeFromParent();releaseAsset(r.object);}', 'else {r.object.removeFromParent();release(r.object);}')
    edit('const placed=await mount(row.assetId,target);idMap.set(row.id,placed.id);',
         """const safe=/^placed-[1-9]\\d*$/.test(row.id) && Number.isSafeInteger(Number(row.id.slice(7))) && !records.has(row.id);
        const placed=await install(row.assetId,target,null,safe?row.id:null);idMap.set(row.id,placed.id);""")
    edit('  return {options,mount,movePort,remove,list:',"""  const deck=createDeckConfig({mounts,records,occupiedBy,options,wellsOf,pretty,nameOf,install,removeQuiet,refresh,releaseAsset});
  return {...deck.api,options,mount,movePort,remove,list:""")
    path.write_text(s)
