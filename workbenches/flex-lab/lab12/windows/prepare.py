"""Keep solid picking and shadow behavior distinct from clear enclosure surfaces."""

from pathlib import Path


def replace(file, before, after):
    source = file.read_text()
    if source.count(before) != 1:
        raise ValueError(f"Unexpected workbench source in {file.name}: {before}")
    file.write_text(source.replace(before, after))


def prepare(stage):
    ui = Path(stage) / "ui"
    rendering = ui / "rendering.js"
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
    # The existing assembly restore rolls back a failed migration to built-ins.
    # Also install the normal B1 module, its adapter and B3 Stacker in that case.
    # A valid saved empty deck must remain empty.
    replace(
        ui / "app.js",
        "if(persisted){try{await assembly.restore(persisted);}catch{unrestored=true;}}\n else{",
        "if(persisted){try{await assembly.restore(persisted);}catch{unrestored=true;}}\n if(!persisted || unrestored){",
    )
