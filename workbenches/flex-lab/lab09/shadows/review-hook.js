// Added only to the QA page by verify_browser.py. Read the real shadow maps
// written by Three's renderer, without changing any asset or the active camera.
// Keep the unrelated beauty pass cheap in software WebGL. WebGLShadowMap uses
// each object's original material and geometry, independently of scene.overrideMaterial.
world.overrideMaterial = new T.MeshBasicMaterial({color:0x808080});
window.shadowProof = (() => {
  const side = 192, counts = {window:0, rail:0}, lights = {};
  let target, quad, probeCam, quadScene, bytes;
  function init() {
    world.traverse(light => {
      if (!light.castShadow || !light.shadow) return;
      const key = light.isSpotLight ? 'rail' : light.isDirectionalLight ? 'window' : null;
      if (!key || lights[key]) return;
      lights[key] = light;
      const update = light.shadow.updateMatrices;
      light.shadow.updateMatrices = function(...args) {
        counts[key]++;
        return update.apply(this,args);
      };
    });
    if (!lights.window || !lights.rail) throw Error('Expected two shadow-casting fixtures');
    target = new T.WebGLRenderTarget(side, side, {depthBuffer:false});
    quadScene = new T.Scene();
    probeCam = new T.Camera();
    quad = new T.Mesh(new T.PlaneGeometry(2,2), new T.RawShaderMaterial({
      glslVersion:T.GLSL3, depthWrite:false, depthTest:false,
      uniforms:{depth:{value:null}},
      vertexShader:'in vec3 position; in vec2 uv; out vec2 coord; void main(){coord=uv;gl_Position=vec4(position.xy,0.,1.);}',
      fragmentShader:`precision highp float; precision highp sampler2DShadow;
        uniform sampler2DShadow depth; in vec2 coord; out vec4 result;
        void main(){
          float lo=0.,hi=1.;
          for(int i=0;i<16;i++){
            float z=(lo+hi)*.5;
            if(texture(depth,vec3(coord,z))>.5)lo=z; else hi=z;
          }
          float u=floor(lo*65535.+.5);result=vec4(floor(u/256.)/255.,mod(u,256.)/255.,0.,1.);
        }`
    }));
    quad.frustumCulled=false;
    quadScene.add(quad);
    bytes = new Uint8Array(side*side*4);
  }
  function shadow(key) {
    const maintained = renderer.shadowMap.needsUpdate;
    renderer.shadowMap.needsUpdate = false;
    const old = renderer.getRenderTarget();
    try {
      quad.material.uniforms.depth.value=lights[key].shadow.map.depthTexture;
      renderer.setRenderTarget(target); renderer.render(quadScene,probeCam);
      renderer.readRenderTargetPixels(target,0,0,side,side,bytes);
    } finally { renderer.setRenderTarget(old);renderer.shadowMap.needsUpdate=maintained; }
    let output='';
    for(let i=0;i<bytes.length;i+=4)output+=String.fromCharCode(bytes[i],bytes[i+1]);
    return btoa(output);
  }
  function mark(label, light='rail') {
    return {label, light, passes:{...counts}, depth:shadow(light), size:side, calls:worldCalls};
  }
  let worldCalls=0;
  function render(t=performance.now()) {
    frame(t); worldCalls=renderer.info.render.calls;
  }
  return {
    init, mark,
    idle() {render();render();return {...counts};},
    async mount(slot) {const m=await assembly.mount('R03/modules/flex_magnetic_block_v1',slot);render();return m.id;},
    remove(id) {assembly.remove(id);render();},
    door(which) {
      const rig=which==='room'?roomDoor:doorRig, light=which==='room'?'window':'rail';
      rig.toggle();
      const start=performance.now(), result=[];
      for(const t of [0,115,230,345,475]) {
        render(start+t);
        result.push(mark(which+'-'+t,light));
      }
      return result;
    },
    async stacker() {
      const row=assembly.list().find(x=>x.assetId==='R03/stacker/flex_stacker_gen1');
      const clip=row.clips.find(c=>c.name==='Hopper_door');
      if(!clip)throw Error('No installed hopper-door clip');
      select(row.assetId,row.id,false);$('#clip').value=clip.name;await play();
      const start=act.start ?? act.until-clip.duration*1000-20;
      const result=[];
      for(const f of [0,.25,.5,.75,1.01]) {
        render(start+clip.duration*1000*f);
        result.push(mark('stacker-'+f,'window'));
      }
      return result;
    },
    receivers() {
      const out={tipBatches:0,receivingTipBatches:0,atlasInside:0,atlasOutside:0};
      root.traverse(node=>{
        if(node.isInstancedMesh && node.name==='R07_TIP_SHELL_INSTANCES'){
          out.tipBatches++; if(node.receiveShadow)out.receivingTipBatches++;
        }
        if(node.userData.r08BakedIndirect){
          let interior=false;
          for(let p=node;p;p=p.parent)if(p===assembly.host)interior=true;
          out[interior?'atlasInside':'atlasOutside']++;
        }
      });return out;
    }
  };
})();
