// Every displayed pose uses one clock, including the installed door tracks and lamp gains.
const fallHeight = .18, bounceHeight = .012;
const impact = 532, landed = 760, settled = 2400;
// A heavily delayed GPU can finish in six more presented frames. Preserve the impact,
// rebound and breathing crest at which the door is already visibly opening.
const milestones = [320, impact, 646, 980, 1340, settled];

export function createArrival({camera, door, redraw}) {
  const preference = matchMedia('(prefers-reduced-motion: reduce)');
  let phase = 'unarmed', reducedMotion = false, started = 0, elapsedMs = 0, offset = 0, automatic = 0;
  const state = () => ({phase, reducedMotion, elapsedMs, eyeOffset:offset, doorOpens:automatic});
  function signal(value) {
    phase = value;
    window.dispatchEvent(new CustomEvent('flex:arrival', {detail:state()}));
  }
  function setOffset(value) {
    camera.position.y += value - offset;
    offset = value;
  }
  function land() {
    setOffset(0);
    const rig = door();
    if (!rig || rig.changes !== 0) {signal('cancelled');return;}
    signal('landed');
    if (phase !== 'landed' || rig.changes !== 0) {
      if (phase === 'landed') signal('cancelled');
      return;
    }
    automatic++;
    rig.openForArrival(() => elapsedMs, landed);
  }
  function observeDoor() {
    if (phase !== 'landed') return;
    const rig = door();
    if (!rig.open || rig.changes > automatic) signal('cancelled');
    else if (rig.progress === 1) signal('door-open');
  }
  function settle() {
    if (!['start','landed','door-open'].includes(phase)) return;
    elapsedMs = settled;
    if (phase === 'start') land();
    const rig = door();
    if (phase === 'landed' && rig.changes === automatic) rig.tick(performance.now());
    observeDoor();
    redraw();
  }
  document.addEventListener('visibilitychange', () => {if (document.hidden) settle();});
  preference.addEventListener('change', () => {
    if (preference.matches) {reducedMotion = true;settle();}
  });
  return {
    arm() {
      if (phase !== 'unarmed') return;
      reducedMotion = preference.matches;
      setOffset(reducedMotion ? 0 : fallHeight);
      phase = 'armed';
    },
    start() {
      if (phase !== 'armed') return;
      started = performance.now();
      signal('start');
      if (reducedMotion || document.hidden) settle();
      redraw();
    },
    tick(now) {
      if (!['start','landed','door-open'].includes(phase) || elapsedMs >= settled) return;
      const target = Math.max(elapsedMs, Math.min(settled, now - started));
      const remaining = target - elapsedMs;
      const checkpoint = milestones.find(t => t > elapsedMs) ?? settled;
      // At ordinary rates this follows wall time. Under load the clock presents a
      // critical pose before catching up, instead of scheduling hundreds of late frames.
      elapsedMs = Math.min(checkpoint, elapsedMs + (remaining > 500 ? remaining : Math.min(remaining,150)));
      if (phase === 'start') {
        if (elapsedMs >= landed) land();
        else if (elapsedMs <= impact) setOffset(fallHeight * (1 - (elapsedMs/impact) ** 2));
        else setOffset(bounceHeight * Math.sin(Math.PI * (elapsedMs-impact)/(landed-impact)));
      }
      if (elapsedMs < settled) redraw();
    },
    observeDoor,
    cancel() {
      if (!['start','armed','landed','door-open'].includes(phase) || elapsedMs >= settled) return;
      if (phase === 'landed') door()?.releaseArrivalClock();
      setOffset(0);
      signal('cancelled');
    },
    state
  };
}
