import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {catalog,familyLabels,loadModelData,loadHDR} from '../pack/runtime.js';
import {createAssembly} from '../assembly/assembly.js';
import {Walk} from './navigation.js';
import {environment,prepare,sceneBounds,disposeObject,batchTipRack} from './rendering.js';
import {roomLights} from '../lighting/direct.js';
import {bindInstrumentProbes} from '../lighting/local-reflections.js';
import {bindBenchContact} from '../lighting/contact.js';
import {loadDiffuseAtlas,bindDiffuseAtlas} from '../lighting/bind.js';
import {addRegionOutlines,regionLayer} from './engineering.js';
import thumbs from './thumbs.json';

const $=q=>document.querySelector(q), el=(tag,cls,txt)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(txt)n.textContent=txt;return n;};
const canvas=$('#view'),stage=$('#stage'),status=$('#notice');
const lookup=new Map(catalog.map(q=>[q.id,q]));
const deviceId='R05/device/flex',starter='R03/modules/flex_heater_shaker_module_v1_left',rack='R04/tips/opentrons_flex_96_tiprack_1000ul';
const positions={wide:{eye:[.96,1.62,1.77],at:[-.22,1.20,-1.39],fov:55},device:{eye:[1.62,1.80,.57],at:[.61,1.37,-1.33],fov:42},tips:{eye:[.13,1.275,-.55],at:[.35,1.116,-1.06],fov:29}};
const shotNames={wide:'实验室全景',device:'Flex 主机',tips:'D1 · 枪头盒'};
const clipNames={thermalLid:'热盖开合',Shuttle_transfer:'托盘交接',Hopper_door:'堆栈舱门',HEPA_cover_service:'维护盖',H14_filter_service:'H14 滤芯',Prefilter_service:'前置滤网',Spring_bed_passive_load:'浮动底座',TipEjectPreview_3mm:'退枪头行程',Close_Snapcap:'管盖开合'};
const priority=['modules','stacker','vacuum','hepa','chute','tips','core','shaker','temperature','pipette','plates','device','robot','room','windows','other'];
const items=[...catalog].sort((a,b)=>priority.indexOf(a.family)-priority.indexOf(b.family)||a.title.localeCompare(b.title,'zh-CN'));
const loader=new GLTFLoader(),ray=new T.Raycaster(),screen=new T.Vector2(),clock={last:0};
const world=new T.Scene(),studio=new T.Scene(),cam=new T.PerspectiveCamera(50,1,.008,32);
let combinedCalls=0;let renderer,root,assembly,orbit,walk,mode='orbit',shot='wide',tab='catalog',scene=world,selected=starter,selectedInstance=null;
let preview=null,previewObj=null,previewToken=0,drawId=0,fly=null,act=null,picked=null,ready=false,failed=false,timer=0,mutating=false,roomProbe,chamberProbe,glassProbe,atlasBinding,benchContact,updateChamber,studioProbe,lampRig,doorRig,roomDoor,initializing=true;
const bagKey='flex-lab-r08-workspace-1';let unrestored=false;
function say(s){clearTimeout(timer);status.textContent=s;status.hidden=!s;if(s)timer=setTimeout(()=>status.hidden=true,4200);}
function loading(s=''){$('#load').hidden=!s;if(s)$('#loadText').textContent=s;}
function resize(){if(!renderer)return;const w=stage.clientWidth,h=stage.clientHeight;renderer.setSize(w,h,false);cam.aspect=w/h;cam.updateProjectionMatrix();dirty();}
function dirty(){if(!renderer||drawId)return;drawId=requestAnimationFrame(frame);}
function frame(t){drawId=0;const dt=Math.min(.12,(t-(clock.last||t))/1000);clock.last=t;
 if(fly){const k=Math.min(1,(t-fly.t)/390),a=k*k*(3-2*k);cam.position.lerpVectors(fly.p0,fly.p1,a);orbit.target.lerpVectors(fly.a0,fly.a1,a);cam.fov=T.MathUtils.lerp(fly.f0,fly.f1,a);cam.updateProjectionMatrix();orbit.update();if(k>=1)fly=null;}
 if(act){renderer.shadowMap.needsUpdate=true;act.mixer.update(dt);if(t>=act.until){act.mixer.update(.2);act=null;$('#play').textContent='播放';}}
 if(doorRig?.tick(t)|roomDoor?.tick(t))dirty();
 if(scene===world)benchContact?.update();
 renderer.render(scene,cam);if(act||fly)dirty();
}
async function loadAsset(id){const gl=await loader.parseAsync(await loadModelData(id),'');prepare(gl.scene);await addRegionOutlines(gl);gl.scene.userData.r07LoadedId=id;
 if(id==='room'||id===deviceId){const groups=[];gl.scene.traverse(o=>{if(o.userData.fdt_instance_id==='tips')groups.push(o);});for(const g of groups)combinedCalls+=batchTipRack(g);}
 else if(id.startsWith('R04/tips/')&&id.includes('tiprack_'))combinedCalls+=batchTipRack(gl.scene);
 return gl;}
function setGrids(){document.querySelectorAll('[data-mode]').forEach(b=>b.classList.toggle('active',b.dataset.mode===mode));document.querySelectorAll('[data-shot]').forEach(b=>b.classList.toggle('active',mode==='orbit'&&shot===b.dataset.shot));$('.views').hidden=mode==='inspect'||mode==='photo';$('#exitInspect').hidden=!['inspect','photo'].includes(mode);$('#productPhoto').hidden=mode!=='photo';$('#target').hidden=mode!=='walk';$('#pad').hidden=mode!=='walk';$('#placeName').textContent=mode==='photo'?'初始装配 · Cycles 产品图':mode==='inspect'?'单件检视':mode==='walk'?'室内漫游':(shotNames[shot]||'设备环视');
 $('#regions').hidden=mode==='photo';
 $('#help').textContent=mode==='photo'?'初始装配的离线光线追踪渲染 · 切回环视可查看当前配置':mode==='walk'?'WASD / 方向键移动 · 拖动鼠标转头 · 单击选取 · E 选取准星处物件':mode==='inspect'?'拖动旋转 · 滚轮缩放 · 右键平移':'左键拖动旋转 · 滚轮缩放 · 单击选取';
}
function controls(at){orbit?.dispose();orbit=new OrbitControls(cam,canvas);orbit.target.copy(at);orbit.enableDamping=false;orbit.minDistance=mode==='inspect'?.001:.075;orbit.maxDistance=mode==='inspect'?22:4.4;orbit.maxPolarAngle=Math.PI*.93;orbit.addEventListener('start',()=>{fly=null;});orbit.addEventListener('change',()=>{if(mode==='orbit'){cam.position.clamp(new T.Vector3(-2.69,.16,-2.045),new T.Vector3(2.69,2.83,2.045));}dirty();});orbit.update();}
function moveShot(which='wide',smooth=true){if(!ready)return;const prev=mode;mode='orbit';scene=world;walk.leave();if(prev==='inspect')dropPreview();shot=which;
 const v=positions[which]||positions.wide;let at=new T.Vector3(...v.at),eye=new T.Vector3(...v.eye);
 if(which==='tips'){const current=assembly?.list().find(e=>e.assetId===rack&&e.builtin!==false);if(current?.object){const b=sceneBounds(current.object);at=b.getCenter(new T.Vector3());eye=at.clone().add(new T.Vector3(-.115,.18,.49));}}
 if(!orbit||prev!=='orbit'||!smooth){cam.position.copy(eye);cam.fov=v.fov;cam.near=.008;cam.far=32;cam.updateProjectionMatrix();controls(at);fly=null;}else{fly={p0:cam.position.clone(),p1:eye,a0:orbit.target.clone(),a1:at,f0:cam.fov,f1:v.fov,t:performance.now()};}
 setGrids();clearPick();dirty();}
function showPhoto(){if(!ready){if(failed){$('#productPhoto').hidden=false;$('#poster').hidden=true;$('#placeName').textContent='初始装配 · Cycles 产品图';}return;}fly=null;dropPreview();walk.leave();orbit?.dispose();orbit=null;clearPick();mode='photo';setGrids();}
function enterWalk(){if(!ready)return;dropPreview();fly=null;orbit?.dispose();orbit=null;mode='walk';scene=world;cam.near=.022;cam.far=30;walk.enter();clearPick();setGrids();dirty();}
function screenPoint(clientX,clientY){const b=canvas.getBoundingClientRect();screen.set((clientX-b.left)/b.width*2-1,-(clientY-b.top)/b.height*2+1);ray.setFromCamera(screen,cam);}
function metadata(o){for(let n=o;n;n=n.parent){const id=n.userData.fdt_instance_id;
 if(n===root)return null;if(n===doorRig?.node||n===roomDoor?.node)return n===doorRig?.node?{title:'Flex 前门',assetId:deviceId,rig:doorRig}:{title:'实验室门',assetId:'R05/room/door',rig:roomDoor};
 if(id==='door')return {title:'实验室门',assetId:'R05/room/door',rig:roomDoor};
 if(n.userData.fdt_role==='device_assembly')return {title:'Flex 主机',assetId:deviceId,rig:doorRig};
 if(id&&lookup.has('R05/room/'+id))return {title:lookup.get('R05/room/'+id).title,assetId:'R05/room/'+id};
 }return null;}
function pick(x,y){if(!ready||mode==='inspect'||mode==='photo')return;screenPoint(x,y);world.updateMatrixWorld(true);
 const hits=ray.intersectObjects([root],true).filter(h=>{for(let o=h.object;o;o=o.parent)if(!o.visible)return false;return true;});
 let fallback=null;for(const hit of hits){const ob=hit.object;if(!ob.isMesh)continue;const mat=Array.isArray(ob.material)?ob.material[hit.face?.materialIndex||0]:ob.material;
  const mounted=assembly?.owner(ob);const meta=mounted?{title:lookup.get(mounted.assetId)?.title||mounted.label,assetId:mounted.assetId,entry:mounted}:metadata(ob);
  if(!meta)continue;
  if(mat?.transmission>.65){fallback??=meta;continue;}return showPick(meta);
 }if(fallback)showPick(fallback);else clearPick();
}
function clearPick(){picked=null;$('#objectCard').hidden=true;}
function showPick(meta){picked=meta;$('#objectTitle').textContent=meta.title+(meta.entry?.slot?' · '+fixtureLabel(meta.assetId,meta.entry.slot):'');$('#objectCard').hidden=false;$('#roomAction').hidden=!meta.rig;$('#roomAction').textContent=meta.rig?.open?'关闭':'打开';$('#inspectPicked').hidden=!lookup.has(meta.assetId);
 if(lookup.has(meta.assetId))select(meta.assetId,meta.entry?.id||null,false);}
function makeHinge(node,rotate,degrees){if(!node)return null;let f=null;const initial=node.rotation[rotate],r={node,open:false,
 toggle(){r.open=!r.open;f={start:performance.now(),from:node.rotation[rotate],to:initial+(r.open?degrees:0)};dirty();},
 tick(t){if(!f)return false;const k=T.MathUtils.clamp((t-f.start)/460,0,1);node.rotation[rotate]=T.MathUtils.lerp(f.from,f.to,k*k*(3-2*k));renderer.shadowMap.needsUpdate=true;if(k===1)f=null;return true;}
 };return r;}
function initDoors(){doorRig=makeHinge(root.getObjectByName('FRONT_UPPER_DOOR_HINGE_X'),'x',-1.03);
 const d=root.getObjectByName('DOOR'),hinge=root.getObjectByName('DOOR__HINGE_AXIS_ANCHOR');if(!d||!hinge)return;
 const g=new T.Group();g.name='R07_ROOM_DOOR_PIVOT';g.position.copy(d.worldToLocal(hinge.getWorldPosition(new T.Vector3())));d.add(g);g.updateWorldMatrix(true,false);
 const movers=[];d.traverse(o=>{if(o.isMesh&&/^(LEAF_|VISION_FRAME|OBSERVATION_GLASS|HANDLE_)/.test(o.name))movers.push(o);});movers.forEach(o=>g.attach(o));roomDoor=makeHinge(g,'y',-1.04);
}
function fixtureLabel(id,slot){if(!slot)return '';if(id==='R03/stacker/flex_stacker_gen1'&&/^[ABCD]3$/.test(slot))return slot[0]+'4 堆栈位（'+slot+' 安装缺口）';return slot;}
function listRows(){return assembly?.list()||[];}
function options(){return assembly&&selected?assembly.options(selected):[];}
function row(model,sub,isSel,action){const b=el('button','row'+(isSel?' sel':''));b.type='button';b.dataset.asset=model.id;const img=el('img');img.loading='lazy';img.src=thumbs[model.id];img.alt='';const c=el('span','caption');c.append(el('strong','',model.title),el('small','',sub));b.append(img,c);b.onclick=action;return b;}
function catalogList(){const family=$('#family').value,q=$('#search').value.trim().toLowerCase().replaceAll('μ','µ');const panel=$('#assets');panel.replaceChildren();
 const filt=items.filter(m=>(!family||m.family===family)&&(!q||(m.id+' '+m.familyTitle+' '+m.title).toLowerCase().replaceAll('μ','µ').includes(q)));
 for(const m of filt)panel.append(row(m,m.familyTitle,m.id===selected,()=>select(m.id)));if(!filt.length)panel.append(el('div','empty','没有匹配的模型'));}
function instances(){const rows=listRows();$('#used').textContent=rows.length;const p=$('#installed');p.replaceChildren();
 for(const entry of rows){const m=lookup.get(entry.assetId);if(!m)continue;p.append(row(m,[fixtureLabel(entry.assetId,entry.slot),entry.parentId?'叠放部件':''].filter(Boolean).join(' · '),selectedInstance===entry.id,()=>{select(m.id,entry.id);if(mode!=='inspect')showPick({title:m.title,assetId:m.id,entry});}));}
 if(!rows.length)p.append(el('div','empty','当前甲板尚未配置部件'));}
function details(){const m=lookup.get(selected);if(!m)return;$('#selName').textContent=m.title;$('#selFamily').textContent=m.familyTitle;$('#dimensions').textContent=m.dimensionsMm?.length?'尺寸参考　'+m.dimensionsMm.map(n=>Number(n.toFixed(1))).join(' × ')+' mm':'';$('#dimensions').title=m.dimensionSource||'';
 const targets=options(),sel=$('#mountTo'),old=sel.value;sel.replaceChildren();for(const t of targets)sel.append(new Option(!t.parentId&&selected==='R03/stacker/flex_stacker_gen1'?fixtureLabel(selected,t.id):t.label,t.id));if(targets.some(x=>x.id===old))sel.value=old;
 $('#mountBox').hidden=!targets.length;$('#inspect').disabled=!ready||mutating;$('#mount').hidden=!targets.length;$('#mount').disabled=!ready||mutating||!targets.length;$('#remove').hidden=!selectedInstance;$('#remove').disabled=mutating;
 $('#demo').disabled=!ready||mutating;const clips=m.id.endsWith('/flex_thermocycler_module_v2')?['thermalLid']:m.clips||[];$('#clipBox').hidden=!clips.length;const clip=$('#clip'),oldClip=clip.value;clip.replaceChildren(...clips.map(c=>new Option(clipNames[c]||c,c)));if(clips.includes(oldClip))clip.value=oldClip;$('#play').disabled=!ready||mutating;$('#play').textContent=act?'播放中':'播放';}
function select(id,instance=null,follow=true){if(!lookup.has(id))return;selected=id;selectedInstance=instance;catalogList();instances();details();if(mode==='inspect'&&follow)inspectAsset(id);}
function setTab(id){tab=id;$('#catalogPanel').hidden=id!=='catalog';$('#installedPanel').hidden=id!=='installed';document.querySelectorAll('[data-tab]').forEach(b=>b.classList.toggle('active',b.dataset.tab===id));instances();details();}
function dropPreview(){previewToken++;act=null;if(previewObj){studio.remove(previewObj);disposeObject(previewObj);previewObj=null;preview=null;}loading('');}
async function inspectAsset(id=selected){if(!ready||!id)return;walk.leave();fly=null;clearPick();dropPreview();mode='inspect';scene=studio;setGrids();loading('正在打开单件');const token=previewToken;
 try{if(!studioProbe){const hdr=await loadHDR();if(token!==previewToken)return;studioProbe=environment(renderer,hdr);studio.environment=studioProbe.texture;}
 const gl=await loadAsset(id);if(token!==previewToken){disposeObject(gl.scene);return;}
 preview=gl;previewObj=gl.scene;studio.add(previewObj);const box=sceneBounds(previewObj),at=box.getCenter(new T.Vector3()),size=box.getSize(new T.Vector3());const radius=Math.max(.004,size.length()/2);
 cam.fov=40;cam.near=Math.max(.00015,radius/130);cam.far=Math.max(15,radius*20);cam.updateProjectionMatrix();const fit=radius/Math.sin(Math.atan(Math.tan(T.MathUtils.degToRad(20))*Math.min(1,cam.aspect)))*1.14;cam.position.copy(at).addScaledVector(new T.Vector3(.9,.72,1.18).normalize(),fit);controls(at);orbit.minDistance=radius*.16;orbit.maxDistance=radius*12;loading('');details();dirty();
 }catch(err){if(token===previewToken){moveShot('wide',false);say('此模型暂时无法打开，请重试');console.error(err);}}}
async function play(){let model=selectedInstance?listRows().find(x=>x.id===selectedInstance):null;
 const name=$('#clip').value;if(!name)return;
 if(mode!=='inspect'&&!model){await inspectAsset();}if(mode==='inspect')model={object:previewObj,clips:preview?.animations};if(!model?.object)return;
 let clips=model.clips||model.object.animations||[];
 if(name==='thermalLid'){
  const scope=model.animationRoot||model.object,hinge=scope.getObjectByName('HEATED_LID_HINGE');
  if(hinge&&typeof hinge.userData.fdt_open_angle_deg==='number'){
   const rest=hinge.userData.r07RestQ||(hinge.userData.r07RestQ=hinge.quaternion.toArray());
   const opened=new T.Quaternion().fromArray(rest).multiply(new T.Quaternion().setFromAxisAngle(new T.Vector3(1,0,0),T.MathUtils.degToRad(hinge.userData.fdt_open_angle_deg))).toArray();
   clips=[new T.AnimationClip(name,2.8,[new T.QuaternionKeyframeTrack(hinge.uuid+'.quaternion',[0,.9,1.8,2.8],[...rest,...opened,...opened,...rest])])];
  }
 }
 const clip=clips.find(q=>q.name===name);if(!clip){if(mode!=='inspect'){await inspectAsset(selected);if(preview?.animations.some(c=>c.name===name))return play();}say('当前视图没有此动作');return;}
 act?.mixer.stopAllAction();const mixer=new T.AnimationMixer(model.animationRoot||model.object),action=mixer.clipAction(clip);action.setLoop(T.LoopOnce,1);action.clampWhenFinished=true;action.play();act={mixer,until:performance.now()+clip.duration*1000+20};$('#play').textContent='播放中';dirty();}
function save(){if(initializing||mutating||!assembly)return;try{localStorage.setItem(bagKey,JSON.stringify(assembly.snapshot()));$('#saveBadge').textContent='配置已保存在此浏览器';}catch{$('#saveBadge').textContent='当前会话配置';}}
function changed(){if(!assembly)return;root.updateMatrixWorld(true);updateChamber?.();renderer.shadowMap.needsUpdate=true;instances();details();dirty();save();}
async function transaction(fn){if(mutating||!ready)return;mutating=true;details();
 try{await fn();}catch(e){say(e.message||'该操作暂未完成');}finally{mutating=false;changed();}}
async function mount(){const id=selected,target=$('#mountTo').value;if(!target)return;
 await transaction(async()=>{const r=await assembly.mount(id,target);selectedInstance=r.id;if(mode==='inspect')moveShot('device',false);setTab('installed');showPick({title:lookup.get(id).title,assetId:id,entry:r});say('已装入 '+(r.slot||''));});}
async function remove(){const id=selectedInstance;if(!id)return;await transaction(async()=>{const entry=listRows().find(e=>e.id===id);if(!entry)return;const count=listRows().length;assembly.remove(id);selectedInstance=null;clearPick();say('已移除 '+(count-listRows().length)+' 件部件');});}
async function demo(){
 await transaction(async()=>{const before=assembly.snapshot();let num=0;
  try{for(const [id,loc] of [[starter,'B1'],['R03/modules/temperature_module_v2_left','C1'],['R03/modules/flex_magnetic_block_v1','B2'],['R03/stacker/flex_stacker_gen1','B3']]){
   if(assembly.options(id).some(o=>o.id===loc)){await assembly.mount(id,loc);num++;}
  }
  for(const [asset,base] of [['R04/shaker/opentrons_96_deep_well_adapter',starter],['R04/core/nest_96_wellplate_2ml_deep','R04/shaker/opentrons_96_deep_well_adapter']]){
   const opt=assembly.options(asset).find(o=>o.parentId&&listRows().some(i=>i.id===o.parentId&&i.assetId===base));if(opt){await assembly.mount(asset,opt.id);num++;}
  }}catch(e){await assembly.restore(before);throw e;}
  moveShot('device',false);setTab('installed');say(num?'示例已增配 '+num+' 件':'示例位置已用');});}
async function exportAsset(){if(!ready)return;const id=selected;
 try{const bytes=await loadModelData(id),u=URL.createObjectURL(new Blob([bytes],{type:'model/gltf-binary'})),a=el('a');a.href=u;a.download=id.replaceAll('/','_')+'_R08.glb';a.click();setTimeout(()=>URL.revokeObjectURL(u),10000);}catch{say('导出失败，请重试');}}
function bindUI(){
 $('#regions').onclick=()=>{const enabled=!cam.layers.isEnabled(regionLayer);cam.layers.toggle(regionLayer);$('#regions').setAttribute('aria-pressed',String(enabled));$('#regions').classList.toggle('active',enabled);dirty();};
 $('#total').textContent=items.length;for(const f of priority.filter(k=>items.some(i=>i.family===k)))$('#family').append(new Option(familyLabels[f]||items.find(i=>i.family===f).familyTitle,f));$('#search').oninput=catalogList;$('#family').onchange=catalogList;
 document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>setTab(b.dataset.tab));
 document.querySelectorAll('[data-shot]').forEach(b=>b.onclick=()=>moveShot(b.dataset.shot));document.querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>b.dataset.mode==='walk'?enterWalk():b.dataset.mode==='photo'?showPhoto():moveShot('wide',false));
 $('#resetView').onclick=()=>mode==='walk'?enterWalk():mode==='inspect'?inspectAsset():mode==='photo'?moveShot('device',false):moveShot(shot,false);$('#exitInspect').onclick=()=>moveShot('device',false);$('#inspect').onclick=()=>inspectAsset();$('#mount').onclick=mount;$('#remove').onclick=remove;$('#play').onclick=play;$('#demo').onclick=demo;$('#export').onclick=exportAsset;
 $('#inspectPicked').onclick=()=>{if(picked?.assetId)inspectAsset(picked.assetId)};$('.closeCard').onclick=clearPick;$('#roomAction').onclick=()=>{if(picked?.rig){picked.rig.toggle();$('#roomAction').textContent=picked.rig.open?'关闭':'打开';}};
 let start=null;canvas.addEventListener('pointerdown',e=>{if(mode==='orbit')start=[e.clientX,e.clientY];});canvas.addEventListener('pointercancel',()=>start=null);
 canvas.addEventListener('pointerup',e=>{if(mode==='orbit'&&start&&e.button===0&&Math.hypot(e.clientX-start[0],e.clientY-start[1])<4)pick(e.clientX,e.clientY);start=null;});window.addEventListener('keydown',e=>{if(e.code==='Escape'&&!e.target.matches('input,select')){if(mode!=='orbit')moveShot('device',false);else clearPick();}});
 catalogList();instances();details();new ResizeObserver(resize).observe(stage);
}
async function init(){bindUI();try{
 renderer=new T.WebGLRenderer({canvas,antialias:true,powerPreference:'high-performance',alpha:false});
 renderer.setPixelRatio(Math.min(devicePixelRatio||1,1.65));renderer.outputColorSpace=T.SRGBColorSpace;renderer.toneMapping=T.AgXToneMapping;renderer.toneMappingExposure=.89;renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFShadowMap;renderer.shadowMap.autoUpdate=false;
 world.background=new T.Color('#d9dfda');studio.background=new T.Color('#b8c3be');
 const text=$('#roomProbe').textContent.trim(),bytes=Uint8Array.from(atob(text),c=>c.charCodeAt(0));
 roomProbe=environment(renderer,bytes.buffer);world.environment=roomProbe.texture;world.environmentIntensity=.52;lampRig=roomLights(world);
 const sl=new T.DirectionalLight(0xfff8e9,1.12);sl.position.set(-2,3,3);studio.add(sl);studio.environmentIntensity=.83;studio.environmentRotation.y=1.12;
 const base=await loadAsset('room');root=base.scene;world.add(root);root.updateMatrixWorld(true);
 const baked = await loadDiffuseAtlas(T,$('#indirectAtlas').textContent.trim());
 atlasBinding=bindDiffuseAtlas(T,root,baked);
 benchContact=await bindBenchContact(T,root,$('#benchContact').textContent.trim());
 walk=new Walk(cam,canvas,{redraw:dirty,pick,centerPick:()=>{const b=canvas.getBoundingClientRect();pick(b.x+b.width/2,b.y+b.height/2);}});walk.bind(root);initDoors();
 assembly=createAssembly({THREE:T,room:root,loadAsset,releaseAsset:disposeObject,onChange:changed});
 const chamberBytes=Uint8Array.from(atob($('#chamberProbe').textContent.trim()),c=>c.charCodeAt(0));chamberProbe=environment(renderer,chamberBytes.buffer);const glassBytes=Uint8Array.from(atob($('#glassProbe').textContent.trim()),c=>c.charCodeAt(0));
 glassProbe=environment(renderer,glassBytes.buffer);
 updateChamber=bindInstrumentProbes(assembly.host,chamberProbe.texture,glassProbe.texture,JSON.parse($('#probePositions').textContent));updateChamber();
 const persisted=(()=>{try{return JSON.parse(localStorage.getItem(bagKey) ?? localStorage.getItem('flex-lab-r07-workspace-1'));}catch{return null;}})();
 if(persisted){try{await assembly.restore(persisted);}catch{unrestored=true;}}
 else{
  const h=await assembly.mount(starter,'B1');
  await assembly.mount('R04/shaker/opentrons_96_deep_well_adapter','@'+h.id);
  await assembly.mount('R03/stacker/flex_stacker_gen1','B3');
 }
 initializing=false;ready=true;$('#export').disabled=false;$('#poster').hidden=true;loading('');resize();moveShot('device',false);instances();details();renderer.shadowMap.needsUpdate=true;dirty();if(unrestored)say('之前的配置无法恢复，已载入初始甲板');$('#saveStatus').textContent='移除承载部件时，同时取下其上方部件。';save();
 }catch(e){failed=true;loading('');$('#poster').hidden=false;$('#placeName').textContent='离线效果图';$('#help').textContent='当前浏览器未能启动三维视图，仍可浏览资产目录。';say('三维视图未能启动，请使用启用图形加速的 Edge 或 Chrome');console.error(e);}}
window.flexReview={poses:()=>{if(!ready)return null;root.updateWorldMatrix(true,true);
 const additions=[],hidden=[],anchors={};root.traverse(o=>{if(o===root)return;
  if(!o.visible)hidden.push(o.userData.fdt_source_node_name||o.name);
  if(o.userData.r07LoadedId){let visible=true;for(let p=o;p;p=p.parent)if(!p.visible)visible=false;if(visible)additions.push({id:o.userData.r07LoadedId,matrix:o.matrixWorld.toArray()});}
  if(o.name==='FLEX_LAB_DEVICE')anchors.device=o.matrixWorld.toArray();
 });return {additions,hidden,anchors};},state:()=>({revision:T.REVISION,lightmap:atlasBinding,benchContact:benchContact?.bound,ready,failed,mode,shot,selected,count:items.length,combinedCalls,selectedInstance,roomClosed:root?['ROOM_FRONT','ROOM_RIGHT','CEILING','DOOR'].every(n=>root.getObjectByName(n)?.visible):false,placed:listRows().map(e=>({id:e.id,assetId:e.assetId,slot:e.slot,parentId:e.parentId})),pos:cam.position.toArray(),view:cam.getWorldDirection(new T.Vector3()).toArray(),preview:!!previewObj,playing:!!act,door:doorRig?.open,roomDoor:roomDoor?.open,materials:preview?Object.fromEntries([...new Map((()=>{const a=[];previewObj.traverse(o=>{if(o.isMesh)for(const m of [].concat(o.material))a.push([m.name,{tr:m.transmission||0,transparent:m.transparent,textures:!!(m.map||m.roughnessMap),depth:m.depthWrite}]);});return a;})())]):{},calls:renderer?.info.render.calls,assembly:assembly?.diagnostics()}),
 project:(name)=>{const o=root?.getObjectByName(name);if(!o)return null;const v=sceneBounds(o).getCenter(new T.Vector3()).project(cam);return [(v.x+1)/2,(1-v.y)/2];}};
init();
