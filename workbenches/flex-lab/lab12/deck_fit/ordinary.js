const area=document.querySelector('main'), feedback=area.querySelector('output');
async function viewTiles(){
 const renderer=new va({antialias:true,alpha:true});
 area.prepend(renderer.domElement);
 renderer.setPixelRatio(Math.min(devicePixelRatio,1.5));
 renderer.setClearColor(0xb0babd,1); renderer.toneMapping=Pr; renderer.toneMappingExposure=.83;
 const scene=new ts(),camera=new ve(32,1,.001,10),orbit=new Ea(camera,renderer.domElement);
 scene.environment=K2(renderer).texture; scene.environmentIntensity=.76;
 for(const [x,y,z,power] of [[-1,1.3,1.4,1.6],[1,.7,-1.2,.7],[.3,-1,.66,1.85]]){
   const light=new Nn(0xffffff,power);light.position.set(x,y,z);scene.add(light);
 }
 const assets=[],loader=new Sa();
 for(const el of document.querySelectorAll('[data-model]')){
   const data=Uint8Array.from(atob(el.textContent),c=>c.charCodeAt(0));
   assets.push((await loader.parseAsync(data.buffer,'')).scene);el.remove();
 }
 const tiles=slots.map(slot=>{
   const mesh=assets[slot.col-1].clone(true);
   mesh.position.set(...slot.translationM);scene.add(mesh);return {slot,mesh};
 });
 const host=assets[3];scene.add(host);
 const cover=assets[4], body=host.getObjectByName('FLEX_BODY_MESH');
 // The removable asset is authored in this body's local frame, shared by both host LODs.
 body.add(cover);
 const cycler=assets[5];
 if(cycler){cycler.position.set(...slots.find(s=>s.slot==='B1').translationM);scene.add(cycler)}
 const sample=assets[1].getObjectByName('DECK_INSTALL_SCREW_LEFT').clone(true);
 sample.position.set(0,0,0);scene.add(sample);
 const views={
   perimeter:[[.228,-.005,-.244],[0,1,.001],.566,.74],
   frontRim:[[.225,-.005,.009],[.02,.92,.32],.105,.70],
   a1:[[.022,-.005,-.444],[.09,1,.43],.163,.36],
   opening:[[.022,-.005,-.444],[.09,1,.43],.163,.36],
   loose:[[.022,-.005,-.460],[.04,1,.38],.114,.30],
   cycler:[[.03,.015,-.387],[.53,.95,.85],.36,.46],
   tiles:[[.228,.001,-.043],[.06,1,.75],.31,.72],
   row:[[.222,-.012,-.14],[-.17,.91,1.05],.55,.83],
   center:[[.228,0,-.043],[.24,1,.63],.26,.23],
   back:[[.228,-.003,-.043],[.055,-1,.30],.24,.74],
   insert:[[.228,0,-.043],[.10,1,.72],.065,.085],
   clip:[[.175,.005,-.075],[.44,.85,1],.057,.072],
   saddle:[[.1515,-.002,-.043],[.26,.91,.63],.024,.039],
   fastener:[[0,-.009,0],[.65,.54,1],.022,.024],
   beam:[[.146,-.008,-.146],[-.56,.78,.96],.060,.127],
   exit:[[.1515,-.0152,-.043],[.30,-.74,.97],.025,.052],
   full:[[.22,.265,-.22],[-.43,.43,1.0],1.68,1.28]
 };
 let current=area.dataset.initial||'tiles',pending=false,bolts=true;
 const toggle=document.getElementById('light');
 function screws(){
   for(const {mesh} of tiles){mesh.traverse(o=>{if(o.name.startsWith('DECK_INSTALL_SCREW_'))o.visible=bolts})}
   toggle.setAttribute('aria-pressed',bolts);refresh();
 }
 toggle.onclick=()=>{bolts=!bolts;screws()};
 function render(){
   pending=false;const {width,height}=area.getBoundingClientRect();
   renderer.setSize(width,height,false);camera.aspect=width/height;
   camera.near=Math.max(.00012,camera.position.distanceTo(orbit.target)*.004);
   if(['perimeter','frontRim'].includes(current)){
     camera.near=Math.max(camera.near,camera.position.distanceTo(orbit.target)-.18);
   }
   camera.updateProjectionMatrix();renderer.render(scene,camera);
 }
 function refresh(){if(!pending){pending=true;requestAnimationFrame(render)}}
 function select(key){
   if(key==='saddle'&&current!==key)bolts=false;
   if(key==='exit'&&current!==key)bolts=true;
   if(current==='saddle'&&key!==current)bolts=true;
   current=key;screws();
   const deckDetail=['a1','opening','cycler','perimeter','frontRim'].includes(key);
   const [target,dir,minHeight,minWidth]=views[key];
   const aspect=area.clientWidth/area.clientHeight;
   const distance=Math.max(minHeight,minWidth/aspect)/(2*Math.tan(camera.fov*Math.PI/360));
   orbit.target.set(...target);camera.position.set(...dir).normalize().multiplyScalar(distance).add(orbit.target);
   orbit.minDistance=.013;orbit.maxDistance=5;orbit.update();
   for(const {slot,mesh} of tiles){
     if(deckDetail){
       mesh.visible=key==='cycler'?!['A1','B1'].includes(slot.slot):true;
       continue;
     }
     mesh.visible=key!=='loose'&&!['fastener','beam'].includes(key)&&(key==='full'||(['center','clip','insert','saddle'].includes(key)?slot.slot==='D2':slot.slot.startsWith('D')));
   }
   sample.visible=key==='fastener';toggle.disabled=sample.visible||key==='beam';
   host.visible=deckDetail||['loose','full','row','beam','exit'].includes(key);
   if(cycler)cycler.visible=key==='cycler';
   cover.visible=['a1','loose','full','perimeter','frontRim'].includes(key);
   const loose=key==='loose';
   toggle.disabled=toggle.disabled||loose||key==='cycler';
   if(area.dataset.initial==='a1')toggle.hidden=true;
   cover.getObjectByName('A1_COVER_SCREWS').visible=!loose;
   host.traverse(o=>{
     if(!o.isMesh)return;
     let ancestor=o;
     while(ancestor && ancestor!==cover && ancestor.name!=='R124_DECK_UNDERFRAME')ancestor=ancestor.parent;
     if(ancestor===cover){
       o.visible=!loose||o.name!=='A1_COVER_SCREWS';
     }else{
       o.visible=key==='full'||(!loose&&Boolean(ancestor))||(deckDetail&&o.parent===body);
     }
   });
   document.querySelectorAll('[data-view]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.view===key));
   refresh();
 }
 document.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>select(b.dataset.view));
 orbit.addEventListener('change',refresh);new ResizeObserver(()=>select(current)).observe(area);
 select(current);feedback.hidden=true;
}
viewTiles().catch(e=>{feedback.textContent='载入失败 · '+e.message;console.error(e)});
