import {bindSecondaryButtons} from './secondary-tap.js';

// The stick owns one pointer. The canvas owns a second, independent look pointer.
export function bindJoystick(walk, active) {
  bindSecondaryButtons(walk);
  const base = document.getElementById('pad');
  const thumb = document.getElementById('stickThumb');
  const deadZone = .14;
  let pointer = null, x = 0, forward = 0, magnitude = 0;
  let centerX = 0, centerY = 0, reach = 1;
  function update(clientX, clientY) {
    const dx = clientX-centerX, dy = clientY-centerY;
    const distance = Math.hypot(dx,dy);
    const travel = Math.min(distance / reach,1);
    const ux = distance ? dx/distance : 0, uy = distance ? dy/distance : 0;
    magnitude = Math.max(0,(travel-deadZone)/(1-deadZone));
    x = ux * magnitude;
    forward = -uy * magnitude;
    thumb.style.setProperty('--stick-x', (ux*travel*reach)+'px');
    thumb.style.setProperty('--stick-y', (uy*travel*reach)+'px');
    if (magnitude) walk.start();
  }
  function reset() {
    const id = pointer;
    pointer = null;x=forward=magnitude=0;
    base.removeAttribute('data-held');
    thumb.style.removeProperty('--stick-x');
    thumb.style.removeProperty('--stick-y');
    if (id !== null && base.hasPointerCapture(id)) base.releasePointerCapture(id);
  }
  base.addEventListener('pointerdown',e=>{
    if (!active() || pointer !== null || e.button !== 0) return;
    e.preventDefault();
    const box = base.getBoundingClientRect();
    centerX = box.left+box.width/2;centerY=box.top+box.height/2;
    reach = Math.max(1,(Math.min(box.width,box.height)-thumb.offsetWidth)/2-4);
    pointer = e.pointerId;
    base.dataset.held = '';
    base.setPointerCapture(pointer);
    update(e.clientX,e.clientY);
  });
  base.addEventListener('pointermove',e=>{
    if (e.pointerId !== pointer) return;
    e.preventDefault();
    update(e.clientX,e.clientY);
  });
  for (const type of ['pointerup','pointercancel','lostpointercapture']) {
    base.addEventListener(type,e=>{if (e.pointerId === pointer) reset();});
  }
  return {
    reset,
    read:()=>({x,forward,magnitude,stickPointer:pointer}),
    get x(){return x;},get forward(){return forward;},get moving(){return magnitude>0;}
  };
}
