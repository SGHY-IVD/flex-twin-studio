"""Upgrade the first-person touch input after all R12 workbench overlays."""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def change(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Expected one touch integration point: {old!r}")
    return source.replace(old, new)


def prepare(stage):
    ui = Path(stage) / "ui"
    for name in ("joystick.js", "secondary-tap.js"):
        (ui / name).write_text((HERE / name).read_text())
    path = ui / "index.html"
    html = change(path.read_text(), "width=device-width,initial-scale=1", "width=device-width,initial-scale=1,viewport-fit=cover")
    start = html.index('<div id="pad"')
    end = html.index("</button></div></div>", start) + len("</button></div></div>")
    path.write_text(html[:start] + (HERE / "pad.html").read_text().strip() + html[end:])

    path = ui / "navigation.js"
    nav = change(path.read_text(), "if(!this.active||!this.keys.size)return;",
                 "if(!this.active || (!this.keys.size && !this.input.stick.moving))return;")
    nav = change(nav, "const dz=Number(k.has('KeyW')", "const dz=this.input.stick.forward+Number(k.has('KeyW')")
    nav = change(nav, "dx=Number(k.has('KeyD')", "dx=this.input.stick.x+Number(k.has('KeyD')")
    nav = change(nav, "forward.multiplyScalar(dz).add(side).normalize().multiplyScalar(dt*1.27);",
                 "forward.multiplyScalar(dz).add(side).multiplyScalar(dt*1.27/Math.max(1,Math.hypot(dx,dz)));")
    path.write_text(nav)

    path = ui / "walk-input.js"
    source = "import {bindJoystick} from './joystick.js';\n" + path.read_text()
    source = change(source, "  const coarse = () => matchMedia('(pointer: coarse)').matches && !matchMedia('(any-pointer: fine)').matches;",
                    """  let lastPointer = null;
  const coarse = () => lastPointer ? lastPointer === 'touch' :
    matchMedia('(pointer: coarse)').matches && !matchMedia('(any-pointer: fine)').matches;
  const stick = bindJoystick(walk, () => walk.active && state === 'touch');
  function clearContacts() {
    stick.reset();
    const id = touch?.id;
    touch = null;
    if (id != null && canvas.hasPointerCapture(id)) canvas.releasePointerCapture(id);
  }
  window.addEventListener('pointerdown',e=>{
    if (!['touch','mouse','pen'].includes(e.pointerType)) return;
    lastPointer = e.pointerType;
    if (!walk.active || state === 'suspended') return;
    if (lastPointer === 'touch' && ['waiting','pending','locked'].includes(state)) park('touch');
    if (lastPointer === 'mouse' && e.target === canvas && state === 'touch' && !touch && stick.read().stickPointer === null) park('waiting');
  },true);
  window.addEventListener('resize',clearContacts);""")
    source = change(source, "    touch = null;\n    setState(value);", "    clearContacts();\n    setState(value);")
    source = change(source, "滑动转向 · 轻点选择准星处部件", "左侧摇杆移动 · 右侧滑动转向")
    source = change(source, "    if (state !== 'touch' || touch) return;",
                    "    if (state !== 'touch' || touch || e.pointerType === 'mouse') return;")
    start = source.index("  canvas.addEventListener('pointercancel',")
    end = source.index("  return {\n    enter(", start)
    source = source[:start] + """  canvas.addEventListener('pointercancel', e=>{if(touch?.id===e.pointerId) clearContacts();});
  canvas.addEventListener('lostpointercapture', e=>{if(touch?.id===e.pointerId) touch=null;});

""" + source[end:]
    source = change(source, "    get state() { return state; }", """    stick,
    touchState() {return {...stick.read(),lookPointer:touch?.id ?? null};},
    get state() { return state; }""")
    path.write_text(source)
    path = ui / "app.js"
    path.write_text(change(path.read_text(), "state:()=>({mode,input:walk?.input.state || 'idle',regions:",
                                      "state:()=>({mode,input:walk?.input.state || 'idle',touch:walk?.input.touchState() || null,regions:"))
    with (ui / "style.css").open("a") as css:
        css.write("\n" + (HERE / "mobile.css").read_text())
