import {createMotionPlayer} from './motion.js';
import {align,anchor,transferPreview} from './transfer.js';

export function bindMechanisms({world,studio,rows,owner,lookup,load,redraw,refresh,notice,relocate,getPreview,getSelection}) {
  const previewPayload=new WeakMap(), selectedActions=new WeakMap();
  const lights=()=>window.flexVisualLights;
  const knownKey=new Map([...lookup.keys()].map(id=>[id.split('/').at(-1),id]));
  function entity(record) {
    if (!record) return null;
    if (getPreview()===record.object || studio.getObjectById(record.object.id)) return 'preview';
    return owner(record.object)?.id || (record.assetId==='R05/device/flex'?'robot':null);
  }
  function scoped(object,id) {
    const rec=player.scope(object);
    return rec?.assetId===id ? rec : null;
  }
  function resolvePayload(rec,spec) {
    if (previewPayload.has(rec)) return {object:previewPayload.get(rec)};
    const parent=owner(rec.object);
    if (!parent) return null;
    const allowed=spec.assetIds || spec.allowedAssetIds || [spec.assetId];
    return rows().find(r=>r.parentId===parent.id && allowed.includes(r.assetId) && r.port === spec.sourcePort);
  }
  function transfer(rec,action) {
    const spec=action.transfer;
    const part=resolvePayload(rec,spec);
    if (!part) throw Error('请先将匹配的载具装入此模块的起始位置');
    const start=anchor(rec.object,spec.sourceAnchor), end=anchor(rec.object,spec.destinationAnchor);
    const mate=anchor(part.object,spec.payloadAnchor);
    if (part.id && rows().some(r=>r.parentId===part.parentId && r.port===spec.destinationPort && r.id!==part.id)) {
      throw Error('目标停靠位已被占用');
    }
    const transfer=transferPreview(part.object,mate,start,end,()=>{if(part.id)relocate(part.id,spec.destinationPort);});
    if(part.id)transfer.valid=()=>rows().some(r=>r.id===part.id && r.port===spec.sourcePort) &&
      !rows().some(r=>r.parentId===part.parentId && r.port===spec.destinationPort && r.id!==part.id);
    return transfer;
  }
  const player=createMotionPlayer({
    dirty:redraw,changed:refresh,resolveTransfer:transfer,
    identify:(object,id)=>knownKey.get(object.userData.fdt_visual_model_key) || id,
    permit:(record,action)=>lights()?.permitAction?.(entity(record),action.id),
    event:(record,action,phase)=>{
      if (phase==='finish') for (const [name,visible] of Object.entries(action.visibility||{})) {
        const node=anchor(record.object,name);
        if(node)node.visible=visible;
      }
      window.dispatchEvent(new CustomEvent('flex:motion-state',{detail:{
      entityId:entity(record),object:record.object,assetId:record.assetId,phase,actionId:action.id,state:{...record.state}}}));}
  });
  async function preparePreview(object) {
    const rec=player.scope(object);
    if (!rec) return;
    const action=rec.spec.actions.find(a=>a.transfer?.assetId && a.transfer.spawnPreview!==false &&
      player.available(rec,a));
    if (!action) return;
    const spec=action.transfer;
    const gl=await load(spec.assetId);
    const part=gl.scene, mate=anchor(part,spec.payloadAnchor),seat=anchor(object,spec.sourceAnchor);
    if (!mate || !seat) throw Error('独立灯盖与停靠锚点不匹配');
    object.add(part);align(part,mate,seat);previewPayload.set(rec,part);
  }
  function sync(record) {
    if (!record || player.busy(record) || previewPayload.has(record)) return;
    for (const a of record.spec.actions) {
      if (!a.transfer || !a.requires?.lid) continue;
      const part=resolvePayload(record,a.transfer);
      if(part) {record.state.lid=a.requires.lid;break;}
    }
  }
  function choices(record,assetId,entityId) {
    sync(record);
    const manifest=record?.spec || lookup.get(assetId)?.motion;
    const options=(manifest?.actions||[]).map(a=>({id:'action/'+a.id,label:a.label,
      enabled:record?player.available(record,a):Object.entries(a.requires||{}).every(([k,v])=>manifest.initialState?.[k]===v)}));
    for (const option of entityId ? lights()?.list(entityId)||[] : []) {
      options.push({id:'light/'+option.id,label:option.label,enabled:true});
    }
    return options;
  }
  function invoke(record,assetId,entityId,id) {
    if (id?.startsWith('light/')) {
      const result=lights()?.set(entityId,id.slice(6));
      if(result?.ok===false)throw Error(result.reason || '当前状态不可切换');
      refresh();redraw();return;
    }
    if (!record || !id?.startsWith('action/')) throw Error('请先检视或安装此部件');
    const speed=document.querySelector('#motionSpeed')?.checked ? .25 : 1;
    player.start(record,id.slice(7),speed);
  }
  function targetInfo(target) {
    const rec=target.motion || scoped(target.entry?.animationRoot || target.object,target.assetId);
    return {rec,entityId:target.entry?.id || (rec && entity(rec)) || (target.assetId==='R05/device/flex'?'robot':null)};
  }
  function selection(target) {
    const {rec,entityId}=targetInfo(target);
    const all=choices(rec,target.assetId,entityId).filter(o=>o.enabled);
    let idx=all.findIndex(o=>o.id===selectedActions.get(target.object));if(idx<0)idx=0;
    return {rec,entityId,all,idx};
  }
  function cycle(target) {
    if (!target || target.rig) return;
    const {all,idx}=selection(target);
    if (all.length) selectedActions.set(target.object,all[(idx+1)%all.length].id);
    redraw();
  }
  function caption(target) {
    if (!target || target.rig) return '';
    const {all,idx}=selection(target);
    return all.length?all[idx].label+(all.length>1?' · Q 切换':''):'';
  }
  function use(target) {
    if(!target || target.rig)return false;
    const {all,idx,rec,entityId}=selection(target);
    if(!all.length)return false;
    try{invoke(rec,target.assetId,entityId,all[idx].id);}catch(error){notice(error.message);}
    return true;
  }
  function controls() {
    const {assetId,object,entityId}=getSelection(),rec=object && scoped(object,assetId);
    return choices(rec,assetId,entityId);
  }
  async function runSelected(id,ensureSelection) {
    let sel=getSelection();
    if (!sel.object) {await ensureSelection(sel.assetId);sel=getSelection();}
    invoke(scoped(sel.object,sel.assetId),sel.assetId,sel.entityId,id);
  }
  function description() {
    const {object,assetId}=getSelection();
    const record=scoped(object,assetId);
    if(!record)return '';
    const terms={closed:'闭合',open:'打开',installed:'就位',removed:'已取下',on:'开启',off:'关闭',ambient:'常压',underVacuum:'负压',seat:'检测位',dock:'停靠位',idle:'待机',heating:'加热',cooling:'制冷',gripped:'已夹持',released:'松开',attached:'已装',detached:'未装',absent:'未装',present:'已装',empty:'空',down:'底位',up:'顶位'};
    const keys={latch:'夹轨',lid:'盖',lift:'升板',door:'门',pump:'泵',pressure:'压力',vent:'通气阀',power:'电源',cover:'维护盖',temperature:'温控',thermal:'温控',jaws:'夹爪',tips:'枪头',jaw:'夹爪',h14:'H14',prefilter:'预滤网'};
    return Object.entries(record.state).map(([k,v])=>(keys[k]||k)+' '+(terms[v]||v)).join('　');
  }
  return {player,preparePreview,choices,controls,runSelected,cycle,caption,use,description};

}
