"""Connect the entrance to the installed Flex's authored status and work lights."""
from pathlib import Path
from shutil import copyfile


def replace(text, before, after):
    if text.count(before) != 1:
        raise ValueError('Changed light control in staged workbench: '+before[:80])
    return text.replace(before, after, 1)


def prepare(stage):
    stage = Path(stage)
    ui = stage/'ui'
    copyfile(Path(__file__).with_name('lights.js'),ui/'arrival-lights.js')

    # The existing L key, chamber API, and robot action menu all call set().
    # An operator's first command takes ownership, even when they choose 'on'
    # while the launch animation is still dimming the current on state.
    path = stage/'lighting/rail-lights-r09.js'
    source = path.read_text()
    source = replace(source, '''  let enabled = true;
  function set(next) {
    enabled = !!next;
    for (const {lamp, material, intensity, emission} of pairs) {
      lamp.intensity = enabled ? intensity : 0;
      material.emissiveIntensity = enabled ? emission : 0;
    }
    if (spot) {spot.intensity = enabled ? spotIntensity : 0; spot.shadow.needsUpdate = true;}''',
    '''  let enabled = true, manuallySet = false;
  function dim(fraction) {
    for (const {lamp, material, intensity, emission} of pairs) {
      lamp.intensity = intensity * fraction;
      material.emissiveIntensity = emission * fraction;
    }
    if (spot) spot.intensity = spotIntensity * fraction;
  }
  function set(next) {
    manuallySet = true;
    enabled = !!next;
    dim(enabled ? 1 : 0);
    if (spot) spot.shadow.needsUpdate = true;''')
    end = '  window.flexChamberLights = {set, toggle, state:()=>enabled};'
    path.write_text(replace(source,end,end+'\n  return fraction => { if (!manuallySet) dim(fraction); };'))

    path = ui/'visual-lights.js'
    source = path.read_text()
    source = replace(source, 'doorClosed,redraw})', 'doorClosed,redraw,arrival})')
    source = replace(source, '      entry.values.status=moment(state);',
                              "      if (id==='robot') arrival?.releaseStatus();\n      entry.values.status=moment(state);")
    source = replace(source, 'else {write(materials,p.colour,p.level);animate ||= p.active;}',
        """else {
          const gain = id==='robot' && channel==='status' ? (arrival?.statusGain ?? 1) : 1;
          write(materials,p.colour,p.level*gain);animate ||= p.active;
        }""")
    path.write_text(source)

    path = ui/'app.js'
    source = path.read_text()
    source = "import {arrivalLights} from './arrival-lights.js';\nlet startupLights;\n" + source
    source = replace(source, 'installRailLights(assembly.host,lampRig,renderer,dirty,say);',
        """const dimRails=installRailLights(assembly.host,lampRig,renderer,dirty,say);
 startupLights=arrivalLights({dimRails,getDoor:()=>doorRig,redraw:dirty});""")
    source = replace(source, 'getHost:()=>assembly.host, rows:listRows, getPreview:()=>previewObj, redraw:dirty,',
        'getHost:()=>assembly.host, rows:listRows, getPreview:()=>previewObj, redraw:dirty, arrival:startupLights,')
    source = replace(source, ' visualLights?.tick(t,scene===studio);',
                     ' if(startupLights?.tick(arrival.state().elapsedMs,scene===world))dirty();\n visualLights?.tick(t,scene===studio);')
    path.write_text(source)
