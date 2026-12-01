"""Apply the R09 navigation and scene interaction overlay to a staged workbench."""
from pathlib import Path
from shutil import copyfile

HERE = Path(__file__).resolve().parent


def replace_once(text, before, after):
    if text.count(before) != 1:
        raise ValueError("Unexpected workbench source around " + before[:75])
    return text.replace(before, after, 1)


def prepare(lab_path):
    """Install the overlay into a fresh, writable copy of the R08 lab08 directory."""
    ui = Path(lab_path) / 'ui'
    for name in ('walk-input.js', 'scene-focus.js'):
        copyfile(HERE / name, ui / name)
    nav = (ui / 'navigation.js').read_text()
    start, end = nav.index(' constructor('), nav.index(' bind(room)')
    nav = ("import {bindWalkInput} from './walk-input.js';\n" + nav[:start] + """
 constructor(camera, canvas, options) {
   this.camera = camera;
   this.canvas = canvas;
   this.redraw = options.redraw;
   this.active = false;
   this.keys = new Set();
   this.obstacles = [];
   this.raf = this.last = 0;
   this.input = bindWalkInput(this, options);
 }
""" + nav[end:])
    nav = replace_once(nav, ",angles=new T.Euler(0,0,0,'YXZ')", "")
    nav = replace_once(nav, 'this.drag=null;', 'this.input.leave();')
    (ui / 'navigation.js').write_text(nav)

    app = (ui / 'app.js').read_text()
    app = "import {sceneFocus} from './scene-focus.js';\nlet immersiveFocus;\n" + app
    app = replace_once(app, 'renderer.render(scene,cam);', "if(mode==='walk')immersiveFocus?.refresh();\n renderer.render(scene,cam);")
    app = replace_once(app, 'function setGrids(){', """function setGrids(){
 document.body.classList.toggle('immersive', mode === 'walk');
 if (mode !== 'walk') immersiveFocus?.clear();
 $('#walkHelp').textContent = document.body.classList.contains('touch-walk')
   ? '滑动转向 · 轻点选择准星处部件' : 'WASD 移动 · 鼠标转向 · 左键选择 · E 操作 · L 工作灯 · Esc 退出';
 """)
    app = replace_once(app, '拖动鼠标转头 · 单击选取 · E 选取准星处物件', '鼠标转向 · 左键选择 · E 操作 · L 工作灯 · Esc 退出')
    app = replace_once(app, 'walk.enter();clearPick();setGrids();dirty();', """walk.enter();
 if (doorRig?.node) cam.lookAt(sceneBounds(doorRig.node).getCenter(new T.Vector3()));
 clearPick();
 walk.input.enter();
 setGrids();
 resize();
 dirty();""")
    p = app.index(' walk=new Walk(')
    q = app.index('\n assembly=', p)
    app = app[:p] + """ walk = new Walk(cam,canvas,{
   redraw: dirty, select: () => immersiveFocus.choose(), use: () => immersiveFocus.use(),
   exit: () => { if(mode === 'walk') moveShot('device',false); },
   rejected: () => { moveShot('device',false); say('鼠标未锁定。点击「第一人称」重试，或使用环视。'); }
 });
 walk.bind(root);initDoors();""" + app[q:]
    app = replace_once(app, ' const chamberBytes=', """ immersiveFocus = sceneFocus({
   world, camera: cam, root, resolveTarget: sceneTarget,
   titleFor: m => m.title + (m.entry?.slot ? ' · ' + fixtureLabel(m.assetId,m.entry.slot) : ''),
   onSelect: m => { if (m) select(m.assetId, m.entry?.id || null, false); dirty(); },
   actionFor: m => m.rig ? (m.rig.open ? '关闭' : '打开') : clipNames[sceneClip(m)] || sceneClip(m),
   onUse: m => {
     if (m.rig) { m.rig.toggle(); return; }
     const clip = sceneClip(m);
     if (clip) { $('#clip').value = clip; play(); }
   }
 });
 const chamberBytes=""")
    app = replace_once(app, 'function pick(x,y)', """function sceneTarget(mesh) {
 const entry = assembly.owner(mesh);
 if (entry) return {entry, assetId:entry.assetId, title:lookup.get(entry.assetId)?.title || entry.label, object:entry.object};
 const meta = metadata(mesh);
 if (!meta?.rig) return null;
 for (let n = mesh; n; n = n.parent) {
   if (n === meta.rig.node) return {...meta, object:n};
   if (n.userData.fdt_role === 'device_assembly') return {assetId:deviceId, title:'Flex 主机', object:n};
 }
 return null;
}
function sceneClip(meta) {
 const e = meta.entry;
 if (!e) return '';
 const root = e.animationRoot || e.object;
 if (meta.assetId.endsWith('/flex_thermocycler_module_v2') && Number.isFinite(root.getObjectByName('HEATED_LID_HINGE')?.userData.fdt_open_angle_deg)) return 'thermalLid';
 const clips = e.clips || root.animations || [];
 return (lookup.get(meta.assetId)?.clips || []).find(name => clips.some(c => c.name === name)) || '';
}
function pick(x,y)""")
    app = replace_once(app, 'function bindUI(){', """function bindUI(){
 $('#exitWalk').onclick = () => moveShot('device',false);""")
    app = replace_once(app, 'state:()=>({revision:', 'state:()=>({immersive:mode===\'walk\'?{input:walk.input.state,...immersiveFocus.inspect()}:null,revision:')
    (ui / 'app.js').write_text(app)

    html = (ui / 'index.html').read_text()
    html = replace_once(html, '<div id="pad"', """<div id="walkHelp"></div><button type="button" id="exitWalk">退出漫游</button><button type="button" id="touchAction" hidden></button>
<div id="pad" """.rstrip())
    (ui / 'index.html').write_text(html)
    with (ui / 'style.css').open('a') as css:
        css.write('\n' + (HERE / 'immersive.css').read_text())
    # Release pointer capture before returning to the catalogue in the offline smoke test.
    qa = Path(lab_path) / 'qa' / 'browser.py'
    if qa.is_file():
        original = "page.locator('[data-mode=orbit]').click()"
        smoke = replace_once(qa.read_text(), original, "page.keyboard.press('Escape');wait(\"flexReview.state().mode === 'orbit'\")")
        smoke = replace_once(smoke, "page.keyboard.down('w');page.wait_for_timeout(350)",
                             "wait('document.pointerLockElement');page.keyboard.down('w');page.wait_for_function('start => flexReview.state().pos.some((v,i) => Math.abs(v-start[i]) > .001)', arg=start)")
        qa.write_text(smoke)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('lab_path', type=Path)
    prepare(parser.parse_args().lab_path)
