// In a temporary copy only. Keep the release's raycast layer, geometry and lights.
window.windowReview = (() => {
  const active = () => __PREVIEW__ || __ROOT__;
  const host = () => __PREVIEW__ || __ASSEMBLY__.host;
  const materialList = mesh => [].concat(mesh.material);
  const instances = () => {
    if (!__PREVIEW__) return __ASSEMBLY__.list();
    const result = [];
    const builtins = {tips:"D1",deep96:"D2",flat96:"C2",head:"HEAD"};
    host().traverse(o => {
      if (Object.hasOwn(builtins, o.userData.fdt_instance_id)) {
        result.push({id:"existing-"+o.userData.fdt_instance_id,slot:builtins[o.userData.fdt_instance_id],object:o});
      }
    });
    return result;
  };
  function panes() {
    const found=[];
    host().traverseVisible(o=>{
      if(o.isMesh && materialList(o).some(m=>m.name.includes('FLEX_POLYCARBONATE') || m.userData.material_key==='flex_polycarbonate' || m.userData.flexViewPane === true)) found.push(o);
    });
    return found;
  }
  function metadata(pose) {
    const cam=__CAMERA__;
    cam.position.fromArray(pose.eye);
    cam.lookAt(...pose.target);
    cam.clearViewOffset();cam.fov=pose.fov;cam.aspect=pose.width/pose.height;
    cam.near=.005;cam.far=32;cam.updateProjectionMatrix();cam.updateMatrixWorld(true);
    const projection=o=>{
      const box=__BOUNDS__(o),coords=[];
      for(const x of [box.min.x,box.max.x])for(const y of [box.min.y,box.max.y])for(const z of [box.min.z,box.max.z]){
        const v=cam.position.clone().set(x,y,z).project(cam);
        coords.push([(v.x+1)*pose.width/2,(1-v.y)*pose.height/2]);
      }
      return {world:[box.min.toArray(),box.max.toArray()],pixels:[
        Math.min(...coords.map(a=>a[0])),Math.min(...coords.map(a=>a[1])),
        Math.max(...coords.map(a=>a[0])),Math.max(...coords.map(a=>a[1]))]};
    };
    return {paneDrawables:panes().map(o=>({name:o.name,material:materialList(o).map(m=>({name:m.name,t:m.transmission||0,alpha:m.opacity,blend:m.transparent,depth:m.depthWrite,order:o.renderOrder})),...projection(o)})),
      instances:instances().map(({id,object,assetId,slot,parentId})=>{
        let meshes=0;const materials=new Map();object.traverseVisible(o=>{if(!o.isMesh)return;meshes++;for(const m of materialList(o))materials.set(m.name,{name:m.name,t:m.transmission||0,alpha:m.opacity,blend:m.transparent});});
        return {id,assetId,slot,parentId,meshes,materials:[...materials.values()],...projection(object)};
      })};
  }
  function capture({pose,hidePanes,hideIds}) {
    const hidden=[...(hidePanes?panes():[]),...instances().filter(r=>hideIds.includes(r.id)).map(r=>r.object)];
    const restore=hidden.map(o=>[o,o.visible]);
    try {
      for(const o of hidden)o.visible=false;
      return r12Proof.frame(pose);
    } finally {
      for(const [o,visible] of restore)o.visible=visible;
    }
  }
  return {metadata,capture};
})();
