const main = document.querySelector('main'), select = document.querySelector('select');
const panes = [...document.querySelectorAll('.pane')], output = main.querySelector('output');
async function review(){
  const renderer = new va({antialias:true});
  main.prepend(renderer.domElement);
  renderer.setPixelRatio(Math.min(1.5,devicePixelRatio));
  renderer.setClearColor(0xc4cdcb);
  renderer.toneMapping=Pr; renderer.toneMappingExposure=.90;
  const camera=new ve(32,1,.0002,5), orbit=new Ea(camera,renderer.domElement);
  const loader=new Sa(), environment=K2(renderer), scenes=[], models=new Map();
  let pending=false, view='top';
  function render(){
    pending=false;
    const area=main.getBoundingClientRect();
    renderer.setSize(area.width,area.height,false);
    renderer.setScissorTest(true);
    panes.forEach((pane,i)=>{
      const r=pane.getBoundingClientRect();
      camera.aspect=r.width/r.height;
      camera.updateProjectionMatrix();
      const viewport=[r.left-area.left,area.bottom-r.bottom,r.width,r.height].map(Math.round);
      renderer.setViewport(...viewport); renderer.setScissor(...viewport);
      renderer.render(scenes[i],camera);
    });
  }
  function redraw(){if(!pending){pending=true;requestAnimationFrame(render)}}
  for(let i=0;i<2;i++){
    const s=new ts();
    s.environment=environment.texture;s.environmentIntensity=.75;
    for(const [x,y,z,p] of [[-1,1.5,1.4,1.6],[1,.7,-1,.7],[.3,-1,.66,1.85]]){
      const light=new Nn(0xffffff,p);light.position.set(x,y,z);s.add(light);
    }
    scenes.push(s);
  }
  for(const el of document.querySelectorAll('[data-key]')){
    const arr=Uint8Array.from(atob(el.textContent),c=>c.charCodeAt(0));
    const model=(await loader.parseAsync(arr.buffer,'')).scene;
    scenes[+el.dataset.level].add(model);
    if(!models.has(el.dataset.key))models.set(el.dataset.key,[]);
    models.get(el.dataset.key).push(model);el.remove();
  }
  function frame(){
    const key=select.value, pair=models.get(key);
    for(const [asset,group] of models)for(const m of group)m.visible=asset===key;
    const isCover=key.includes('Cover'), focus=view==='bolt'?pair[0].getObjectByName('DECK_INSTALL_SCREW_LEFT'):pair[0];
    focus.updateMatrixWorld(true);
    const box=new Le().setFromPoints(J2(focus));
    const target=new L(),size=new L();box.getCenter(target);box.getSize(size);
    if(view==='bolt')target.y+=.004;
    const dir=view==='back'?new L(.08,-1,.38):view==='bolt'?new L(.4,.92,.63):new L(.08,1,.55);
    const rect=panes[0].getBoundingClientRect(),aspect=rect.width/rect.height;
    const width=view==='bolt'?.04:size.x*1.17, height=view==='bolt'?.032:(isCover?.11:.145);
    const distance=Math.max(width/aspect,height)/(2*Math.tan(camera.fov*Math.PI/360));
    orbit.target.copy(target);camera.position.copy(target).addScaledVector(dir.normalize(),distance);orbit.update();
    panes.forEach((p,i)=>{const prod=assets[key].products[i];p.querySelector('span').textContent=
      (prod.bytes/1e6).toFixed(2)+' MB · '+prod.triangles.toLocaleString()+' 三角面'});
    document.querySelectorAll('[data-view]').forEach(b=>b.setAttribute('aria-pressed',String(view===b.dataset.view)));
    redraw();
  }
  select.onchange=frame;
  document.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>{view=b.dataset.view;frame()});
  orbit.addEventListener('change',redraw);new ResizeObserver(redraw).observe(main);
  frame();output.hidden=true;
}
review().catch(e=>{output.hidden=false;output.textContent='加载失败 · '+e.message;console.error(e)});
