// Browsers may omit click for a second touch while the joystick finger is held.
const controls = '#deckHudOpen,#touchAction,#nextAction,#exitWalk,#deckHud button';

export function bindSecondaryButtons(walk) {
  const presses = new Map();
  const releases = new Map();
  let legacyRelease = null;
  function controlAt(x,y) {
    return document.elementFromPoint(x,y)?.closest(controls) || null;
  }
  document.addEventListener('pointerdown', event => {
    if (event.pointerType !== 'touch') return;
    legacyRelease = null;
    for (const [id,stamp] of releases) {
      if (id===event.pointerId || event.timeStamp-stamp>700) releases.delete(id);
    }
    if (!walk.active || event.isPrimary || event.button !== 0) return;
    const button = event.target.closest?.(controls);
    if (!button || button.disabled) return;
    presses.set(event.pointerId, {
      button, x:event.clientX, y:event.clientY, start:event.timeStamp, valid:true
    });
  },true);
  document.addEventListener('pointermove',event=>{
    const press = presses.get(event.pointerId);
    if (press && (Math.hypot(event.clientX-press.x,event.clientY-press.y)>10 ||
                  controlAt(event.clientX,event.clientY)!==press.button)) press.valid=false;
  },true);
  document.addEventListener('pointerup',event=>{
    const press = presses.get(event.pointerId);
    if (!press) {
      if (event.pointerType==='touch' && event.isPrimary) legacyRelease=null;
      return;
    }
    presses.delete(event.pointerId);
    releases.set(event.pointerId,event.timeStamp);
    legacyRelease=event.timeStamp;
    if (!press.valid || !walk.active || press.button.disabled ||
        event.timeStamp-press.start>650 || controlAt(event.clientX,event.clientY)!==press.button) return;
    press.button.click();
  },true);
  document.addEventListener('pointercancel',event=>presses.delete(event.pointerId),true);
  // A browser that also emits a trusted compatibility click must not execute the
  // same command twice or deliver that click to the newly opened dialog.
  document.addEventListener('click',event=>{
    if (!event.isTrusted) return;
    const stamp = releases.get(event.pointerId);
    const same = event.pointerType==='touch' && stamp!==undefined && event.timeStamp-stamp<=700;
    const legacy = !event.pointerType && event.detail>0 && event.sourceCapabilities?.firesTouchEvents &&
      legacyRelease!==null && event.timeStamp-legacyRelease<=700;
    if (same || legacy) {
      event.preventDefault();
      event.stopImmediatePropagation();
      releases.delete(event.pointerId);
      legacyRelease=null;
    }
  },true);
  function reset() {presses.clear();releases.clear();legacyRelease=null;}
  window.addEventListener('blur',reset);
  document.addEventListener('visibilitychange',()=>{if(document.hidden)reset();});
}
