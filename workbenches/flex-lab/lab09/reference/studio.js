// A reference light for comparing swatches in single-object inspection.
export function referenceStudio(T, renderer, studio, lamp, button, redraw) {
  let active = false;
  let inspection = false;
  const original = {
    tone: renderer.toneMapping, exposure: renderer.toneMappingExposure,
    background: studio.background.clone(), color: lamp.color.clone(),
    intensity: lamp.intensity, position: lamp.position.clone()
  };
  function apply() {
    const on = inspection && active;
    renderer.toneMapping = on ? T.LinearToneMapping : original.tone;
    renderer.toneMappingExposure = on ? 1.03 : original.exposure;
    studio.background.copy(on ? new T.Color(0xffffff) : original.background);
    lamp.color.copy(on ? new T.Color(0xffffff) : original.color);
    lamp.intensity = on ? 1.55 : original.intensity;
    if (on) lamp.position.set(2.1, 2.9, 2.2);
    else lamp.position.copy(original.position);
    button.hidden = !inspection;
    button.setAttribute('aria-pressed', String(on));
  }
  button.addEventListener('click', () => {
    active = !active;
    apply();
    redraw();
  });
  return inStudio => {
    if (inspection === inStudio) return;
    inspection = inStudio;
    apply();
  };
}
