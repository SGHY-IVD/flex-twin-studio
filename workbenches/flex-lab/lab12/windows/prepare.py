"""Keep solid picking and shadow behavior distinct from clear enclosure surfaces."""

from pathlib import Path
from shutil import copyfile


def replace(file, before, after):
    source = file.read_text()
    if source.count(before) != 1:
        raise ValueError(f"Unexpected workbench source in {file.name}: {before}")
    file.write_text(source.replace(before, after))


def prepare(stage):
    ui = Path(stage) / "ui"
    rendering = ui / "rendering.js"
    copyfile(Path(__file__).with_name("reflections.js"), ui / "pane-reflections.js")
    replace(rendering, "export function prepare(root){",
            "import { applyPaneReflections } from './pane-reflections.js';\nexport function prepare(root){")
    replace(rendering, "  let arch=false;", "  materials.forEach(applyPaneReflections);\n  let arch=false;")
    replace(
        rendering,
        "materials.some(m=>m.transmission>.6)",
        "materials.some(m=>m.userData.flexViewPane || m.transmission>.6)",
    )
    replace(
        ui / "app.js",
        "if(mat?.transmission>.65)",
        "if(mat?.userData.flexViewPane || mat?.transmission>.65)",
    )
    replace(
        ui / "scene-focus.js",
        "if (!item?.entry && !item?.rig && material?.transmission > 0.65) continue;",
        """if (material?.userData.flexViewPane && !item?.rig) continue;
        if (!item?.entry && !item?.rig && material?.transmission > 0.65) continue;""",
    )
    replace(
        stage / "lighting/local-reflections.js",
        "const pane = material.userData.material_key==='flex_polycarbonate'||material.name.includes('FLEX_POLYCARBONATE');",
        "const pane = material.userData.flexViewPane === true;",
    )
    probes = stage / "lighting/local-reflections.js"
    replace(probes, "import {ShaderChunk, Vector3}",
            "import {applyPaneReflections} from '../ui/pane-reflections.js';\nimport {ShaderChunk, Vector3}")
    # Three's material.clone() does not copy shader hooks. The room needs both
    # box projection and the same sheet response used in the single-asset studio.
    replace(probes, "  return m;\n}", "  return applyPaneReflections(m);\n}")
    replace(probes, "pane?.32:.33", "pane ? (material.userData.paneSurface === 'face' ? .88 : .32) : .33")
    # The existing assembly restore rolls back a failed migration to built-ins.
    # Also install the normal B1 module, its adapter and B3 Stacker in that case.
    # A valid saved empty deck must remain empty.
    replace(
        ui / "app.js",
        "if(persisted){try{await assembly.restore(persisted);}catch{unrestored=true;}}\n else{",
        "if(persisted){try{await assembly.restore(persisted);}catch{unrestored=true;}}\n if(!persisted || unrestored){",
    )
