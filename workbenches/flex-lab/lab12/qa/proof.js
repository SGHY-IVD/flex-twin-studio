// Added to a temporary copy of the release solely for deterministic camera access.
window.r12Proof = (() => {
  const root = () => __ROOT__;
  const camera = __CAMERA__;
  const renderer = () => __RENDERER__;
  const inspect = () => __PREVIEW__;
  const rig = () => __DOOR__;
  const bounds = o => {
    const box = __BOUNDS__(o);
    return [box.min.toArray(), box.max.toArray()];
  };
  function frame({eye, target, fov, width, height, materialLight, tile}) {
    const r = renderer();
    const parent = (window.flexReview.state().preview ? inspect() : root()).parent;
    const w = tile ? tile[2] : width, h = tile ? tile[3] : height;
    if (r.domElement.width !== w || r.domElement.height !== h) r.setSize(w,h,false);
    camera.position.fromArray(eye);
    camera.lookAt(...target);
    camera.fov = fov;
    camera.aspect = width / height;
    camera.near = .005;
    camera.far = 32;
    if (tile) camera.setViewOffset(width,height,...tile);
    else camera.clearViewOffset();
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld(true);
    const formerEnv = parent.environmentIntensity;
    if (materialLight) parent.environmentIntensity = .83;
    r.render(parent,camera);
    const result = {image:r.domElement.toDataURL('image/png').split(',')[1], exposure:r.toneMappingExposure,
            environmentIntensity:parent.environmentIntensity, calls:r.info.render.calls,
            eye:camera.position.toArray(), direction:camera.getWorldDirection(camera.position.clone()).toArray(),
            fov:camera.fov, size:[r.domElement.width,r.domElement.height],toneMapping:r.toneMapping,
            lights:parent.children.filter(o=>o.isLight).map(o=>({type:o.type,power:o.intensity,color:o.color.getHexString(),pos:o.position.toArray()}))};
    parent.environmentIntensity=formerEnv;
    return result;
  }
  function nodes(pattern, useActive=false) {
    const result=[];
    const graph = (useActive && inspect()) || root();
    graph.updateMatrixWorld(true);
    const filter=new RegExp(pattern,'i');
    graph.traverse(o=>{
      const name=o.userData.fdt_source_node_name || o.name;
      if (!filter.test(name)) return;
      const b=bounds(o);
      // Some anchors have no renderable descendants. Preserve their position separately.
      result.push({name, world:o.matrixWorld.toArray(), bounds:b,
                   visible:o.visible,parent:o.parent?.name || ''});
    });
    return result;
  }
  function doorSeries(pose,duration) {
    const d=rig();
    if (d.open) { d.toggle();d.tick(performance.now()+duration+20); }
    const result=[];
    const record=phase=>{
      const rendered=frame(pose);
      const parts=nodes('^(FRONT_(UPPER|LOWER)_DOOR_HINGE_X|FRONT_DOOR_CLEAR_PC_(UPPER|LOWER)|R12_FRONT_DOOR_PULL)$');
      result.push({phase,progress:d.progress??null,parts,...rendered});
    };
    record(0);
    const start=performance.now();
    d.toggle();
    for(const phase of [.5,1]){d.tick(start+duration*phase+(phase===1?3:0));record(phase);}
    d.toggle();d.tick(performance.now()+duration+20);
    return result;
  }
  return {frame,nodes,doorSeries};
})();
