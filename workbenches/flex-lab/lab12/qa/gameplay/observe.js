// Observe the same camera, hinge nodes and lights that the release submits to WebGL.
(() => {
  const audit = window.flexGameplayAudit = {frames: [], screenshots: [], regionDraws: 0, installations: []};
  const signals = window.__THREE_DEVTOOLS__ = new EventTarget();
  const round = n => Math.round(n * 10000) / 10000;
  let installedCue = null, entered = null;
  window.addEventListener('flex:deck-installed', event => {
    entered = {id:event.detail?.id, before:performance.now(), visibleFrames:0, positions:[]};
    audit.installations.push(entered);
  });
  let host, ceiling, lower, upper, pull, pullCenter, roomDoor, stateLamps, rails, spots;
  function attach(scene) {
    host = scene.getObjectByName('FLEX_LAB_DEVICE');
    if (!host) return false;
    upper = host.getObjectByName('FRONT_UPPER_DOOR_HINGE_X');
    lower = host.getObjectByName('FRONT_LOWER_DOOR_HINGE_X');
    pull = host.getObjectByName('R12_FRONT_DOOR_PULL');
    if (pull) {
      let length = 0;
      pull.traverse(n => {
        if (!n.isMesh) return;
        if (!n.geometry.boundingBox) n.geometry.computeBoundingBox();
        const box = n.geometry.boundingBox;
        const width = box.max.x - box.min.x;
        if (width > length) { length = width; pullCenter = {node:n,point:box.getCenter(n.position.clone())}; }
      });
    }
    roomDoor = scene.getObjectByName('R07_ROOM_DOOR_PIVOT');
    ceiling = scene.getObjectByName('CEILING');
    stateLamps = []; rails = {}; spots = [];
    host.traverse(n => {
      if (n.isMesh) for (const m of [].concat(n.material)) {
        const lamp = m.userData.flexVisualLamp;
        if (lamp?.kind === 'robot' && lamp.channel === 'status' && !stateLamps.includes(m)) stateLamps.push(m);
        if (m.userData.material_key === 'flex_chamber_led_diffuser') {
          rails[m.userData.railSide] = {face:m, emitter:n.children.find(c => c.isRectAreaLight)};
          for (const c of n.children) if (c.isSpotLight && !spots.includes(c)) spots.push(c);
        }
      }
    });
    scene.traverse(n => {
      if (!n.isLineSegments || n.name !== 'Engineering region outline') return;
      const original = n.onBeforeRender;
      n.onBeforeRender = function(...args) {
        audit.regionDraws++;
        return original.apply(this, args);
      };
    });
    return upper && lower && pull;
  }
  signals.addEventListener('observe', ({detail:r}) => {
    if (!r.isWebGLRenderer) return;
    const render = r.render;
    r.render = function(scene, cam, ...args) {
      const result = render.call(this, scene, cam, ...args);
      if (!scene.isScene || !cam.isPerspectiveCamera || cam.isArrayCamera || !window.flexReview?.state().ready) return result;
      if (!upper && !attach(scene)) return result;
      if (entered) {
        installedCue ??= scene.getObjectByName('Deck installation feedback');
        if (installedCue?.visible) {
          entered.visibleFrames++;
          if (entered.positions.length < 24) entered.positions.push(installedCue.position.toArray().map(round));
        } else if (entered.visibleFrames) {
          entered.expired = performance.now();
          entered = null;
        }
      }
      const now = performance.now(), world = object => object?.getWorldPosition(cam.position.clone()).toArray().map(round);
      const live = window.flexWalkControls?.state() || {};
      const row = {
        ms: round(now), splash: !document.querySelector('#startup')?.hidden,
        input: live.input || null, arrival: live.arrival?.phase || null, presentationMs:live.arrival?.elapsedMs ?? null,
        camera: cam.position.toArray().map(round), look: cam.getWorldDirection(cam.position.clone()).toArray().map(round),
        fov: round(cam.fov), upper: round(upper.rotation.x), lower: round(lower.rotation.x),
        pullOrigin:world(pull), pull:pullCenter?.node.localToWorld(pullCenter.point.clone()).toArray().map(round), roomDoor: round(roomDoor?.rotation.y || 0), exposure:r.toneMappingExposure,
        ceiling: ceiling?.visible, regionLayer:cam.layers.isEnabled(3), regionDraws:audit.regionDraws,
        status:stateLamps.map(m => [m.name, round(m.emissiveIntensity), m.emissive.getHexString()]),
        rails:Object.fromEntries(Object.entries(rails).map(([side, v]) => [side,[round(v.face.emissiveIntensity), round(v.emitter?.intensity || 0)]])),
        spots:spots.map(l => round(l.intensity)), calls:r.info.render.calls
      };
      // Capture only real rendered intro frames. Static / duplicate phases do not fill the buffer.
      const same = old => old && old.splash === row.splash && old.upper === row.upper &&
        old.lower === row.lower && old.camera.join() === row.camera.join() &&
        JSON.stringify(old.status) === JSON.stringify(row.status) && JSON.stringify(old.rails) === JSON.stringify(row.rails);
      if (audit.frames.length < 420 && (!same(audit.frames.at(-1)) || now-(audit.frames.at(-1)?.ms||0) > 450)) {
        audit.frames.push(row);
        if (window.flexGameplayCapture && !row.splash && audit.screenshots.length<48 &&
            (!audit.screenshots.length || (now-audit.screenshots.at(-1).ms>75 && !same(audit.screenshots.at(-1).row)))) {
          const canvas = document.createElement('canvas'), width = Math.min(840, r.domElement.width);
          canvas.width = width; canvas.height = Math.round(width*r.domElement.height/r.domElement.width);
          canvas.getContext('2d').drawImage(r.domElement, 0, 0, canvas.width, canvas.height);
          audit.screenshots.push({ms:row.ms,row,image:canvas.toDataURL('image/jpeg', .91).split(',')[1]});
        }
      }
      audit.current = row;
      return result;
    };
  });
})();
