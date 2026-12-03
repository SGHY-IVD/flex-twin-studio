"""Install the palette selector in the offline and streamed Three.js workbenches."""
import json
from pathlib import Path
import shutil

from lab12.refine125.paint import PAINT, PALETTES, linear_rgba


def replace_once(s, marker, new):
    if s.count(marker) != 1:
        raise ValueError("Workbench integration point changed: " + marker)
    return s.replace(marker, new)


def prepare(stage):
    ui = Path(stage) / "ui"
    shutil.copyfile(Path(__file__).with_name("appearance.js"), ui / "appearance.js")
    factory = {t["id"]: t["appearance"]["color"] for t in PAINT.values()}
    rows = []
    for p in PALETTES["palettes"]:
        if set(p["colors"]) - factory.keys():
            raise ValueError("A palette references an unknown paint token")
        colors = factory | p["colors"]
        rows.append({"id":p["id"], "label":p["label"], "linearColors":{k:linear_rgba(v)[:3] for k,v in colors.items()}})
    (ui / "paint-palettes.json").write_text(json.dumps(rows, ensure_ascii=False))
    index = ui / "index.html"
    marker = '<div class="version">'
    index.write_text(replace_once(index.read_text(), marker,
        '<label class="paint-control">涂装<select id="paintPalette" aria-label="涂装预览"></select></label>' + marker))
    style = ui / "style.css"
    style.write_text(style.read_text() + """
.paint-control{margin-left:auto;display:flex;align-items:center;gap:6px;color:var(--ink);font-size:12px}
.paint-control select{color:inherit;background:#fff;border:1px solid var(--line);border-radius:5px;padding:3px 6px}
.paint-control + .version{margin-left:0}
@media(max-width:570px){header{gap:7px}.paint-control{gap:3px}.paint-control select{max-width:95px}}
""")
    app = ui / "app.js"
    src = "import {installPaintPicker} from './appearance.js';\n" + app.read_text()
    marker = "async function loadAsset(id){"
    src = replace_once(src, marker, "const applyPaint = installPaintPicker($('#paintPalette'), "
                       "()=>[root,previewObj], dirty);\n" + marker)
    marker = "mechanisms.player.register(gl,id);"
    src = replace_once(src, marker, "applyPaint(gl.scene);" + marker)
    marker = "function setGrids(){"
    src = replace_once(src, marker, marker + "$('#paintPalette').disabled=mode==='photo';")
    app.write_text(src)
