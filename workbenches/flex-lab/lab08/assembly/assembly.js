import mounts from './mounts.json';

const labels = mounts.labels;
const AREA_TITLES = { TOP: '机身顶部', HEAD: '96 通道共用挂座' };
const WINDOW = 'R03/windows/flex_stacker_right_lower_window';
const COVER = 'R03/windows/flex_stacker_window_access_cover';
const HALF = 'R03/chute/flex_waste_chute_front_half_panel';
const RACK_HOLDER = 'R04/tips/opentrons_flex_96_tiprack_adapter';
const builtins = [
  ['tip_holder',RACK_HOLDER,'D1'],
  ['tips','R04/tips/opentrons_flex_96_tiprack_1000ul','D1','tip_holder'],
  ['deep96','R04/core/nest_96_wellplate_2ml_deep','D2'],
  ['flat96','R04/core/nest_96_wellplate_200ul_flat','C2'],
  ['head','R04/pipette/flex_96channel_1000','HEAD'],
];
export function createAssembly({THREE,room,loadAsset,onChange=()=>{},releaseAsset=()=>{}}) {
  const host = room.getObjectByProperty('name','FLEX_LAB_DEVICE');
  if (!host) throw new Error('场景中缺少 Flex 装配根节点');
  if (host.userData.r07ServiceShiftMm === undefined) {
    // Section of the D3 outlet at bench-slab heights is Y −253…−131 mm.
    // This fixed lab installation leaves ~11 mm clearance to the bench front.
    host.position.z += .085;
    host.userData.r07ServiceShiftMm = 85;
  }
  const original = new Map();
  host.traverse(o=>{
    const key=o.userData.fdt_instance_id;
    if (key) original.set(key,o);
  });
  const records = new Map(), extra = new Map(), auxPromises = new Map();
  const baselineVisible = new Map();
  let nextId=0,generation=0,disposed=false;
  const cv=(values)=>new THREE.Vector3(values[0]/1000,values[2]/1000,-values[1]/1000);
  const pretty=id=>labels[id]||id.split('/').pop();
  const nameOf=slot=>AREA_TITLES[slot]||slot;
  const tile=slot=>original.get('tile_'+(Number(slot[1])-1)+'_'+'DCBA'.indexOf(slot[0]));
  function lookup(id) {
    let found=null;
    host.traverse(o=>{if (!found && (o.name===id||o.userData.fdt_source_node_name===id)) found=o;});
    return found;
  }
  const originalPanels = {
    sideWindow:lookup('WINDOW_R_LOWER'),
    frontHalf:lookup('FRONT_DOOR_CLEAR_PC_LOWER'),
    topWindow:lookup('TOP_TRANSPARENT_ACCESS_PANEL'),
  };
  const remember = o => { if (o&&!baselineVisible.has(o)) baselineVisible.set(o,o.visible); return o; };
  Object.keys(mounts.cutouts).forEach(s=>remember(tile(s)));
  Object.values(originalPanels).forEach(remember);
  function addRecord(r) {
    records.set(r.id,r);
    r.object.userData.r07MountId=r.id;
    r.label=pretty(r.assetId);
    return r;
  }
  function activateBuiltin(key,assetId,slot,parentKey=null) {
    const object=original.get(key);
    if(!object) return;
    remember(object);
    object.visible=baselineVisible.get(object);
    addRecord({id:'existing-'+key,assetId,slot,targetId:parentKey?'@existing-'+parentKey:slot,
      parentId:parentKey?'existing-'+parentKey:null,port:'work',object,animationRoot:object,
      builtin:true,clips:[],policy:{},occupied:[slot],label:pretty(assetId)});
  }
  for(const b of builtins) activateBuiltin(...b);
  function refresh() {
    if(disposed)return;
    for(const [o,wasVisible] of baselineVisible) {
      // Built-in contents are managed by their individual records.
      if(!o.userData.r07MountId) o.visible=wasVisible;
    }
    const usedSides=new Set();
    let front=false;
    for(const r of records.values()) {
      const p=r.policy;
      if (p.replace) {
        for(const slot of [r.slot,...(p.hideExtraTiles||[])]) { const t=tile(slot); if(t)t.visible=false; }
      }
      if(p.topWindow && originalPanels.topWindow) originalPanels.topWindow.visible=false;
      if(p.sideWindow) usedSides.add(r.slot[0]);
      if(p.frontHalf) front=true;
    }
    if(originalPanels.sideWindow && usedSides.size) originalPanels.sideWindow.visible=false;
    if(originalPanels.frontHalf && front) originalPanels.frontHalf.visible=false;
    for(const [key,o] of extra) {
      if(key==='front') o.visible=front;
      else if(key==='side') o.visible=!!usedSides.size;
      else o.visible=!!usedSides.size&&!usedSides.has(key);
    }
    onChange();
  }
  function slotFree(slot) {
    return ![...records.values()].some(r=>!r.parentId && r.occupied.includes(slot));
  }
  const occupiedBy=(slot)=>[...records.values()].find(r=>!r.parentId && r.occupied.includes(slot));
  function wellsOf(r) {
    if(!r.wells) {
      r.wells=[];
      r.object.traverse(o=>{
        const match=(o.userData.fdt_source_node_name||o.name).match(/^WELL_([A-H](?:[1-9]|1[0-2]))_TOP_ANCHOR$/);
        if(!match)return;
        const coords=String(o.userData.fdt_position_mm).split(',').map(Number);
        if(coords.length===3&&coords.every(Number.isFinite))r.wells.push({name:match[1],coords});
      });
      r.wells.sort((a,b)=>a.name.localeCompare(b.name,'en',{numeric:true}));
    }
    return r.wells;
  }
  function options(assetId) {
    if(disposed)return [];
    const out=[], f=mounts.fixtures[assetId];
    if(f)for(const slot of f.at) {
      if([slot,...(f.extraSlots||[])].every(slotFree)) {
        out.push({id:slot,label:nameOf(slot)+(f.extraSlots?.length?' ＋ '+f.extraSlots.join('、'):''),
          slot, policy:f,parentId:null,port:'work'});
      }
    }
    for(const r of records.values()) {
      const links=mounts.links[r.assetId]?.[assetId]||[];
      for(const p of links) {
        if(p.wellAnchors) {
          const used=new Set([...records.values()].filter(x=>x.parentId===r.id).map(x=>x.port));
          for(const w of wellsOf(r))if(!used.has(w.name))out.push({
            id:'@'+r.id+':'+w.name,label:r.slot+' · '+r.label+' · '+w.name,
            slot:r.slot,parentId:r.id,port:w.name,policy:{offset:w.coords}});
          continue;
        }
        if([...records.values()].some(x=>x.parentId===r.id&&x.port===p.port))continue;
        if(r.parentId && r.assetId==='R03/stacker/flex_stacker_gen1' && p.port==='work')continue;
        if(p.maxStack) {
          let a=r,count=0;
          while(a) {if(a.assetId===assetId)count++;a=records.get(a.parentId);}
          if(count>=p.maxStack)continue;
        }
        const id='@'+r.id+(links.length>1?':'+p.port:'');
        out.push({id,label:r.slot+' · '+r.label+(p.label?' · '+p.label:''),slot:r.slot,
          parentId:r.id,port:p.port,policy:p});
      }
    }
    return out;
  }
  async function component(id) {
    const gltf=await loadAsset(id);
    const obj=gltf.scene||gltf.object||gltf;
    if(!obj?.isObject3D)throw new Error('组件加载失败 '+id);
    return {object:obj,clips:gltf.animations||obj.animations||[]};
  }
  async function aux(key,id,xyz) {
    if(!auxPromises.has(key)) {
      const p=component(id).then(part=>{
        if(disposed){releaseAsset(part.object);return;}
        const o=new THREE.Group();o.name='R07_AUX_'+key;o.userData.r07AuxKey=key;o.add(part.object);
        o.position.copy(cv(xyz));o.visible=false;host.add(o);extra.set(key,o);
      }).catch(err=>{auxPromises.delete(key);throw err;});
      auxPromises.set(key,p);
    }
    return auxPromises.get(key);
  }
  function mountAux(policy) {
    const tasks=[];
    if(policy.sideWindow) {
      tasks.push(aux('side',WINDOW,mounts.sideOrigin));
      for(const [key,pos] of Object.entries(mounts.coverOrigins)) tasks.push(aux(key,COVER,pos));
    }
    if(policy.frontHalf)tasks.push(aux('front',HALF,mounts.frontOrigin));
    return Promise.all(tasks);
  }
  async function mount(assetId,targetId) {
    const selected=options(assetId).find(o=>o.id===targetId);
    if(!selected)throw new Error('此安装位置已被占用，或与所选组件不兼容');
    const p=selected.policy,epoch=generation,requests=[assetId,...(p.helpers||[])].map(component);
    const results=await Promise.allSettled([...requests,mountAux(p)]);
    const parts=results.slice(0,-1).filter(x=>x.status==='fulfilled').map(x=>x.value);
    const failed=results.find(x=>x.status==='rejected');
    if(failed||generation!==epoch||!options(assetId).some(o=>o.id===targetId)) {
      for(const part of parts)releaseAsset(part.object);
      if(failed)throw failed.reason;
      throw new Error('安装期间位置已变化，请重新选择');
    }
    const object=new THREE.Group();object.name='R07_MOUNT_'+(++nextId);
    for(const part of parts)object.add(part.object);
    const hostRec=records.get(selected.parentId);
    if(hostRec) {
      hostRec.object.add(object);object.position.copy(cv(p.offset));
      const carrier=hostRec.object.getObjectByName(
        hostRec.assetId.includes('heater_shaker_module')?'SHAKER_PLATFORM':
        hostRec.assetId.endsWith('flex_magnetic_block_v1')?'SPRING_MOUNTED_BED':'__none');
      if(carrier){hostRec.object.updateWorldMatrix(true,true);carrier.attach(object);}
    } else {
      host.add(object);
      const deckTile=tile(selected.slot);
      if(p.absolute)object.position.copy(cv(p.absolute));
      else {
        if(!deckTile)throw new Error('甲板托板缺失 '+selected.slot);
        const t=deckTile.getWorldPosition(new THREE.Vector3());
        object.position.copy(host.worldToLocal(t)).add(cv(p.offset||[0,0,0]));
      }
    }
    const r=addRecord({id:'placed-'+nextId,assetId,slot:selected.slot,targetId,
      parentId:selected.parentId,port:selected.port,policy:p,object,animationRoot:parts[0].object,
      builtin:false,clips:parts[0].clips,occupied:[selected.slot,...(p.extraSlots||[])]});
    refresh();return r;
  }
  function removeQuiet(id) {
    const r=records.get(id);if(!r)return false;
    for(const child of [...records.values()])if(child.parentId===id)removeQuiet(child.id);
    records.delete(id);
    if(r.builtin)r.object.visible=false;
    else {r.object.removeFromParent();releaseAsset(r.object);}
    return true;
  }
  function remove(id){if(removeQuiet(id)){refresh();return true;}return false;}
  function reset() {
    if(disposed)return;
    generation++;
    for(const id of [...records.keys()])removeQuiet(id);
    for(const b of builtins)activateBuiltin(...b);
    refresh();
  }
  function owner(object) {
    for(let o=object;o;o=o.parent){
      if(records.has(o.userData.r07MountId))return records.get(o.userData.r07MountId);
      if(o.userData.r07AuxKey) {
        const key=o.userData.r07AuxKey;
        return [...records.values()].find(r=>key==='front'?r.policy.frontHalf:r.policy.sideWindow)||null;
      }
    }
    return null;
  }
  function dispose() {
    disposed=true;for(const id of [...records.keys()])removeQuiet(id);
    for(const [o,v] of baselineVisible){o.visible=v;delete o.userData.r07MountId;}
    for(const o of extra.values()){o.removeFromParent();releaseAsset(o);}
  }
  function snapshot() {
    return {version:1,removed:builtins.map(b=>'existing-'+b[0]).filter(id=>!records.has(id)),
      placed:[...records.values()].filter(r=>!r.builtin).map(r=>({id:r.id,assetId:r.assetId,targetId:r.targetId}))};
  }
  async function restore(state) {
    if(!state||state.version!==1||!Array.isArray(state.placed)||!Array.isArray(state.removed))throw new Error('配置格式无法读取');
    reset();const idMap=new Map();
    try {
      for(const id of state.removed)if(id.startsWith('existing-'))remove(id);
      for(const row of state.placed) {
        let target=row.targetId;
        if(target.startsWith('@')) {
          const [id,port]=target.slice(1).split(':');
          target='@'+(idMap.get(id)||id)+(port?':'+port:'');
        }
        const placed=await mount(row.assetId,target);idMap.set(row.id,placed.id);
      }
    } catch(e){reset();throw e;}
  }
  return {options,mount,remove,list:()=>[...records.values()],owner,reset,dispose,snapshot,restore,occupiedBy,host,
    diagnostics:()=>({cutouts:Object.keys(mounts.cutouts).length,deviceForwardMm:host.userData.r07ServiceShiftMm,active:records.size,
      panels:Object.fromEntries(Object.entries(originalPanels).map(([k,o])=>[k,o?.visible??null]))})};
}
