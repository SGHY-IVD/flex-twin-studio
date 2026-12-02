"""Install first-person arrival after the startup screen and the existing door rig."""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def change(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Expected one arrival integration point: {old!r}")
    return text.replace(old, new)


def prepare(stage):
    ui = Path(stage) / "ui"
    (ui / "arrival.js").write_text((HERE / "arrival.js").read_text())

    page = ui / "index.html"
    text = change(page.read_text(), "        mark('interactive');", """        mark('interactive');
        window.dispatchEvent(new Event('flex:workbench-ready'));""")
    page.write_text(text)

    focus = ui / "scene-focus.js"
    focus.write_text(change(focus.read_text(), "    refresh, choose, use,",
                            "    refresh, choose, use, target:() => scan(),"))

    door = ui / "front-door.js"
    text = door.read_text()
    text = change(text, "  const rig = {", """  let changes = 0, presentationClock = null;
  const rig = {
    get changes(){return changes;},
    releaseArrivalClock() {
      if (!presentationClock) return;
      const age = Math.max(0, presentationClock() - start);
      presentationClock = null;
      start = performance.now() - age;
    },
    openForArrival(clock, startTime) {
      if (changes !== 0 || end !== 0) return;
      rig.toggle();
      presentationClock = clock;
      start = startTime;
    },""")
    text = change(text, "    toggle(){", "    toggle(){\n      changes++;")
    text = change(text, "      from = progress;", "      presentationClock = null;\n      from = progress;")
    text = change(text, "      const step = Math.max(0, now-start)",
                  "      const step = Math.max(0, (presentationClock ? presentationClock() : now)-start)")
    door.write_text(text)

    walk = ui / "walk-input.js"
    text = change(walk.read_text(), "  function turn(dx, dy)", (HERE / "input-capture.js").read_text()+"\n  function turn(dx, dy)")
    text = change(text, "if (walk.active && state === 'pending') rejected();", """if (walk.active && state === 'pending') {
      park('waiting');
      rejected();
    }""")
    text = change(text, "if (!walk.active || state === 'idle')", "if (!walk.active || !['locked','pending'].includes(state))")
    text = change(text, "      state = 'locked';", "      setState('locked');")
    text = change(text, "    } else if (state === 'locked') {\n      exit();", """    } else if (state === 'locked') {
      if (document.hidden || !document.hasFocus()) pauseOnBlur();
      else exit();""")
    begin = text.index("  window.addEventListener('blur'")
    end = text.index("  canvas.addEventListener('pointerdown'",begin)
    text = text[:begin] + """  window.addEventListener('blur', pauseOnBlur);
  document.addEventListener('visibilitychange', () => {if (document.hidden) pauseOnBlur();});
  canvas.addEventListener('click', e => {
    if (!walk.active || e.button !== 0) return;
    if (state === 'waiting') capture();
    else if (state === 'locked') select();
  });

""" + text[end:]
    begin = text.index("    enter() {")
    end = text.index("    get state()",begin)
    text = text[:begin] + """    enter(captureNow = true) {
      if (state === 'locked') return;
      resume(captureNow);
    },
    suspend() {if (walk.active) park('suspended');},
    resume({capture:now = false} = {}) {if (state === 'suspended') resume(now);},
    leave() {park('idle');},
""" + text[end:]
    text = change(text, "export function bindWalkInput(walk, { select, use, exit, rejected })",
                  "export function bindWalkInput(walk, { select, use, exit, rejected, clearFocus })")
    text = change(text, "    state = value;\n    document.body",
                  "    state = value;\n    if (value !== 'locked' && value !== 'touch') clearFocus?.();\n    document.body")
    walk.write_text(text)
    app = ui / "app.js"
    text = "import {createArrival} from './arrival.js';\n" + app.read_text()
    begin = text.index(" $('#walkHelp').textContent =")
    end = text.index(" document.querySelectorAll('[data-mode]')",begin)
    text = text[:begin] + text[end:]
    anchors = [
        ("const bagKey=", """const arrival = createArrival({camera:cam,door:()=>doorRig,redraw:dirty});
window.addEventListener('flex:workbench-ready',()=>arrival.start(),{once:true});
window.flexWalkControls = {
  suspend:()=>walk?.input.suspend(),
  resume:options=>walk?.input.resume(options),
  target:()=>mode === 'walk' ? immersiveFocus?.target() || null : null,
  state:()=>({mode,input:walk?.input.state || 'idle',regions:cam.layers.isEnabled(regionLayer),arrival:arrival.state()})
};
const bagKey="""),
        ("if(doorRig?.tick(t)|roomDoor?.tick(t)|previewDoor?.tick(t))dirty();", """arrival.tick(t);
 if(doorRig?.tick(t)|roomDoor?.tick(t)|previewDoor?.tick(t))dirty();
 arrival.observeDoor();"""),
        ("if(mode==='walk')immersiveFocus?.refresh();",
         "if(mode==='walk' && ['locked','touch'].includes(walk.input.state))immersiveFocus?.refresh();"),
        ("const prev=mode;mode='orbit';scene=world;", "arrival.cancel();const prev=mode;mode='orbit';scene=world;"),
        ("return;}fly=null;dropPreview();walk.leave();", "return;}arrival.cancel();fly=null;dropPreview();walk.leave();"),
        ("function enterWalk(){if(!ready)return;", """function enterWalk(opening=false){if(!ready)return;
 if(!opening)arrival.cancel();"""),
        (" walk.input.enter();", " if(opening)arrival.arm();\n walk.input.enter(!opening);"),
        ("if(!ready||!id)return;walk.leave();fly=null;", "if(!ready||!id)return;arrival.cancel();walk.leave();fly=null;"),
        ("if(e.code==='Escape'&&!e.target.matches('input,select'))", "if(e.code==='Escape'&&!e.defaultPrevented&&walk?.input.state!=='suspended'&&!e.target.matches('input,select'))"),
        ("redraw: dirty, select: () => immersiveFocus.choose()", "redraw: dirty, clearFocus:()=>immersiveFocus?.clear(), select: () => immersiveFocus.choose()"),
        ("rejected: () => { moveShot('device',false);", "rejected: () => {"),
        ("点击「第一人称」重试", "点击场景重试"),
        ("function bindUI(){", """function setRegions(enabled) {
 if(enabled)cam.layers.enable(regionLayer);else cam.layers.disable(regionLayer);
 const button=$('#regions');
 button.setAttribute('aria-pressed',String(enabled));button.classList.toggle('active',enabled);dirty();
}
function bindUI(){"""),
        ("$('#regions').onclick=()=>{const enabled=!cam.layers.isEnabled(regionLayer);cam.layers.toggle(regionLayer);$('#regions').setAttribute('aria-pressed',String(enabled));$('#regions').classList.toggle('active',enabled);dirty();};",
         "$('#regions').onclick=()=>setRegions(!cam.layers.isEnabled(regionLayer));"),
        ("loading('');resize();moveShot('device',false);instances();details();", """loading('');resize();
 setRegions(true);
 enterWalk(true);instances();details();"""),
    ]
    for old, new in anchors:
        text = change(text, old, new)
    app.write_text(text)
    with (ui / "style.css").open("a") as stream:
        stream.write("""
.immersive[data-walk-input=waiting] #view,.immersive[data-walk-input=pending] #view {cursor:default!important}
.immersive[data-walk-input=waiting] #walkHelp {
  pointer-events:auto; cursor:pointer; border:1px solid #a0dfc7; padding:9px 16px;
  color:#f1fff8; background:#172c29f0;
}
.immersive[data-walk-input=waiting] #walkHelp:focus-visible {outline:2px solid #b0f7e1;outline-offset:3px}
.immersive[data-walk-input=suspended] #view {cursor:default!important}
""")
