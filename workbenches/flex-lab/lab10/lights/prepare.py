"""Connect material state to the staged application and its existing renderer."""
from pathlib import Path
from shutil import copyfile

HERE = Path(__file__).parent


def prepare(lab_path):
    ui = Path(lab_path) / "ui"
    for file in ("visual-lights.js", "profiles.js", "profiles.json"):
        copyfile(HERE / file, ui / file)
    app = ui / "app.js"
    code = app.read_text()
    if "installVisualLights(" in code:
        return
    def insert(before, after):
        nonlocal code
        if code.count(before) != 1:
            raise ValueError("Unexpected workbench source near " + before)
        code = code.replace(before, after)
    code = "import {installVisualLights} from './visual-lights.js';\nlet visualLights;\n" + code
    insert("const persisted=(()=>", """const closedDoor = doorRig?.node.quaternion.clone();
 visualLights=installVisualLights({
   getHost:()=>assembly.host, rows:listRows, getPreview:()=>previewObj, redraw:dirty,
   doorClosed:()=>!!(doorRig && !doorRig.open && closedDoor && doorRig.node.quaternion.angleTo(closedDoor)<.001)
 });
 const persisted=(()=>""")
    insert("renderer.render(scene,cam);", "visualLights?.tick(t,scene===studio); renderer.render(scene,cam);")
    insert("function changed(){if(!assembly)return;", "function changed(){if(!assembly)return;visualLights?.sync();")
    insert("studio.add(previewObj);", "studio.add(previewObj);visualLights?.sync();")
    insert("previewObj=null;preview=null;", "previewObj=null;preview=null;visualLights?.sync();")
    app.write_text(code)
