// The portable GLB clip also drives the installed room and single-model preview.
export function bindFrontDoor(scene, clips, redraw, shadowChanged, finished) {
  const upper = scene.getObjectByName('FRONT_UPPER_DOOR_HINGE_X');
  const spec = upper?.userData?.fdt_front_door;
  if (!spec) return null;
  const clip = clips.find(c => c.name === spec.openClip);
  const tracks = [upper, scene.getObjectByName(spec.lower)].map(node => {
    const track = clip?.tracks.find(t => t.name === node?.name + '.quaternion');
    if (!track) throw Error('前门模型缺少铰链动画');
    return {node, sample:track.createInterpolant()};
  });
  let progress = 0, start = 0, from = 0, end = 0, moving = false;
  const rig = {
    node:upper,
    get open(){return end === 1;},
    get closed(){return !moving && progress === 0;},
    get progress(){return progress;},
    get duration(){return clip.duration;},
    toggle(){
      const now = performance.now();
      if (moving) rig.tick(now);
      from = progress;
      end = end === 1 ? 0 : 1;
      moving = from !== end;
      start = now;
      redraw();
    },
    tick(now){
      if (!moving) return false;
      const step = Math.max(0, now-start)/(1000*clip.duration);
      progress = from < end ? Math.min(end,from+step) : Math.max(end,from-step);
      for (const {node,sample} of tracks) node.quaternion.fromArray(sample.evaluate(progress * clip.duration));
      moving = progress !== end;
      shadowChanged?.();
      if (!moving) finished?.();
      return true;
    }
  };
  return rig;
}
