"""Install the first-person deck configurator in the prepared walk and assembly runtime."""
from pathlib import Path
from shutil import copyfile

HERE = Path(__file__).resolve().parent


def prepare(stage):
    ui = Path(stage) / 'ui'
    page = ui / 'index.html'
    markup = page.read_text()
    marker = '<div id="walkHelp"'
    if markup.count(marker) != 1:
        raise ValueError('Missing walk controls for the deck configurator')
    page.write_text(markup.replace(marker, (HERE/'panel.html').read_text() + marker))
    with (ui/'style.css').open('a') as css:
        css.write('\n' + (HERE/'panel.css').read_text())
    focus = ui/'scene-focus.js'
    source = focus.read_text()
    marker = 'frame.visible = Boolean(focus);'
    if source.count(marker) != 1:
        raise ValueError('Missing first-person aim frame')
    focus.write_text(source.replace(marker, "frame.visible = Boolean(focus) && !document.body.classList.contains('deck-editing');"))
    copyfile(HERE/'panel.js', ui/'deck-hud.js')
    app = ui/'app.js'
    src = app.read_text()
    marker = ' const chamberBytes='
    if src.count(marker) != 1:
        raise ValueError('Missing assembled room during deck HUD initialization')
    src = "import {installDeckHud} from './deck-hud.js';\n" + src.replace(marker,"""
 installDeckHud({assembly,world,lookup,thumbs,redraw:dirty,getMode:()=>mode,
   transact:async task=>{
     if (!ready || mutating) throw Error('另一个装配操作正在进行');
     let result,error;
     await transaction(async()=>{try{result=await task();}catch(e){error=e;}});
     if(error)throw error;
     if(result?.assetId)select(result.assetId,result.id,false);
     else if(selectedInstance && !listRows().some(r=>r.id===selectedInstance)){selectedInstance=null;clearPick();details();}
     return result;
   }
 });
""" + marker)
    app.write_text(src)
