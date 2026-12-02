"""Calibrate the assembled room and inspection rig in the staged workbench before bundling."""
from pathlib import Path

import numpy as np
from PIL import Image


def patch(file, replacements):
    text = file.read_text()
    for before, after in replacements:
        if text.count(before) != 1:
            raise ValueError(f'Unexpected {file.name} near {before!r}')
        text = text.replace(before, after)
    file.write_text(text)


def white_balance_bounce(image):
    # The irradiance atlas contains illumination only. Decode its sRGB storage
    # before adjusting low-frequency spill and preserve local luminance/shadows.
    rgb = np.asarray(Image.open(image).convert('RGB'), dtype=np.float32) / 255
    linear = np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)
    y = linear @ np.array([.2126, .7152, .0722], dtype=np.float32)
    balanced = y[..., None] + .37 * (linear - y[..., None])
    srgb = np.where(balanced <= .0031308, 12.92 * balanced, 1.055 * balanced ** (1/2.4) - .055)
    Image.fromarray(np.rint(np.clip(srgb, 0, 1) * 255).astype(np.uint8)).save(image)


def prepare(stage):
    stage = Path(stage)
    ui = stage/'ui'
    lighting = stage/'lighting'
    patch(ui/'app.js', [
        ('T.AgXToneMapping;renderer.toneMappingExposure=.89', 'T.NeutralToneMapping;renderer.toneMappingExposure=.84'),
        ('world.environmentIntensity=.52', 'world.environmentIntensity=.31'),
        ('new T.DirectionalLight(0xfff8e9,1.12)', 'new T.DirectionalLight(0xfffcf5,1.02)'),
        ('sl.position.set(-2,3,3)', 'sl.position.set(2.2,3,2.4)'),
        ('studio.environmentIntensity=.83', 'studio.environmentIntensity=.68'),
        ("studio.background=new T.Color('#b8c3be')", "studio.background=new T.Color('#aeb4b2')"),
    ])
    patch(lighting/'direct.js', [
        ('new Color(1,.966,.899),3.6', 'new Color(1,.981,.951),3.15'),
        ('new Color(.79,.89,1),.83', 'new Color(.88,.94,1),1.04'),
        ('new Color(.79,.89,1),.92', 'new Color(.88,.94,1),.78'),
    ])
    patch(lighting/'bind.js', [
        ('copy.lightMapIntensity = Math.PI * layout.colorScale;',
         'copy.lightMapIntensity = Math.PI * layout.colorScale * .64;'),
    ])
    white_balance_bounce(lighting/'baked/indirect.png')
    # The manufacturer's comparison mode uses the same studio HDR level as the
    # previous reference rig; returning to the normal inspector restores its fill.
    patch(ui/'reference-studio.js', [
        ('intensity: lamp.intensity, position:', 'intensity: lamp.intensity, env: studio.environmentIntensity, position:'),
        ('    lamp.color.copy(on ?', '    studio.environmentIntensity = on ? .83 : original.env;\n    lamp.color.copy(on ?'),
    ])
    # The enclosure's baked capture was taken with the installed host at y=1.039 m.
    # Move its volume as well as the glass capture position with the instrument.
    # The room bounds used for the glass reflections belong to the stationary room.
    patch(lighting/'local-reflections.js', [
        ('  const checked = new WeakSet()', '''  const mount = host.getWorldPosition(new Vector3());
  const rise = mount.y - 1.039;
  const shifted = p => [p[0],p[1] + rise,p[2]];
  probes = {
    chamber: {origin: shifted(probes.chamber.origin), box: probes.chamber.box.map(shifted)},
    glass: {origin: shifted(probes.glass.origin), box: probes.glass.box}
  };
  const checked = new WeakSet()'''),
    ])
    # The luminous strips and the spot emitter are already attached to their face meshes.
    # Attach the beam target with its authored room XZ and host-relative height.
    patch(lighting/'rail-lights-r09.js', [
        ('      object.add(spot);', '''      spot.target.position.y += host.getWorldPosition(new Vector3()).y - 1.039;
      host.attach(spot.target);
      object.add(spot);'''),
    ])
