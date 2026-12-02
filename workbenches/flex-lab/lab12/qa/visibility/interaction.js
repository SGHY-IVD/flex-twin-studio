// Observe the released renderer through its standard Three.js devtools event.
// Only the repeatable side viewpoint is positioned by the test. Actual clicks,
// first-person aiming, door actions and shadow renders use the released code.
(() => {
  const audit=window.windowInteraction={shadows:{pull:0,door:0,side:0},rows:[],pose:null};
  const tools=window.__THREE_DEVTOOLS__=new EventTarget();
  const hs='R03/modules/flex_heater_shaker_module_v1_left';
  const canvas=()=>document.querySelector('#view');
  let scene,cam,renderer,ray,pull,upper,lower,host,hsObject;
  const vect=(...v)=>cam.position.clone().set(...v);
  function owner(o){
    for(let n=o;n;n=n.parent)if(n.userData.r07LoadedId)return n.userData.r07LoadedId;
    return null;
  }
  function visible(o){for(let p=o;p;p=p.parent)if(!p.visible)return false;return true;}
  function meshes(node){const list=[];node?.traverse(o=>{if(o.isMesh)list.push(o);});return list;}
  function group(o){
    for(let p=o;p;p=p.parent){
      if(p.name==='R12_FRONT_DOOR_PULL')return 'pull';
      if(/^FRONT_DOOR_CLEAR_PC_(LOWER|UPPER)$/.test(p.name))return 'door';
      if(/^WINDOW_[LR]_(LOWER|UPPER)$/.test(p.name))return 'side';
    }
    return '';
  }
  function setup(){
    upper=scene.getObjectByName('FRONT_UPPER_DOOR_HINGE_X');
    lower=scene.getObjectByName('FRONT_LOWER_DOOR_HINGE_X');
    host=scene.getObjectByName('FLEX_LAB_DEVICE');
    const tracked=[];
    scene.traverse(o=>{
      if(o.userData.r07LoadedId===hs)hsObject=o;
      if(!o.isMesh)return;
      const kind=group(o);
      if(!kind)return;
      tracked.push({kind,name:o.name,cast:o.castShadow,receive:o.receiveShadow,visible:visible(o)});
      const before=o.onBeforeShadow;
      o.onBeforeShadow=function(...args){audit.shadows[kind]++;return before.apply(this,args);};
      // Capture the public Raycaster class from an actual scene pick. Use a new
      // instance for measuring lines of sight without touching the application's ray.
      const original=o.raycast;
      o.raycast=function(caster,hits){
        if(!ray)ray=new caster.constructor();
        return original.call(this,caster,hits);
      };
    });
    audit.meshFlags=tracked;
  }
  tools.addEventListener('observe',e=>{
    const r=e.detail;
    if(!r.isWebGLRenderer)return;
    renderer=r;
    const native=r.render;
    r.render=function(s,c,...rest){
      if(!pull && window.flexReview?.state().ready){
        const found=s.getObjectByName('R12_FRONT_DOOR_PULL');
        if(found){scene=s;cam=c;pull=found;setup();}
      }
      if(scene===s && c.isPerspectiveCamera && !c.isArrayCamera){
        cam=c;
        audit.pose=[upper.rotation.x,lower.rotation.x];
      }
      return native.call(this,s,c,...rest);
    };
  });
  const pixel=p=>{
    const v=p.clone().project(cam),r=canvas().getBoundingClientRect();
    const x=r.x+(v.x+1)*r.width/2,y=r.y+(1-v.y)*r.height/2;
    return document.elementFromPoint(x,y)===canvas()?{x,y}:null;
  };
  function pickRay(){
    const hits=ray.intersectObjects(scene.children,true)
      .filter(h=>h.object.isMesh && visible(h.object) && h.distance>0.001);
    return hits.map(h=>({mesh:h.object.name,kind:group(h.object),owner:owner(h.object),distance:h.distance}));
  }
  function center(node){
    const candidates=[];
    for(const o of meshes(node)){
      if(!visible(o)||owner(o)!==hs)continue;
      const g=o.geometry;
      if(!g.boundingBox)g.computeBoundingBox();
      const mid=o.localToWorld(g.boundingBox.getCenter(vect(0,0,0)));
      const size=g.boundingBox.getSize(vect(0,0,0));
      candidates.push({mid,area:size.x*size.y+size.y*size.z+size.z*size.x});
    }
    return candidates.sort((a,b)=>b.area-a.area);
  }
  function fixture(eye,look){
    cam.position.copy(eye);cam.lookAt(look);cam.updateMatrixWorld(true);
    scene.updateMatrixWorld(true);renderer.render(scene,cam);
  }
  audit.side=()=>{
    if(!ray||!hsObject)throw Error('Missing actual room ray or installed B1 module');
    const eye=host.localToWorld(vect(-.77,.182,-.215));
    const candidates=center(hsObject);
    const shell=host.localToWorld(vect(0,.077,-.214));
    fixture(eye,shell);
    for(const {mid} of candidates.slice(0,35)){
      for(const dy of [0,.004,-.005,.012,-.013]){
        const aim=mid.clone();aim.y+=dy;
        ray.set(eye,aim.clone().sub(eye).normalize());
        const path=pickRay();
        const pane=path.find(h=>h.kind==='side'),target=path.find(h=>h.owner===hs);
        if(!pane || !target || pane.distance >= target.distance)continue;
        // No opaque obstacle may stand between the observation window and target.
        if(path.some(h=>!h.kind && h.owner!==hs && h.distance<target.distance-.00001))continue;
        fixture(eye,aim);
        const hit=pixel(aim);
        if(hit)return {...hit,pane: pane.mesh,target:target.mesh,targetId:hs,
          paneMetres:pane.distance,targetMetres:target.distance,eye:eye.toArray(),aim:aim.toArray()};
      }
    }
    throw Error('No unobstructed side-window line of sight to the installed B1 module');
  };
  audit.pullPixel=()=>{
    for(const x of [0,.05,-.05,.12,-.12]){
      const hit=pixel(pull.localToWorld(vect(x,-.460,-.003)));
      if(hit)return hit;
    }
    throw Error('The door pull is under another interface element');
  };
  audit.faceRaisedDoor=()=>{
    // The open pull is physically above the original line of sight. Position a
    // repeatable observer in front of the real opening, then use normal E input.
    const eye=host.localToWorld(vect(.13,.81,.95));
    for(const depth of [-.24,-.34,-.44,-.46]){
      for(const across of [-.17,0,.17]){
        const aim=lower.localToWorld(vect(across,depth,-.0065));
        ray.set(eye,aim.clone().sub(eye).normalize());
        const first=pickRay()[0];
        if(!first||!['door','pull'].includes(first.kind))continue;
        fixture(eye,aim);
        return {eye:eye.toArray(),aim:aim.toArray(),first};
      }
    }
    throw Error('Open leaf not visible from the fixed front observation position');
  };
  document.addEventListener('DOMContentLoaded',()=>{
    const style=document.createElement('style');style.textContent=
      'body.immersive #stage,#stage{width:430px!important;height:332px!important;min-width:0!important;min-height:0!important;align-self:start!important;justify-self:start!important}';
    document.head.append(style);
  });
})();
