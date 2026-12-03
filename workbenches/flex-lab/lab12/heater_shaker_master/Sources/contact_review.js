// Add the inspection views to the previous release's offline viewer.
// The optional reference objects belong to the viewer, never to either module GLB.
function startContactReview(start, presets, addMotion, Loader) {
  presets.slotTop = {dir:[-.012,1,.008], up:[0,0,1], center:[.064,.019,-.043], width:.182, height:.117, distance:.36, subject:'body'};
  presets.slotEnd = {dir:[.20,1,.12], up:[1,0,0], center:[.127,.019,-.043], width:.105, height:.057, distance:.19, subject:'body'};
  presets.loadedContact = {dir: [.42,.96,.68], up:[0,1,0], center:[.066,.024,-.043], width:.165, height:.109, distance:.235, subject:'body', loaded:true};
  presets.wingContact = {dir: [.015,1,.016], up:[1,0,0], center:[.128,.031,-.043], width:.098, height:.046, distance:.15, subject:'body', loaded:true};

  function attach(slots, redraw) {
    const motion = addMotion(slots, redraw);
    const groups = slots.map(slot => {
      const platform = slot.model.getObjectByName('SHAKER_PLATFORM');
      platform.updateWorldMatrix(true, false);
      return {platform, restInverse: platform.matrixWorld.clone().invert(), objects: []};
    });
    let loading, active = false;
    async function loadReferences() {
      const source = JSON.parse(document.querySelector('#plate-refs').textContent);
      const loader = new Loader();
      for (const asset of source) {
        const bytes = Uint8Array.from(atob(asset.data), c => c.charCodeAt(0));
        const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
        const {scene} = await loader.parseAsync(await new Response(stream).arrayBuffer(), '');
        for (const group of groups) {
          const mesh = scene.clone(true);
          mesh.position.add({x:asset.offset[0], y:asset.offset[1], z:asset.offset[2]});
          mesh.updateMatrix();
          mesh.applyMatrix4(group.restInverse);
          mesh.visible = active;
          group.platform.add(mesh);
          group.objects.push(mesh);
        }
      }
      document.querySelector('main').dataset.referenceStatus = 'ready';
      redraw();
    }
    return {
      selectSubject(subject, spec) {
        motion.selectSubject(subject, spec);
        active = Boolean(spec.loaded);
        if (active && !loading) loading = loadReferences().catch(error => {
          const out = document.querySelector('main output');
          out.hidden = false;
          out.textContent = '板件参考模型读取失败。' + error.message;
        });
        for (const group of groups) for (const mesh of group.objects) mesh.visible = active;
      }
    };
  }
  start({presets, bodyName:'MODULE_BODY', caddyName:'CADDY', attachMotion:attach});
}
