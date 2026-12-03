// The offline template supplies its bundled Three.js renderer, orbit controls,
// GLTFLoader, neutral studio environment and contact-shadow plane.
const container=document.querySelector('main'), output=container.querySelector('output');
const panes=[...container.querySelectorAll('.pane')];
const cameras={
  overall:{target:[.228,.268,-.236],dir:[-.50,.32,1],width:1.42,height:1.31,distance:2.32},
  deck:{target:[.226,-.029,-.228],dir:[-.17,1,.63],width:.98,height:.62,distance:1.32},
  carriage:{target:[.473,.493,-.439],dir:[-.25,.12,1],width:.34,height:.37,distance:.60},
  rear:{target:[.228,.258,-.30],dir:[.30,.20,-1],width:1.40,height:1.30,distance:2.24},
  seat:{target:[.146,-.011,-.15],dir:[.30,.85,.65],width:.095,height:.064,distance:.16}
};
async function show(){
  const renderer=new va({antialias:true,alpha:true});
  renderer.setPixelRatio(Math.min(1.6,devicePixelRatio));
  renderer.toneMapping=Pr;renderer.toneMappingExposure=.96;renderer.setClearColor(0,0);
  container.prepend(renderer.domElement);
  const cam=new ve(32,1,.003,12), controls=new Ea(cam,renderer.domElement);
  controls.minDistance=.035;controls.maxDistance=6;
  const env=K2(renderer),loader=new Sa(), slots=[];
  let view='overall',layout='pair',door=0,animated=false,pending=false;
  function repaint(){if(!pending){pending=true;requestAnimationFrame(draw)}}
  function draw(){
    pending=false;
    if(slots.length!==2)return;
    const spec=cameras[view],rect=container.getBoundingClientRect();
    const w=Math.round(rect.width),h=Math.round(rect.height),ratio=renderer.getPixelRatio();
    if(renderer.domElement.width!==Math.floor(w*ratio)||renderer.domElement.height!==Math.floor(h*ratio))renderer.setSize(w,h,false);
    renderer.setScissorTest(true);
    cam.near=Math.max(.0004,cam.position.distanceTo(controls.target)*.012);
    for(const [index,state] of slots.entries()){
      if(panes[index].hidden)continue;
      const box=panes[index].getBoundingClientRect();
      cam.aspect=box.width/box.height;
      cam.fov=2*Math.atan(Math.max(spec.height,spec.width/cam.aspect)/(2*spec.distance))*180/Math.PI;
      cam.updateProjectionMatrix();
      const args=[Math.round(box.left-rect.left),Math.round(rect.bottom-box.bottom),Math.round(box.width),Math.round(box.height)];
      renderer.setViewport(...args);renderer.setScissor(...args);renderer.render(state.scene,cam);
    }
    renderer.setScissorTest(false);
  }
  for(let i=0;i<2;i++){
    output.textContent='正在载入 LOD '+i+'…';
    const data=document.getElementById('asset'+i);
    const arr=Uint8Array.from(atob(data.textContent),c=>c.charCodeAt(0));data.remove();
    const gltf=await loader.parseAsync(arr.buffer,'');const model=gltf.scene,scene=new ts;
    model.updateMatrixWorld(true);scene.add(model);scene.environment=env.texture;scene.environmentIntensity=.72;
    const light=(x,y,z,k,color)=>{
      const sun=new Nn(color,k);sun.position.set(x,y,z);sun.target.position.set(.23,.22,-.24);scene.add(sun,sun.target);
    };
    light(-1.2,1.8,1.5,2.1,0xfff9ed);light(1,.72,.42,.94,0xe6efff);light(.65,1.1,-1.65,1.3,0xffffff);
    const ground=$2(scene);ground.set(J2(model));const mixer=new ys(model);
    const clip=gltf.animations.find(a=>a.name==='R12_Front_Door_Open');
    const action=mixer.clipAction(clip);action.clampWhenFinished=true;action.setLoop(2200,1);action.play();action.paused=true;
    const meshes=[];model.traverse(o=>{
      if(o.isMesh){let x=o;while(x&&!['R124_DECK_UNDERFRAME','CARRIAGE_X','GANTRY_Y'].includes(x.name))x=x.parent;
        meshes.push({mesh:o,group:x?.name,initial:o.visible});}
    });
    slots.push({scene,model,mixer,action,clip,meshes,ground});
  }
  function select(key){
    view=key;const spec=cameras[key],target=new L(...spec.target),dir=new L(...spec.dir).normalize();
    controls.target.copy(target);cam.position.copy(target).addScaledVector(dir,spec.distance);
    cam.up.set(0,1,0);controls.update();
    for(const s of slots){
      for(const obj of s.meshes){
        const selected=['seat','deck'].includes(key)?obj.group==='R124_DECK_UNDERFRAME':key==='carriage'?['CARRIAGE_X','GANTRY_Y'].includes(obj.group):true;
        obj.mesh.visible=obj.initial&&selected;
      }
      s.ground.show(key==='overall'||key==='rear',cam.position.y);
    }
    document.querySelectorAll('[data-view]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.view===key)));
    repaint();
  }
  function setDoor(v){
    door=v;const slider=document.getElementById('door-position');slider.value=Math.round(v*100);
    for(const s of slots){s.action.time=v*s.clip.duration;s.mixer.update(0)}
    document.getElementById('door-status').textContent=slider.value+'%';
    document.getElementById('door').textContent=v>.5?'关闭前门':'打开前门';repaint();
  }
  document.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>select(b.dataset.view));
  document.querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>{
    layout=b.dataset.mode;container.dataset.layout=layout==='pair'?'pair':'single';
    panes.forEach((p,i)=>p.hidden=layout!=='pair'&&layout!==String(i));
    document.querySelectorAll('[data-mode]').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));repaint();
  });
  const slider=document.getElementById('door-position'),button=document.getElementById('door');
  slider.oninput=()=>setDoor(slider.valueAsNumber/100);
  button.onclick=()=>{
    if(animated)return;animated=true;button.disabled=slider.disabled=true;
    if(view!=='overall')select('overall');
    const start=performance.now(),from=door,to=from>.5?0:1;
    const duration=Math.max(120,slots[0].clip.duration*1000*Math.abs(to-from));
    function tick(t){const f=Math.min(1,(t-start)/duration);setDoor(from+(to-from)*f);
      if(f<1)requestAnimationFrame(tick);else{animated=false;button.disabled=slider.disabled=false}}
    requestAnimationFrame(tick);
  };
  controls.addEventListener('change',repaint);new ResizeObserver(repaint).observe(container);
  select('overall');setDoor(0);slider.disabled=button.disabled=false;output.hidden=true;
}
show().catch(e=>{output.hidden=false;output.textContent='加载失败 · '+e.message;console.error(e)});
