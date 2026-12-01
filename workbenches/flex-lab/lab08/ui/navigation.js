import * as T from 'three';
const UP=new T.Vector3(0,1,0),forward=new T.Vector3(),side=new T.Vector3(),angles=new T.Euler(0,0,0,'YXZ');
const collisionIds=new Set(['instrument_worktop','wash_worktop','tall_cabinet','stool']);
export class Walk {
 constructor(camera,canvas,{redraw,pick,centerPick}){
  this.camera=camera;this.canvas=canvas;this.redraw=redraw;this.pick=pick;this.centerPick=centerPick;this.active=false;this.keys=new Set();this.obstacles=[];this.drag=null;this.raf=0;this.last=0;
  const handled=['KeyW','KeyA','KeyS','KeyD','ArrowUp','ArrowLeft','ArrowDown','ArrowRight'];
  window.addEventListener('keydown',e=>{
   if(!this.active||e.target.closest?.('input,select,textarea')||e.metaKey||e.ctrlKey||e.altKey)return;
   if(handled.includes(e.code)){e.preventDefault();this.keys.add(e.code);this.start();}
   if(e.code==='KeyE'&&!e.repeat)this.centerPick();
  });
  window.addEventListener('keyup',e=>this.keys.delete(e.code));
  window.addEventListener('blur',()=>this.keys.clear());
  canvas.addEventListener('pointerdown',e=>{if(!this.active||e.button!==0)return;canvas.focus();this.drag={id:e.pointerId,x:e.clientX,y:e.clientY,u:e.clientX,v:e.clientY,travel:0};canvas.setPointerCapture(e.pointerId);});
  canvas.addEventListener('pointermove',e=>{const p=this.drag;if(!this.active||!p||p.id!==e.pointerId)return;
   const dx=e.clientX-p.u,dy=e.clientY-p.v;p.u=e.clientX;p.v=e.clientY;p.travel+=Math.abs(dx)+Math.abs(dy);
   if(p.travel>3){angles.setFromQuaternion(camera.quaternion,'YXZ');angles.y-=dx*.003;angles.x=T.MathUtils.clamp(angles.x-dy*.003,-1.28,1.28);angles.z=0;camera.quaternion.setFromEuler(angles);this.redraw();}
  });
  canvas.addEventListener('pointercancel',()=>{this.drag=null});
  canvas.addEventListener('pointerup',e=>{const p=this.drag;if(!this.active||!p||p.id!==e.pointerId)return;this.drag=null;if(p.travel<5)this.pick(e.clientX,e.clientY);});
  for(const b of document.querySelectorAll('[data-dir]')){b.onpointerdown=e=>{e.preventDefault();b.setPointerCapture(e.pointerId);this.keys.add(b.dataset.dir);this.start()};b.onpointerup=b.onpointercancel=()=>this.keys.delete(b.dataset.dir);}
 }
 bind(room){room.updateMatrixWorld(true);room.traverse(o=>{if(collisionIds.has(o.userData.fdt_instance_id))this.obstacles.push(new T.Box3().setFromObject(o));});}
 enter(){this.active=true;this.camera.fov=59;this.camera.position.set(.37,1.62,.88);this.camera.lookAt(.45,1.31,-1.35);this.camera.updateProjectionMatrix();this.keys.clear();this.redraw()}
 leave(){this.active=false;this.keys.clear();this.drag=null;cancelAnimationFrame(this.raf);this.raf=0;}
 start(){if(this.raf)return;this.last=performance.now();const loop=t=>{this.raf=0;if(!this.active||!this.keys.size)return;this.step(Math.min(.08,(t-this.last)/1000));this.last=t;this.raf=requestAnimationFrame(loop)};this.raf=requestAnimationFrame(loop)}
 allowed(x,z){const r=.17;if(Math.abs(x)>2.8-r||Math.abs(z)>2.15-r)return false;
  return !this.obstacles.some(b=>{const dx=x-T.MathUtils.clamp(x,b.min.x,b.max.x),dz=z-T.MathUtils.clamp(z,b.min.z,b.max.z);return dx*dx+dz*dz<r*r;});}
 step(dt){const k=this.keys;const dz=Number(k.has('KeyW')||k.has('ArrowUp'))-Number(k.has('KeyS')||k.has('ArrowDown')),dx=Number(k.has('KeyD')||k.has('ArrowRight'))-Number(k.has('KeyA')||k.has('ArrowLeft'));if(!dx&&!dz)return;
  this.camera.getWorldDirection(forward);forward.y=0;forward.normalize();side.crossVectors(forward,UP).normalize().multiplyScalar(dx);forward.multiplyScalar(dz).add(side).normalize().multiplyScalar(dt*1.27);
  const p=this.camera.position;if(this.allowed(p.x+forward.x,p.z))p.x+=forward.x;if(this.allowed(p.x,p.z+forward.z))p.z+=forward.z;this.redraw();
 }
}
