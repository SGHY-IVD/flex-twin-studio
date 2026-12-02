// Passive camera/door evidence from Three's standard renderer observer.
(() => {
  const audit = window.arrivalAudit = {frames:[],events:[],requests:0};
  const devtools = window.__THREE_DEVTOOLS__ = new EventTarget();
  const nativeLock = HTMLCanvasElement.prototype.requestPointerLock;
  if (nativeLock) HTMLCanvasElement.prototype.requestPointerLock = function(...args) {
    audit.requests++;
    return nativeLock.apply(this,args);
  };
  devtools.addEventListener('observe', event => {
    const renderer = event.detail;
    if (!renderer.isWebGLRenderer) return;
    const render = renderer.render;
    renderer.render = function(s,c,...rest) {
      if (window.flexWalkControls && c.isPerspectiveCamera && !c.isArrayCamera &&
          s.getObjectByName('FRONT_UPPER_DOOR_HINGE_X') && audit.frames.length<160) {
        const state = flexWalkControls.state();
        audit.frames.push({mode:state.mode, input:state.input, y:c.position.y,
          phase:state.arrival.phase, splash:document.body.hasAttribute('data-startup'),
          door:flexReview.state().doorProgress});
      }
      return render.call(this,s,c,...rest);
    };
  });
  window.addEventListener('flex:arrival', e => {
    audit.events.push({...e.detail,splash:document.body.hasAttribute('data-startup')});
  });
})();
