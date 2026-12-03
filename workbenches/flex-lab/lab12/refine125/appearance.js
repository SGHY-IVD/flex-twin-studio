import palettes from './paint-palettes.json';

export function installPaintPicker(select, getRoots, redraw) {
  const byId = new Map(palettes.map(p => [p.id, p]));
  for (const p of palettes) select.add(new Option(p.label, p.id));
  let active = byId.get('factory');

  function apply(root) {
    const seen = new Set();
    root?.traverse(object => {
      if (!object.isMesh) return;
      for (const material of [].concat(object.material)) {
        if (seen.has(material)) continue;
        seen.add(material);
        const rgb = active.linearColors[material.userData.fdt_material_token];
        if (rgb && material.color) material.color.fromArray(rgb);
      }
    });
  }

  select.addEventListener('change', () => {
    active = byId.get(select.value) || byId.get('factory');
    for (const root of getRoots()) apply(root);
    redraw();
  });
  return apply;
}
