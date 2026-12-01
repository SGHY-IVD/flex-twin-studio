import {choices, profiles, sample} from './profiles.js';

const ok = state => ({ok:true,state});
const fail = reason => ({ok:false,reason});
const hepaParts = ['cover','h14','prefilter','frontBulb','rearBulb'];
const moment = state => ({state,since:performance.now()});

function inspect(root, kindFilter) {
  const channels = new Map();
  let kind;
  function visit(object) {
    if (object !== root && object.userData.r07MountId) return;
    for (const material of [].concat(object.material || [])) {
      const lamp = material.userData.flexVisualLamp;
      if (!lamp || (kindFilter && kindFilter !== lamp.kind)) continue;
      kind ??= lamp.kind;
      if(kind!==lamp.kind) continue;
      if(!channels.has(lamp.channel)) channels.set(lamp.channel,new Set());
      channels.get(lamp.channel).add(material);
    }
    for(const child of object.children) visit(child);
  }
  visit(root);
  return kind ? {kind,channels} : null;
}

export function installVisualLights({getHost,rows,getPreview,doorClosed,redraw}) {
  const entities=new Map(), checked=new WeakMap();
  let paintTimer;
  function bind(id,object,slot,filter) {
    if (!object) return;
    if (entities.get(id)?.object===object) return;
    if (!checked.has(object)) checked.set(object,inspect(object,filter));
    const lamp=checked.get(object);
    if(!lamp) return;
    const channels=Object.fromEntries([...lamp.channels.keys()].map(key=>[key,moment('idle')]));
    entities.set(id,{...lamp,object,slot,values:channels,service:{power:'on'},servicing:false,cycleTimer:null});
  }
  function sync() {
    const mounted=rows();
    const preview=getPreview();
    const roots=new Map(mounted.map(row=>[row.id,row.object]));
    roots.set('robot',getHost()); roots.set('preview',preview);
    for (const [id,entry] of entities) {
      if(roots.get(id)!==entry.object) {clearTimeout(entry.cycleTimer);entities.delete(id);}
    }
    bind('robot',getHost(),null,'robot');
    bind('preview',preview,null);
    for(const row of mounted) bind(row.id,row.object,row.slot);
  }
  function uvBlock(id,entry) {
    if(id==='preview' || entry.slot!=='TOP') return 'UV 演示需要先将 HEPA/UV 模块装在机顶';
    if(!doorClosed()) return '请先将 Flex 前门完全合上';
    if(entry.service.power==='off') return '模块当前处于断电状态';
    if(entry.servicing || hepaParts.some(k=>entry.service[k]==='removed')) return '请先完成维护并装回各部件';
    if(entities.get('robot')?.values.status.state==='running') return '主机运行期间无法启动 UV 演示';
    return '';
  }
  function stopUV(entry,state) {
    clearTimeout(entry.cycleTimer);entry.cycleTimer=null;
    entry.values.uv=moment(state);
  }
  function set(id,state) {
    if(id==='robot' && (state==='chamberOn' || state==='chamberOff')) return set('chamber',state==='chamberOn'?'on':'off');
    if(id==='chamber') {
      if(!window.flexChamberLights || !['on','off'].includes(state))return fail('当前场景没有可用工作灯');
      window.flexChamberLights.set(state==='on');return ok(state);
    }
    const entry=entities.get(id);
    if(!entry || !choices(entry.kind).some(choice=>choice.id===state))return fail('该部件没有这项灯效');
    if(entry.kind==='hepa') {
      if(entry.service.power==='off') return fail('模块当前处于断电状态');
      if(state==='uvOn') {
        const reason=uvBlock(id,entry);
        if(reason){stopUV(entry,'blocked');redraw();return fail(reason);}
        if(entry.values.uv.state!=='on') {
          entry.values.uv=moment('on');
          // Use the documented device cycle length only as the end of this visual.
          entry.cycleTimer=setTimeout(()=>{stopUV(entry,'completed');redraw();},15*60*1000);
        }
      } else if(state==='uvOff') {
        stopUV(entry,entry.values.uv.state==='on'?'completed':'idle');
      } else if(state==='fanOn') {entry.values.fan=moment('on');}
      else {entry.values.fan=moment(entry.values.fan.state==='on'?'completed':'idle');}
    } else {
      entry.values.status=moment(state);
    }
    redraw();return ok(state);
  }
  function permitAction(id,action) {
    const e=entities.get(id);
    if(!e || e.kind!=='hepa' || !action?.startsWith('hepa-')) return ok();
    if(action==='hepa-power-off') return ok();
    if(action==='hepa-power-on') {
      return e.servicing || hepaParts.some(k=>e.service[k]==='removed') ? fail('请先装回维护部件') : ok();
    }
    if(e.service.power!=='off')return fail('请先执行断电操作，再进行维护');
    return ok();
  }
  function motion({detail}) {
    const {entityId:id,actionId:action,phase,state,object}=detail || {};
    const e=entities.get(id);
    if(!e || !action || (object && object!==e.object && !e.object.getObjectById(object.id)))return;
    if(e.kind==='hepa') {
      if(action==='hepa-power-off' && phase==='start'){
        e.service.power='off';stopUV(e,'off');e.values.fan=moment('off');
      }
      if(action!=='hepa-power-off' && action!=='hepa-power-on') e.servicing=phase==='start';
      if(phase==='finish') {
        Object.assign(e.service,state);
        if(action==='hepa-power-on'){stopUV(e,'idle');e.values.fan=moment('idle');}
      }
    } else if (e.kind==='temperature' && phase==='finish' && ['idle','heating','cooling'].includes(state?.thermal)) {
      e.values.status=moment(state.thermal);
    } else if (e.kind==='vacuum' && phase==='finish' && state?.pump) {
      e.values.status=moment(state.pump==='on'?'running':'idle');
    } else if (e.kind==='stacker' && (action.includes('door') || action.includes('shuttle'))) {
      e.values.status=moment(phase==='start'?'busy':state?.door==='open'?'attention':'idle');
    }
    redraw();
  }
  function write(materials,colour,level) {
    for(const m of materials){
      m.emissive.set(colour);m.emissiveIntensity=level;
      if(m.userData.flexVisualLamp.channel!=='tube') {
        // A small component of the light scatters in the polymer below the
        // glossy dielectric interface. Preserve the neutral surface on power-off.
        if(level>0)m.color.copy(m.emissive).multiplyScalar(.09).addScalar(.042);
        else m.color.setRGB(.10,.12,.13);
      }
    }
  }
  function tick(t,inStudio) {
    let animate=false;
    for(const [id,e] of entities){
      if(e.kind==='hepa' && e.values.uv.state==='on' && uvBlock(id,e)) stopUV(e,'blocked');
      if((id==='preview')!==inStudio) continue;
      for(const [channel,materials] of e.channels) {
        if(channel==='tube'){
          // Very weak envelope-only visible discharge. UV-C is outside the RGB model.
          write(materials,'#acdcdf',e.values.uv.state==='on'?.20:0);continue;
        }
        const v=e.values[channel],p=sample(profiles[e.kind][v.state],Math.max(0,t-v.since));
        if(p.complete) {e.values[channel]=moment('idle');write(materials,profiles[e.kind].idle[0],1.5);}
        else {write(materials,p.colour,p.level);animate ||= p.active;}
      }
    }
    if(animate && !paintTimer && !document.hidden)paintTimer=setTimeout(()=>{paintTimer=0;redraw();},48);
  }
  function state(id) {
    if(id==='chamber')return window.flexChamberLights?.state()?'on':'off';
    const e=entities.get(id);
    if(!e)return null;
    return Object.fromEntries(Object.entries(e.values).filter(([k])=>k!=='tube').map(([k,v])=>[k,v.state]));
  }
  function list(id) {
    const options=choices(id==='chamber'?'chamber':entities.get(id)?.kind);
    if(id==='robot' && window.flexChamberLights) options.push({id:'chamberOn',label:'开启工作灯'},{id:'chamberOff',label:'关闭工作灯'});
    return options;
  }
  const api={set,state,permitAction,list,sync,tick};
  window.addEventListener('flex:visual-light',({detail})=>set(detail?.entityId,detail?.state));
  window.addEventListener('flex:motion-state',motion);
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)redraw();});
  window.flexVisualLights=api;
  sync();return api;
}
