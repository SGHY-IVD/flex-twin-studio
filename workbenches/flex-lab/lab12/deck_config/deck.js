// Compatibility is evaluated by the mounted workbench's existing fixture and port rules.
// Only the instance under consideration is ignored while checking occupancy.
export function createDeckConfig({mounts, records, occupiedBy, options, wellsOf, pretty,
                                  nameOf, install, removeQuiet, refresh, releaseAsset}) {
  const slotIds = [...Object.keys(mounts.cutouts),
    ...new Set(Object.values(mounts.fixtures).flatMap(f=>f.at).filter(s=>!(s in mounts.cutouts)))];
  function requireRecord(id) {
    const record=records.get(id);
    if(!record)throw Error('所选部件已不在装配中');
    return record;
  }
  function descendants(id) {
    const result=[], pending=[id];
    for(let i=0;i<pending.length;i++) {
      for(const r of records.values())if(r.parentId===pending[i]) {
        result.push(r); pending.push(r.id);
      }
    }
    return result;
  }
  function summary(r) {
    return {id:r.id,assetId:r.assetId,label:r.label,slot:r.slot,parentId:r.parentId,port:r.port};
  }
  function impact(id) {
    const result={...summary(requireRecord(id)),children:descendants(id).map(summary)};
    result.token=JSON.stringify([result,...result.children].map(r=>[r.id,r.assetId,r.parentId,r.port]));
    return result;
  }
  function deckSlots() {
    return slotIds.map(id=>{
      const r=occupiedBy(id);
      return {id,label:nameOf(id),occupantId:r?.id||null,anchorSlot:r?.slot||id};
    });
  }
  function ports(id) {
    const parent=requireRecord(id), out=new Map();
    for(const rules of Object.values(mounts.links[parent.assetId]||{}))for(const rule of rules) {
      if(rule.wellAnchors) {
        for(const w of wellsOf(parent))out.set(w.name,{port:w.name,label:w.name,occupantId:null});
      } else if(!(parent.parentId && parent.assetId==='R03/stacker/flex_stacker_gen1' && rule.port==='work')) {
        if(!out.has(rule.port)||rule.label)out.set(rule.port,{port:rule.port,label:rule.label||rule.port,occupantId:null});
      }
    }
    for(const r of records.values())if(r.parentId===id && out.has(r.port))out.get(r.port).occupantId=r.id;
    return [...out.values()];
  }
  function candidates(slot,parent,port,old) {
    const ids=Object.keys(parent ? mounts.links[parent.assetId]||{} : mounts.fixtures);
    const out=[];
    for(const assetId of ids) {
      if(assetId===old?.assetId)continue;
      const option=options(assetId,old?.id,parent?.id||null).find(o=>
        parent ? o.parentId===parent.id && o.port===port : !o.parentId && o.slot===slot);
      if(option)out.push({assetId,label:pretty(assetId),targetId:option.id,slot:option.slot,
        replaceId:old?.id||null,anchorSlot:option.slot,occupied:[option.slot,...(option.policy.extraSlots||[])]});
    }
    return out;
  }
  function choicesFor({slot,parentId,port}) {
    if(parentId) {
      const parent=records.get(parentId);
      if(!parent)return [];
      const old=[...records.values()].find(r=>r.parentId===parentId && r.port===port);
      return candidates(parent.slot,parent,port,old);
    }
    if(!slotIds.includes(slot))return [];
    const old=occupiedBy(slot);
    return candidates(old?.slot||slot,null,null,old);
  }
  function replacementOptions(id) {
    const r=requireRecord(id);
    return choicesFor(r.parentId?{parentId:r.parentId,port:r.port}:{slot:r.slot});
  }
  function checked(id,confirmation) {
    const root=requireRecord(id), children=descendants(id);
    if(confirmation?.token!==undefined && confirmation.token!==impact(id).token)
      throw Error('部件或其子件已经改变，请重新核对');
    const ids=confirmation?.removeChildren??[];
    if(!Array.isArray(ids) || ids.length!==children.length || new Set(ids).size!==ids.length ||
       children.some(r=>!ids.includes(r.id)))throw Error('子件清单已经变化，请确认要一并取下的部件');
    return {root,children};
  }
  function validate(plan) {
    if(records.get(plan.root.id)!==plan.root)throw Error('安装期间原部件已改变');
    const children=descendants(plan.root.id);
    if(children.length!==plan.children.length || children.some(r=>!plan.children.includes(r)))
      throw Error('安装期间子件已改变，请重新确认');
  }
  // Preserve live Three.js objects and their exact parent/visibility until all
  // record, scene and observer changes have completed. Dispose only after commit.
  function exchange(plan,incoming,addRecord) {
    validate(plan);
    const before=new Map(records);
    const hierarchy=[plan.root,...plan.children].map(({object})=>
      ({object,parent:object.parent,index:object.parent?.children.indexOf(object),visible:object.visible}));
    const retired=[];
    try {
      removeQuiet(plan.root.id,o=>retired.push(o));
      if(incoming)addRecord(incoming);
      refresh();
    } catch(error) {
      if(incoming)incoming.object.removeFromParent();
      records.clear(); for(const [id,r] of before)records.set(id,r);
      for(const {object,parent,index,visible} of hierarchy.sort((a,b)=>a.index-b.index)) {
        object.visible=visible;
        if(parent && object.parent!==parent) {
          parent.add(object);parent.children.splice(parent.children.indexOf(object),1);
          parent.children.splice(index,0,object);
        }
      }
      try{refresh();}catch{ /* Preserve the original observer error. */ }
      throw error;
    }
    for(const o of retired) {
      try{releaseAsset(o);}catch(error){console.error('回收已卸下的部件失败',error);}
    }
  }
  function replace(id,assetId,confirmation) {
    const plan=checked(id,confirmation), r=plan.root;
    const target=replacementOptions(id).find(o=>o.assetId===assetId);
    if(!target)throw Error('替换件与当前安装位置不兼容或相邻槽位已占用');
    return install(assetId,target.targetId,plan);
  }
  function removeConfirmed(id,confirmation) {
    const plan=checked(id,confirmation);
    exchange(plan,null,null); return true;
  }
  return {api:{deckSlots,ports,choicesFor,replacementOptions,impact,replace,removeConfirmed},validate,exchange};
}
