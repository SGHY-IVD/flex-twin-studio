"""Bind the R10 asset contract to the isolated R09 workbench copy."""
from pathlib import Path
import shutil

HERE=Path(__file__).resolve().parent


def replace(source,old,new):
    if source.count(old)!=1: raise ValueError('Unexpected staged source: '+old[:70])
    return source.replace(old,new,1)


def prepare(stage):
    ui=stage/'ui'
    for name in ('motion.js','workbench.js','transfer.js'): shutil.copyfile(HERE/name,ui/name)
    html=(ui/'index.html').read_text()
    html=replace(html,'<button id="play">播放</button></div></div>',
        '<button id="play">执行</button></div><small id="motionStatus" aria-live="polite"></small><label id="slowMotion" hidden><input type="checkbox" id="motionSpeed"> 四分之一速度</label></div>')
    html=replace(html,'<button type="button" id="touchAction"', '<button type="button" id="nextAction" hidden>切换动作</button><button type="button" id="touchAction"')
    (ui/'index.html').write_text(html.replace('R09','R10'))
    with (ui/'style.css').open('a') as css: css.write("""
#slowMotion {display:flex;align-items:center;gap:6px;margin:6px 0 0;font-weight:400}
#slowMotion input{width:auto;margin:0}
#slowMotion[hidden], #nextAction[hidden]{display:none}
body.touch-walk #nextAction{position:absolute;right:14px;bottom:105px;z-index:8;padding:8px 12px}
""")
    app=(ui/'app.js').read_text()
    app="import {bindMechanisms} from './workbench.js';\n"+app
    app=replace(app,'function say(s)',"""function mechanismSelection(){
 const inspected=mode==='inspect' && previewObj && previewObj.userData.r07LoadedId===selected;
 const entry=selectedInstance?listRows().find(r=>r.id===selectedInstance):null;
 const target=picked?.assetId===selected && !picked.rig ? picked : null;
 return {assetId:selected,object:inspected?previewObj:(entry?.animationRoot || target?.object || null),
   entityId:inspected?'preview':(entry?.id || (target?.assetId===deviceId?'robot':null))};
}
const mechanisms=bindMechanisms({world,studio,lookup,rows:listRows,owner:obj=>assembly?.owner(obj),load:loadAsset,
 getPreview:()=>previewObj,getSelection:mechanismSelection,redraw:dirty,refresh:()=>{if(ready){details();dirty();}},notice:say,
 relocate:(id,port)=>{assembly.movePort(id,port);changed();}});
function say(s)""")
    app=replace(app,' return gl;}',' mechanisms.player.register(gl,id);return gl;}')
    app=replace(app,' if(doorRig?.tick(t)'," if(mechanisms.player.tick(t,world))dynamicShadows?.invalidate();\n if(doorRig?.tick(t)")
    app=replace(app,'if(act||fly)dirty();','if(act||fly||mechanisms.player.active())dirty();')
    app=replace(app,'function sceneTarget(mesh) {','''function sceneTarget(mesh) {
 const motion=mechanisms.player.nearest(mesh);
 if(motion && lookup.has(motion.assetId)){const entry=assembly.owner(motion.object);
   return {motion,entry,object:motion.object,assetId:motion.assetId,title:lookup.get(motion.assetId).title};}''')
    app=replace(app,'const meta=mounted?','const inScene=sceneTarget(ob);const meta=inScene || (mounted?')
    app=replace(app,'}:metadata(ob);','}:metadata(ob));')
    app=replace(app,"'关闭' : '打开') : clipNames[sceneClip(m)] || sceneClip(m),","'关闭' : '打开') : mechanisms.caption(m) || clipNames[sceneClip(m)] || sceneClip(m),\n   onCycle:m=>mechanisms.cycle(m),")
    app=replace(app,'     const clip = sceneClip(m);','     if(mechanisms.use(m))return;\n     const clip = sceneClip(m);')
    app=replace(app,"$('#demo').disabled=!ready||mutating;const clips=", """$('#demo').disabled=!ready||mutating;
 const commands=mechanisms.controls();
 if(commands.length){
   const box=$('#clip'),prior=box.value;
   box.replaceChildren(...commands.map(c=>{const opt=new Option(c.label,c.id);opt.disabled=!c.enabled;return opt;}));
   box.value=(commands.find(c=>c.id===prior && c.enabled)||commands.find(c=>c.enabled)||commands[0]).id;
   $('#clipBox').hidden=false;$('#motionStatus').textContent=mechanisms.description();$('#slowMotion').hidden=!commands.some(c=>c.id.startsWith('action/'));
   $('#play').disabled=!ready||mutating||!commands.some(c=>c.enabled);
   $('#play').textContent='执行';
   return;
 }
 $('#motionStatus').textContent='';$('#slowMotion').hidden=true;
 const clips=""")
    app=replace(app,'async function play(){let model=',"""async function play(){
 const command=$('#clip').value;
 if(command.startsWith('action/') || command.startsWith('light/')){
   try{await mechanisms.runSelected(command,inspectAsset);}catch(e){say(e.message);}
   return;
 }
 let model=""")
    app=replace(app,'const gl=await loadAsset(id);if(token!==previewToken)',"const gl=await loadAsset(id);await mechanisms.preparePreview(gl.scene);if(token!==previewToken)")
    app=replace(app,'playing:!!act','playing:!!act||mechanisms.player.active()')
    app=app.replace('E 操作 · L 工作灯','E 操作 · Q 切换动作 · L 工作灯')
    app=app.replace("'_R09.glb'","'_R10.glb'").replace("const bagKey='flex-lab-r09-workspace-1'","const bagKey='flex-lab-r10-workspace-1'").replace("localStorage.getItem(bagKey) ?? localStorage.getItem('flex-lab-r08-workspace-1')","localStorage.getItem(bagKey) ?? localStorage.getItem('flex-lab-r09-workspace-1') ?? localStorage.getItem('flex-lab-r08-workspace-1')")
    (ui/'app.js').write_text(app)
    focus=(ui/'scene-focus.js').read_text()
    focus=replace(focus,'onUse, titleFor, actionFor','onUse, onCycle, titleFor, actionFor')
    focus=replace(focus,'    touchAction.textContent = action;',"""    touchAction.textContent = action.split(' · Q')[0];
    document.querySelector('#nextAction').hidden = !isTouch || !action.includes(' · Q');
""")
    focus=replace(focus,'  touchAction.onclick = use;',"""  function cycle(){aimed=scan();if(aimed)onCycle(aimed);paint();}
  window.addEventListener('keydown',e=>{if(e.code==='KeyQ'&&!e.repeat&&document.pointerLockElement){e.preventDefault();cycle();}});
  document.querySelector('#nextAction').onclick=cycle;
  touchAction.onclick = use;""")
    (ui/'scene-focus.js').write_text(focus)
