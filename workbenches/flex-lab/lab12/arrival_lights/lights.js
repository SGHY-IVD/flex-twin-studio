// Only the installed Flex participates in the entrance. The control state and
// authored lamp levels stay with their original rail/status controllers.
const weak = .08;
const peak = 1.80;
const peakTime = 980;
const endTime = 2400;

function smooth(x) {
  const t = Math.max(0, Math.min(1,x));
  return t*t*(3-2*t);
}

export function arrivalLights({dimRails, getDoor, redraw}) {
  const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
  let status = weak, rail = weak, started = false;
  let statusDone = false, railsDone = false, opening = false;

  function setRail(value) {
    rail = value;
    dimRails?.(value);
  }
  function detachIfDone() {
    if (!statusDone || !railsDone) return;
    window.removeEventListener('flex:arrival', onPhase);
    motion.removeEventListener('change', onPreference);
  }
  function finish() {
    statusDone = railsDone = true;
    status = 1;
    setRail(1);
    detachIfDone();
  }
  function onPreference() {
    if (motion.matches) { finish(); redraw(); }
  }
  function onPhase({detail}) {
    if (!detail) return;
    if (detail.reducedMotion || motion.matches || detail.phase === 'cancelled') {
      finish(); redraw(); return;
    }
    if (detail.phase === 'start') {
      started = true;
    } else if (detail.phase === 'landed') {
      opening = true;
    } else if (detail.phase === 'door-open') {
      railsDone = true;
      setRail(1);
      detachIfDone();
    }
    redraw();
  }
  // The first room frame is rendered under the startup overlay. Set the weak
  // initial levels before it is painted, including on a slow asset load.
  if (motion.matches) {
    finish();
  } else {
    setRail(weak);
    window.addEventListener('flex:arrival', onPhase);
    motion.addEventListener('change', onPreference);
  }
  return {
    get statusGain(){ return status; },
    releaseStatus() { status = 1; statusDone = true; detachIfDone(); },
    tick(elapsed, inRoom) {
      if (!started || (statusDone && railsDone)) return false;
      if (!inRoom) { finish(); return false; }
      let animate = false;
      if (!statusDone) {
        // Use the same presented-frame clock as the drop and physical door.
        // A delayed GPU frame must not skip directly over the breathing crest.
        if (elapsed < peakTime) {
          status = weak + (peak-weak)*smooth(elapsed/peakTime);
        } else {
          status = peak + (1-peak)*smooth((elapsed-peakTime)/(endTime-peakTime));
        }
        statusDone = elapsed >= endTime;
        animate = !statusDone;
      }
      if (opening && !railsDone) {
        const progress = getDoor()?.progress ?? 1;
        const next = weak + (1-weak)*smooth(progress);
        if (next !== rail) setRail(next);
        if (progress >= 1) railsDone = true;
        // The door rig schedules its frames; the light needs no second timer.
      }
      detachIfDone();
      return animate;
    }
  };
}
