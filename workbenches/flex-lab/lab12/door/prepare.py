"""Bind the portable two-hinge clips in the already staged R10/R11 renderer."""
from pathlib import Path
from shutil import copyfile


def prepare(stage):
    ui = Path(stage) / 'ui'
    dest = ui / 'app.js'
    s = dest.read_text()
    if "import {bindFrontDoor}" in s:
        return
    copyfile(Path(__file__).with_name('door.js'), ui/'front-door.js')

    def patch(old, new):
        nonlocal s
        if s.count(old) != 1:
            raise ValueError('Unexpected staged workbench source: '+old[:80])
        s = s.replace(old, new, 1)

    s = "import {bindFrontDoor} from './front-door.js';\nlet previewDoor;\n" + s
    patch("function initDoors(){doorRig=makeHinge(root.getObjectByName('FRONT_UPPER_DOOR_HINGE_X'),'x',-1.03);",
          "function initDoors(clips){doorRig=bindFrontDoor(root,clips,dirty,()=>dynamicShadows.invalidate());")
    patch("walk.bind(root);initDoors();", "walk.bind(root);initDoors(base.animations);")
    patch("if(doorRig?.tick(t)|roomDoor?.tick(t))", "if(doorRig?.tick(t)|roomDoor?.tick(t)|previewDoor?.tick(t))")
    patch("const closedDoor = doorRig?.node.quaternion.clone();", "")
    patch("!!(doorRig && !doorRig.open && closedDoor && doorRig.node.quaternion.angleTo(closedDoor)<.001)",
          "doorRig?.closed === true")
    patch("preview=gl;previewObj=gl.scene;", """preview=gl;previewObj=gl.scene;
 previewDoor=bindFrontDoor(previewObj,gl.animations,dirty,()=>{renderer.shadowMap.needsUpdate=true;},details);""")
    patch("function dropPreview(){previewToken++;", "function dropPreview(){previewDoor=null;previewToken++;")
    patch("const commands=mechanisms.controls();", """const commands=mechanisms.controls();
 if(mode==='inspect' && previewDoor){
   commands.unshift({id:'frontDoor/toggle',label:previewDoor.open?'合上前门':'折起前门',enabled:true});
 }""")
    patch("const command=$('#clip').value;", """const command=$('#clip').value;
 if(command==='frontDoor/toggle' && previewDoor){previewDoor.toggle();details();return;}""")
    patch("door:doorRig?.open,roomDoor:", "door:doorRig?.open,doorProgress:doorRig?.progress,roomDoor:")
    dest.write_text(s)
