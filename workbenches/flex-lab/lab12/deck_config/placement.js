// Normal mounting, restoring and replacing share the same loader, node placement
// and anchor resolution. The original occupants stay live while GLBs are in flight.
export function createPlacementInstaller({THREE,host,records,cv,tile,component,mountAux,
    resolveOption,attachChild,addRecord,refresh,releaseAsset,generation,deck}) {
  let nextId=0;
  function allocate(savedId) {
    if(!savedId)return 'placed-'+(++nextId);
    nextId=Math.max(nextId,Number(savedId.slice(7)));
    return savedId;
  }
  function release(object) {
    try{releaseAsset(object);}catch(error){console.error('回收部件资源失败',error);}
  }
  return async function install(assetId,targetId,plan=null,savedId=null) {
    const resolve=()=>resolveOption(assetId,targetId,plan?.root.id,plan ? plan.root.parentId : undefined);
    const selected=resolve();
    if(!selected)throw Error('此安装位置已被占用，或与所选组件不兼容');
    const policy=selected.policy, epoch=generation(), parent=records.get(selected.parentId);
    const requests=[assetId,...(policy.helpers||[])].map(component);
    const results=await Promise.allSettled([...requests,mountAux(policy)]);
    const parts=results.slice(0,-1).filter(x=>x.status==='fulfilled').map(x=>x.value);
    const failed=results.find(x=>x.status==='rejected');
    try {
      if(failed)throw failed.reason;
      if(plan)deck().validate(plan);
      if(generation()!==epoch || records.get(selected.parentId)!==parent || resolve()?.id!==selected.id)
        throw Error('安装期间位置已变化，请重新选择');
    } catch(error) {
      for(const part of parts)release(part.object);
      throw error;
    }

    const id=allocate(plan && !plan.root.builtin ? plan.root.id : savedId);
    const object=new THREE.Group();
    object.name='R07_MOUNT_'+id.slice(7);
    for(const part of parts)object.add(part.object);
    try {
      if(parent) {
        attachChild(parent,object,parts[0].object,policy);
      } else {
        if(policy.absolute)object.position.copy(cv(policy.absolute));
        else {
          const seat=tile(selected.slot);
          if(!seat)throw Error('甲板托板缺失 '+selected.slot);
          const world=seat.getWorldPosition(new THREE.Vector3());
          object.position.copy(host.worldToLocal(world)).add(cv(policy.offset||[0,0,0]));
        }
        host.add(object);
      }
      const record={id,assetId,slot:selected.slot,targetId:selected.id,parentId:selected.parentId,
        port:selected.port,policy,object,animationRoot:parts[0].object,clips:parts[0].clips,
        builtin:false,occupied:[selected.slot,...(policy.extraSlots||[])]};
      if(plan)deck().exchange(plan,record,addRecord);
      else {addRecord(record);refresh();}
      return record;
    } catch(error) {
      if(!plan && records.get(id)?.object===object)records.delete(id);
      object.removeFromParent();
      release(object);
      throw error;
    }
  };
}
