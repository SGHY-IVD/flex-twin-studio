// Embedded only in QA copies. All frames use the application renderer and world.
window.flexProof = (() => {
  let adapter;
  return {
    prepare(view) {
      fly = null;
      if (!adapter) adapter = assembly.list().find(e => e.assetId.includes('shaker/opentrons_96_deep_well_adapter'))?.object;
      if (adapter && adapter.visible !== (view !== 'shaker')) {
        adapter.visible = view !== 'shaker';
        renderer.shadowMap.needsUpdate = true;
      }
      root.updateMatrixWorld(true);
    },
    bounds() {
      const bounds = n => {const b=sceneBounds(n);return [b.min.toArray(),b.max.toArray()]};
      const out = {};
      const placed = assembly.list();
      for(const row of placed) out[row.assetId] = bounds(row.object);
      for(const name of ['SHAKER_PLATFORM','FRONT_DOOR_CLEAR_PC_UPPER','DECK_PLATE','FRONT_DOOR_CLEAR_PC_LOWER']) {
        const o=root.getObjectByName(name);
        if(o)out[name]=bounds(o);
      }
      return out;
    },
    centers(id) {
      const group=assembly.list().find(e=>e.assetId.includes(id))?.object;
      const result={};
      group?.traverseVisible(n=>{if(!n.isMesh)return;const b=sceneBounds(n);result[n.name]=[b.min.toArray(),b.max.toArray()]});
      return result;
    },
    setCamera({eye,target,fov,near=.008}) {
      fly=null;
      cam.position.fromArray(eye);
      cam.lookAt(...target);
      cam.aspect=renderer.domElement.width/renderer.domElement.height;
      cam.fov=fov;cam.near=near;cam.updateProjectionMatrix();cam.updateMatrixWorld(true);
    },
    capture({format='image/png',quality=.94}={}) {
      renderer.render(world,cam);
      return renderer.domElement.toDataURL(format,quality);
    }
  };
})();
