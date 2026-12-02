"""Add chassis access commands to the workbench's existing action controls."""
from pathlib import Path
from shutil import copyfile


def prepare(stage):
    ui = Path(stage)/'ui'
    file = ui/'workbench.js'
    code = file.read_text()
    if "from './side-covers.js'" in code:
        return
    edits = {
        '  const lights=()=>window.flexVisualLights;': '  const covers=sideCoverControls(world,getPreview);\n  const lights=()=>window.flexVisualLights;',
        '    return options;': '    options.push(...covers.list(assetId,entityId));\n    return options;',
        "    if (id?.startsWith('light/')) {": """    if (id?.startsWith('cover/')) {
      covers.toggle(assetId,entityId,id.slice(6));
      refresh();redraw();return;
    }
    if (id?.startsWith('light/')) {"""
    }
    for old,new in edits.items():
        if code.count(old)!=1:
            raise ValueError('Staged action control changed: '+old)
        code=code.replace(old,new)
    file.write_text("import {sideCoverControls} from './side-covers.js';\n"+code)
    copyfile(Path(__file__).with_name('controls.js'),ui/'side-covers.js')
    # Route the existing action selector and button to these commands, exactly like
    # the workbench's light commands. No additional panel or shortcut is required.
    app=ui/'app.js'
    code=app.read_text()
    old="command.startsWith('action/') || command.startsWith('light/')"
    if code.count(old)!=1:raise ValueError('Staged play action changed')
    app.write_text(code.replace(old,old+" || command.startsWith('cover/')"))
