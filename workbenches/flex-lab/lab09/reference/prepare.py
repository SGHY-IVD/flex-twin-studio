"""Add the optional photographic comparison lighting to the single-asset viewer."""
from pathlib import Path
from shutil import copyfile

def prepare(stage):
    ui=Path(stage)/"ui"
    copyfile(Path(__file__).with_name("studio.js"),ui/"reference-studio.js")
    page=ui/"index.html"
    html=page.read_text()
    anchor='<button id="regions"'
    if html.count(anchor)!=1: raise ValueError("Missing inspection toolbar")
    html=html.replace(anchor,'<button hidden id="referenceLight" class="floating" aria-pressed="false">实物比色光</button>'+anchor)
    page.write_text(html)
    source=ui/"app.js"
    app=source.read_text()
    anchor="studio.environmentRotation.y=1.12;"
    if app.count(anchor)!=1: raise ValueError("Unexpected studio lighting rig")
    app="import {referenceStudio} from './reference-studio.js';\nlet setReferenceStudio;\n"+app
    app=app.replace(anchor,anchor+"setReferenceStudio=referenceStudio(T,renderer,studio,sl,$('#referenceLight'),dirty);")
    app=app.replace("function setGrids(){","function setGrids(){setReferenceStudio?.(mode==='inspect');")
    source.write_text(app)
