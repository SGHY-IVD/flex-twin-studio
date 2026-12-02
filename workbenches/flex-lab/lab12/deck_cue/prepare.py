from pathlib import Path
from shutil import copyfile

from lab12.windows.prepare import replace


def prepare(stage):
    ui = Path(stage) / "ui"
    copyfile(Path(__file__).with_name("placement.js"), ui / "placement-cue.js")
    app = ui / "app.js"
    replace(app, "const bagKey=", """import {placementCue} from './placement-cue.js';
const tickPlacement = placementCue(world, listRows, dirty);
const bagKey=""")
    replace(app, " if(scene===world)benchContact?.update();",
            " tickPlacement(t,scene===world);\n if(scene===world)benchContact?.update();")
