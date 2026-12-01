"""Bind dynamic receiver and shadow-map behaviour to a writable workbench copy."""
from pathlib import Path
from shutil import copyfile

HERE = Path(__file__).resolve().parent


def replace(text, before, after):
    if text.count(before) != 1:
        raise ValueError('Unexpected workbench source around ' + before[:70])
    return text.replace(before, after, 1)


def prepare(lab_path):
    ui = Path(lab_path) / 'ui'
    copyfile(HERE/'updates.js', ui/'shadow-updates.js')
    p = ui/'rendering.js'
    text = p.read_text()
    text = replace(text, "o.receiveShadow=!pane&&!materials.some(m=>/TIP_PP/.test(m.name));",
                   "o.receiveShadow=!pane;")
    p.write_text(text)
    p = ui/'app.js'
    text = "import {shadowUpdates} from './shadow-updates.js';\nlet dynamicShadows;\n" + p.read_text()
    text = replace(text, ',clock={last:0}', '')
    text = replace(text, 'const dt=Math.min(.12,(t-(clock.last||t))/1000);clock.last=t;', '')
    text = replace(text, 'lampRig=roomLights(world);', 'lampRig=roomLights(world);dynamicShadows=shadowUpdates(renderer,lampRig);')
    text = replace(text, 'renderer.render(scene,cam);', "if(scene===world)dynamicShadows?.prepareFrame();\n renderer.render(scene,cam);")
    text = replace(text, "if(act){renderer.shadowMap.needsUpdate=true;act.mixer.update(dt);if(t>=act.until){act.mixer.update(.2);act=null;$('#play').textContent='播放';}}",
                   """if (act) {
   const elapsed = Math.max(0,(t - act.start) / 1000);
   act.mixer.setTime(Math.min(elapsed, act.duration));
   if (scene === world) dynamicShadows.invalidate();
   if (elapsed >= act.duration) { act = null; $('#play').textContent = '播放'; }
 }""")
    text = replace(text, "act={mixer,until:performance.now()+clip.duration*1000+20}", "act={mixer,start:performance.now(),duration:clip.duration}")
    text = replace(text, 'toggle(){r.open=!r.open;f={start:',
                   """toggle(){r.open=!r.open;
   let casts=false; node.traverseVisible(o=>{if(o.isMesh && o.castShadow)casts=true;});
   f={casts,start:""")
    text = replace(text, 'renderer.shadowMap.needsUpdate=true;if(k===1)f=null;',
                   "if(f.casts)dynamicShadows.invalidate(r===roomDoor ? 'room-door' : 'all');if(k===1)f=null;")
    text = replace(text, 'movers.forEach(o=>g.attach(o));',
                   """movers.forEach(o=>{
   g.attach(o);
   const materials=Array.isArray(o.material)?o.material:[o.material];
   o.castShadow=materials.every(m=>!m.transparent && !(m.transmission>.6));
 });""")
    text = replace(text, 'updateChamber?.();renderer.shadowMap.needsUpdate=true;', 'updateChamber?.();dynamicShadows.invalidate();')
    p.write_text(text)
