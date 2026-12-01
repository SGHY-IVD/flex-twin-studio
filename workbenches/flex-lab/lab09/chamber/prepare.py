"""Attach the rail-light adapter only inside a staged copy of lab08."""
from pathlib import Path
import shutil


def prepare(lab_path):
    stage = Path(lab_path)
    target = stage / 'ui/app.js'
    source = target.read_text(encoding='utf-8')
    anchor = 'const persisted=(()=>'
    if 'installRailLights(' not in source:
        if source.count(anchor) != 1:
            raise ValueError('Missing unique scene initialization marker for Flex rail lights')
        source = ("import {installRailLights} from '../lighting/rail-lights-r09.js';\n" + source).replace(
            anchor, "installRailLights(assembly.host,lampRig,renderer,dirty,say);\n "+anchor)
        target.write_text(source, encoding='utf-8')
    shutil.copyfile(Path(__file__).with_name('rail-lights.js'), stage/'lighting/rail-lights-r09.js')

    # Calibrate the existing exterior probe for a clearer door without changing
    # physical polycarbonate IOR, the lobe shape, or the chamber probe.
    reflect = stage/'lighting/local-reflections.js'
    shader = reflect.read_text(encoding='utf-8')
    if 'pane?.40:.33' in shader:
        reflect.write_text(shader.replace('pane?.40:.33', 'pane?.32:.33'), encoding='utf-8')
    elif 'pane?.32:.33' not in shader:
        raise ValueError('Unexpected front-window probe configuration')
