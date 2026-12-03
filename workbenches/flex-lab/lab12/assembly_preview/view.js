const viewport = document.querySelector('main');
const message = viewport.querySelector('output');
async function assemble() {
  const renderer = new va({alpha:true,antialias:true});
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.65));
  renderer.setClearColor(0, 0);
  renderer.toneMapping = Pr;
  renderer.toneMappingExposure = .93;
  viewport.prepend(renderer.domElement);
  const scene = new ts();
  scene.environment = K2(renderer).texture;
  scene.environmentIntensity = .69;
  for (const [x,y,z,power,color] of [[-.95,1.65,1.35,1.9,0xfff7ea],[1,.56,.64,.72,0xe9f1ff],[.50,1.4,-1,1.05,0xffffff]]) {
    const light = new Nn(color,power);
    light.position.set(x,y,z);
    light.target.position.set(.225,.14,-.24);
    scene.add(light,light.target);
  }
  const loader = new Sa();
  const assets = {};
  const payloads = [...document.querySelectorAll('[data-asset]')];
  for (const [index, item] of payloads.entries()) {
    message.textContent = '正在载入装配 '+(index+1)+' / '+payloads.length;
    await new Promise(requestAnimationFrame);
    const bytes = typeof Uint8Array.fromBase64 === 'function' ? Uint8Array.fromBase64(item.textContent) : Uint8Array.from(atob(item.textContent), c=>c.charCodeAt(0));
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
    assets[item.dataset.asset] = await loader.parseAsync(await new Response(stream).arrayBuffer(),'');
    item.remove();
  }
  const host = assets.host.scene;
  scene.add(host);
  host.getObjectByName('FLEX_BODY_MESH').add(assets.cover.scene);
  for (const seat of layout) {
    const model = assets[seat.asset].scene.clone(true);
    model.position.set(...seat.xyz);
    scene.add(model);
  }
  const ground = $2(scene);
  ground.set(J2(host));
  const mixer = new ys(host);
  const clip = assets.host.animations.find(a=>a.name==='R12_Front_Door_Open');
  const doorAction = mixer.clipAction(clip);
  doorAction.clampWhenFinished = true;
  doorAction.setLoop(2200,1).play();
  doorAction.paused = true;
  const cam = new ve(32,1,.001,8);
  const control = new Ea(cam,renderer.domElement);
  control.minDistance = .024;
  control.maxDistance = 4;
  const poses = {
    overall:[[.215,.275,-.24],[-.43,.36,1],1.38,1.45],
    deck:[[.223,0,-.24],[0,1,.001],.57,.80],
    pair:[[.036,.006,-.209],[.23,.93,.58],.34,.40],
    shaker:[[.038,.004,-.257],[.21,.92,.58],.165,.28],
    temperature:[[.040,.010,-.149],[.29,.93,.63],.165,.28]
  };
  let current = 'overall', open = true, pending = false;
  function draw() {
    pending = false;
    const w = viewport.clientWidth, h = viewport.clientHeight;
    renderer.setSize(w,h,false);
    cam.aspect = w/h;
    const distance = cam.position.distanceTo(control.target);
    cam.near = current==='overall' ? .002 : Math.max(.0003,distance-(current==='deck'?.12:.14));
    cam.updateProjectionMatrix();
    ground.show(current==='overall',cam.position.y);
    renderer.render(scene,cam);
  }
  function refresh() {
    if (!pending) {pending=true;requestAnimationFrame(draw)}
  }
  function select(key) {
    current = key;
    const [target,dir,height,width] = poses[key];
    const distance = Math.max(height,width*viewport.clientHeight/viewport.clientWidth)/(2*Math.tan(cam.fov*Math.PI/360));
    control.target.set(...target);
    cam.position.set(...dir).normalize().multiplyScalar(distance).add(control.target);
    control.update();
    document.querySelectorAll('[data-view]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.view===key)));
    refresh();
  }
  const door = document.querySelector('#door');
  function setDoor() {
    doorAction.time = open ? clip.duration : 0;
    mixer.update(0);
    door.textContent = open ? '关闭前门' : '打开前门';
    refresh();
  }
  door.disabled = false;
  door.onclick = ()=>{open=!open;setDoor()};
  document.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>select(b.dataset.view));
  control.addEventListener('change',refresh);
  new ResizeObserver(()=>select(current)).observe(viewport);
  setDoor(); select('overall'); draw();
  message.hidden = true;
  viewport.dataset.ready = 'true';
}
assemble().catch(e=>{message.textContent='装配载入失败 · '+e.message;console.error(e)});
