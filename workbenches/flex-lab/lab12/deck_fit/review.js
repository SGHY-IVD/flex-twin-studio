const main=document.querySelector('main'),status=main.querySelector('output');
async function inspect(){
 const renderer=new va({antialias:true,alpha:true}); main.prepend(renderer.domElement);
 renderer.setClearColor(0,0);renderer.setPixelRatio(Math.min(devicePixelRatio,1.5));renderer.toneMapping=Pr;renderer.toneMappingExposure=.96;
 const scene=new ts(),cam=new ve(33,1,.001,10),control=new Ea(cam,renderer.domElement);
 const env=K2(renderer);scene.environment=env.texture;scene.environmentIntensity=.77;
 for(const [x,y,z,power] of [[-1,1.6,1.4,2.2],[1,.7,-1.2,1.1]]){
  const lamp=new Nn(0xffffff,power);lamp.position.set(x,y,z);scene.add(lamp);
 }
 const loader=new Sa(); const models=[];
 for(const data of document.querySelectorAll('script[data-model]')){
   const gltf=await loader.parseAsync(Uint8Array.from(atob(data.textContent),c=>c.charCodeAt(0)).buffer,'');
   models.push(gltf.scene);scene.add(gltf.scene);data.remove();
 }
 // Standard plate D1, Temperature C1, Heater-Shaker B1.
 models[2].position.z=-.107;models[3].position.z=-.214;
 let selected='assembly',hideBolts=false,closeX=-.097,pending=false;
 const options={assembly:[[.135,-.012,-.184],[-.75,.95,.85],.76],full:[[.23,.24,-.24],[-.51,.35,1],1.91]};
 const centers={tile:-.043,temperature:-.150,shaker:-.257};
 function draw(){
   pending=false;const r=main.getBoundingClientRect();
   renderer.setSize(r.width,r.height,false);cam.aspect=r.width/r.height;
   cam.near=Math.max(.00015,cam.position.distanceTo(control.target)*.008);cam.updateProjectionMatrix();
   renderer.render(scene,cam);
 }
 function refresh(){if(!pending){pending=true;requestAnimationFrame(draw)}}
 function view(){
   const detail=selected in centers, left=closeX<0;
   const [target,dir,distance]=options[selected]||[[closeX,-.004,centers[selected]],[left?-.40:.40,1,.48],.062];
   control.target.set(...target);cam.position.set(...dir).normalize().multiplyScalar(distance).add(control.target);
   control.minDistance=.009;control.maxDistance=3;control.update();
   for(const m of models){
    m.traverse(o=>{
      if(!o.isMesh)return;
      let p=o,names=[];while(p){names.push(p.name);p=p.parent}
      if(m===models[0])o.visible=selected==='full'||names.includes('R124_DECK_UNDERFRAME');
      else o.visible=!(hideBolts&&names.some(s=>s==='CADDY_DECK_SOCKET_HEADS_R12'||s==='CADDY_DECK_SCREW_POSX_OPTIONAL'));
    });
   }
   document.querySelectorAll('[data-view]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.view===selected));
   document.getElementById('end').disabled=!detail;
   document.getElementById('end').textContent=left?'切到另一端（+X）':'切到另一端（−X）';
   refresh();
 }
 document.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>{selected=b.dataset.view;view()});
 document.getElementById('end').onclick=()=>{closeX=closeX<0?.1405:-.097;view()};
 const bolt=document.getElementById('bolt');bolt.onclick=()=>{hideBolts=!hideBolts;bolt.textContent=hideBolts?'显示安装螺丝':'隐藏安装螺丝';view()};
 new ResizeObserver(refresh).observe(main);control.addEventListener('change',refresh);view();status.hidden=true;
}
inspect().catch(e=>{status.textContent='载入失败 · '+e.message;console.error(e)});
