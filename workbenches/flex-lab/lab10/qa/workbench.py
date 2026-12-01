"""Offline, real-controls integration regression against the single-file R10 workbench."""
import argparse
import hashlib
import json
import math
import os
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright

HS="R03/modules/flex_heater_shaker_module_v1_left"
TC="R03/modules/flex_thermocycler_module_v2"
ADAPTER="R04/shaker/opentrons_96_deep_well_adapter"
PLATE="R04/core/nest_96_wellplate_2ml_deep"
PIP="R03/robot/flex_pipette_8ch"
READER="R03/modules/absorbance_reader_v1"
LID="R03/modules/opentrons_flex_lid_absorbance_plate_reader_module"

# The application emits the actual motion root in this public DOM event. The
# listener only measures; every selection, mounting and actuation uses a control.
OBSERVER="""
(() => {
 const observed = window.r10UIAudit = {events:[],orbits:[]};
 function find(root,name) {
   if(!root || !name)return null;
   let node=root.getObjectByName(name);
   if(!node) root.traverse(item=>{if(!node && item.userData.fdt_source_node_name===name)node=item;});
   return node;
 }
 function loaded(root,id) {
   let found=null;
   root.traverse(n=>{if(!found && n.userData.r07LoadedId===id)found=n;});
   return found;
 }
 const pt=o=>o?o.getWorldPosition(o.position.clone()).toArray():null;
 function snap(root,action) {
   const info={uuid:root.uuid};
   const jaw=find(root,'LATCH_INBOARD_JAW'),platform=find(root,'SHAKER_PLATFORM');
   if(jaw){
     info.jawX=jaw.position.x;
     info.platform=pt(platform);
     info.plate=pt(loaded(root,'R04/core/nest_96_wellplate_2ml_deep'));
   }
   const hinge=find(root,'HEATED_LID_HINGE');
   if(hinge)info.hingeX=hinge.rotation.x;
   if(action==='pick_up_tips'||action==='drop_tips'){
     let total=0,attached=0;
     root.traverse(n=>{if(n.userData.fdt_role==='visual_tip_attachment'){total++;if(n.scale.x>.99)attached++;}});
     info.tips={total,attached};
   }
   if(action.startsWith('reader-')){
     const seat=find(root,'READER_LID_SEATED_ORIGIN_ANCHOR'),dock=find(root,'LID_DOCK_ORIGIN_ANCHOR');
     const part=loaded(root,'R03/modules/opentrons_flex_lid_absorbance_plate_reader_module');
     const mate=part && find(part,'LID_SEATING_ORIGIN_ANCHOR');
     info.seat=pt(seat);info.dock=pt(dock);info.mate=pt(mate);info.payloadUuid=part?.uuid||null;
   }
   return info;
 }
 window.addEventListener('flex:motion-state',ev=>{
   const d=ev.detail;
   observed.events.push({at:performance.now(),entity:d.entityId,asset:d.assetId,id:d.actionId,phase:d.phase,
                         state:{...d.state},pose:snap(d.object,d.actionId)});
   if(d.actionId==='hs-orbit' && d.phase==='start'){
     const record={entity:d.entityId,frames:[]};observed.orbits.push(record);
     const t=performance.now(), root=d.object;
     function sample(){
       const pose=snap(root,d.actionId);
       record.frames.push({t:(performance.now()-t)/1000,platform:pose.platform,plate:pose.plate});
       if(!observed.events.some(evt=>evt.id===d.actionId&&evt.entity===d.entityId&&evt.phase==='finish'&&evt.at>=t))requestAnimationFrame(sample);
     }
     sample();
   }
 });
 // Only reduce the pixel count. Preserve the production renderer and side panel.
 document.addEventListener('DOMContentLoaded',()=>{
   const style=document.createElement('style');
   style.textContent='#stage{width:144px!important;height:106px!important;min-width:0!important;min-height:0!important;align-self:start!important;justify-self:start!important}';
   document.head.appendChild(style);
 },{once:true});
})()
"""


def require(ok,msg):
    if not ok:
        raise AssertionError(msg)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("html",type=Path)
    cli.add_argument("report",type=Path)
    cli.add_argument("--only",nargs="+",choices=["b1","tc","tips","reader"],default=["b1","tc","tips","reader"])
    cli.add_argument("--browser",default=os.getenv("CHROMIUM") or os.getenv("FLEX_CHROMIUM_BINARY") or
                     ("/tmp/chromium" if Path("/tmp/chromium").exists() else shutil.which("chromium")))
    args=cli.parse_args()
    args.report.parent.mkdir(parents=True,exist_ok=True)
    audit={"htmlSha256":hashlib.sha256(args.html.read_bytes()).hexdigest(),"requested":args.only,"cases":{},"httpRequests":[],"errors":[]}
    def save():
        args.report.write_text(json.dumps(audit,indent=2,ensure_ascii=False)+"\n")
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path=args.browser,args=["--no-sandbox","--use-gl=angle","--use-angle=swiftshader",
             "--enable-unsafe-swiftshader","--disable-dev-shm-usage","--ignore-gpu-blocklist"])
        ctx=b.new_context(offline=True,viewport={"width":1000,"height":680},device_scale_factor=1)
        ctx.add_init_script(OBSERVER)
        page=ctx.new_page();page.set_default_timeout(180000)
        page.on("pageerror",lambda e:audit["errors"].append(str(e)))
        page.on("request",lambda r:audit["httpRequests"].append(r.url) if r.url.startswith(("http:","https:")) else None)
        def state():return page.evaluate("flexReview.state()")
        def wait(fn,arg=None):page.wait_for_function(fn,arg=arg,timeout=240000)
        def catalog(aid):
            page.locator('[data-tab=catalog]').click()
            page.locator('#search').fill(aid)
            page.locator(f'#assets button[data-asset="{aid}"]').click()
            wait('id=>flexReview.state().selected===id',aid)
        def inspect(aid,command):
            print("Inspecting",aid,flush=True)
            if state()['mode']=='inspect' and state()['selected']==aid:
                return
            already=state()['mode']=='inspect'
            catalog(aid)
            if not already:page.locator('#inspect').click()
            wait("p=>flexReview.state().mode==='inspect'&&flexReview.state().selected===p.id&&flexReview.state().preview&&!document.querySelector('#clipBox').hidden&&!![...document.querySelector('#clip').options].find(x=>x.value==='action/'+p.command)&&document.querySelector('#load').hidden",{"id":aid,"command":command})
        def installed(aid,iid):
            page.locator('[data-tab=installed]').click()
            same=[x for x in state()['placed'] if x['assetId']==aid]
            idx=[x['id'] for x in same].index(iid)
            page.locator(f'#installed button[data-asset="{aid}"]').nth(idx).click()
            wait('id=>flexReview.state().selectedInstance===id',iid)
        def options():return page.locator('#mountTo option').evaluate_all("xs=>xs.map(x=>x.value)")
        def mount(aid,target=None):
            print("Mounting",aid,target or "available slot",flush=True)
            catalog(aid)
            opts=options();target=target or next((x for x in opts if not x.startswith('@')),None)
            require(target in opts,f"No mount target {target} for {aid}: {opts}")
            old={x['id'] for x in state()['placed']}
            page.locator('#mountTo').select_option(target);page.locator('#mount').click()
            wait("a=>flexReview.state().placed.some(x=>x.assetId===a.id&&!a.old.includes(x.id))",{"id":aid,"old":list(old)})
            return next(x['id'] for x in state()['placed'] if x['assetId']==aid and x['id'] not in old)
        def enabled(command):
            option=page.locator(f'#clip option[value="action/{command}"]')
            require(option.count()==1,f"Missing action {command}")
            return option.evaluate("o=>!o.disabled")
        def play(command):
            print("Playing",command,flush=True)
            require(enabled(command),f"Action unavailable: {command}")
            cursor=page.evaluate("r10UIAudit.events.length")
            page.select_option('#clip','action/'+command)
            page.locator('#play').click()
            page.wait_for_function("p=>r10UIAudit.events.slice(p.cursor).some(x=>x.id===p.cmd&&x.phase==='start')",
                                   arg={"cursor":cursor,"cmd":command},timeout=25000)
            wait("p=>r10UIAudit.events.slice(p.cursor).some(x=>x.id===p.cmd&&x.phase==='finish')",{"cursor":cursor,"cmd":command})
            rows=page.evaluate("p=>r10UIAudit.events.slice(p.cursor).filter(x=>x.id===p.cmd)",{"cursor":cursor,"cmd":command})
            require([r['phase'] for r in rows]==['start','finish'],f"Unexpected lifecycle {command}")
            return rows
        def passed(case,data):
            audit['cases'][case]=data;save();print(case,flush=True)
        try:
            page.goto(args.html.resolve().as_uri(),wait_until="domcontentloaded",timeout=240000)
            wait("window.flexReview&&(flexReview.state().ready||flexReview.state().failed)")
            require(state()['ready'],"WebGL startup failed")
            audit['viewport']=page.locator('#view').evaluate('c=>[c.width,c.height]')
            print("R10 offline workbench ready",audit['viewport'],flush=True)
            if "b1" in args.only:
                rows=state()['placed']
                hs=next(x['id'] for x in rows if x['assetId']==HS and x['slot']=='B1')
                adapter=next(x['id'] for x in rows if x['assetId']==ADAPTER and x['parentId']==hs)
                if not any(x['assetId']==PLATE and x['parentId']==adapter for x in rows):
                    mount(PLATE,'@'+adapter)
                second=mount(HS)
                installed(HS,hs)
                opened=play('hs-latch-open')
                require(opened[-1]['state']['latch']=='open' and not enabled('hs-orbit'),"Open latch allowed shaking")
                require(abs((opened[-1]['pose']['jawX']-opened[0]['pose']['jawX'])*1000-3)<1e-4,"Open jaw position")
                installed(HS,second)
                require(enabled('hs-orbit') and enabled('hs-latch-open') and not enabled('hs-latch-close'),"Second shaker inherited B1 state")
                installed(HS,hs)
                require(not enabled('hs-orbit'),"B1 instance lost its open latch")
                closed=play('hs-latch-close')
                require(abs(closed[-1]['pose']['jawX']-opened[0]['pose']['jawX'])<1e-7,"Closed jaw endpoint")
                passed("B1 latch interlock and instance isolation",{"B1":hs,"second":second,"deltaMm":3,"closedState":closed[-1]['state']})
                page.locator('#motionSpeed').check()
                orbit=play('hs-orbit')
                page.locator('#motionSpeed').uncheck()
                elapsed=(orbit[-1]['at']-orbit[0]['at'])/1000
                frames=page.evaluate("r10UIAudit.orbits.at(-1).frames")
                require(elapsed>=7.1,"Quarter speed not active")
                a=orbit[0]['pose'];z=orbit[-1]['pose']
                require(a['plate'] and z['plate'],"B1 payload plate missing")
                dx=lambda p,q:[x-y for x,y in zip(p,q)]
                base=dx(a['plate'],a['platform'])
                radii=[math.dist(f['platform'],a['platform'])*1000 for f in frames]
                residual=max(math.dist(dx(f['plate'],f['platform']),base)*1000 for f in frames if f['plate'])
                # Software WebGL may skip most of the steady phase. The standalone
                # validator measures its exact 1 mm radius; the UI must show actual
                # movement within that envelope and keep its real plate rigidly attached.
                require(.01<max(radii)<1.002 and residual<.005 and math.dist(a['platform'],z['platform'])<1e-7,
                        f"Shaker motion/plate attachment {radii}, residual {residual}")
                passed("B1 slow orbit carries mounted plate",{"seconds":elapsed,"sampledFrames":len(frames),"peakMm":max(radii),"attachmentErrorMm":residual})
            if "tc" in args.only:
                inspect(TC,'tc-lid-open')
                tc_o=play('tc-lid-open');tc_c=play('tc-lid-close')
                require(abs(tc_o[-1]['pose']['hingeX']+math.pi/2)<1e-5 and abs(tc_c[-1]['pose']['hingeX'])<1e-7,"Thermocycler endpoints")
                passed("Thermocycler lid open and close",{"openDegrees":math.degrees(tc_o[-1]['pose']['hingeX']),"closedDegrees":math.degrees(tc_c[-1]['pose']['hingeX'])})
            if "tips" in args.only:
                inspect(PIP,'pick_up_tips')
                require(not enabled('drop_tips'),"Ejection enabled for empty head")
                picked=play('pick_up_tips')
                require(not enabled('pick_up_tips') and enabled('drop_tips'),"Double pickup allowed")
                ejected=play('drop_tips')
                check1,check2=picked[-1]['pose']['tips'],ejected[-1]['pose']['tips']
                require(check1=={'total':8,'attached':8} and check2=={'total':8,'attached':0},"Tip shell scale/visibility")
                passed("Eight-channel tip attachment and ejection",{"picked":check1,"ejected":check2})
            if "reader" in args.only:
                # Place a real, separately catalogued lid on a mounted reader. The
                # observer resolves its anchor from its own loaded GLB on each end.
                if state()['mode']=='inspect':
                    page.locator('#exitInspect').press('Enter')
                    wait("flexReview.state().mode==='orbit'")
                reader=mount(READER)
                lid=mount(LID,'@'+reader+':lid-seat')
                installed(READER,reader)
                r0=play('reader-open-lid');r1=play('reader-close-lid')
                left=r0[0]['pose'];parked=r0[-1]['pose'];home=r1[-1]['pose']
                require(left['payloadUuid'] and left['payloadUuid']==parked['payloadUuid']==home['payloadUuid'],"Reader lid replaced during handoff")
                errs=[math.dist(left['mate'],left['seat']),math.dist(parked['mate'],parked['dock']),math.dist(home['mate'],home['seat'])]
                require(max(errs)<.003 and math.dist(left['mate'],parked['mate'])>.05,"Reader lid dock anchors")
                require(r0[-1]['state']['lid']=='dock' and r1[-1]['state']['lid']=='seat',"Reader state")
                passed("Mounted reader transfers independent lid and returns",{"reader":reader,"lid":lid,"payloadUuid":home['payloadUuid'],"endpointErrorMm":[v*1000 for v in errs]})
            require(not audit['httpRequests'] and not audit['errors'],"Offline or browser errors")
            audit['passed']=True
        except Exception as e:
            audit['passed']=False;audit['failure']=str(e)
            try:
                audit['lastUI']=page.evaluate("""()=>({mode:window.flexReview?.state().mode,selected:flexReview?.state().selected,notice:document.querySelector('#notice')?.textContent,loading:!document.querySelector('#load')?.hidden,details:document.querySelector('#motionStatus')?.textContent,options:[...document.querySelectorAll('#clip option')].map(o=>[o.value,o.disabled]),events:window.r10UIAudit?.events?.slice(-4)})""")
            except Exception:pass
            raise
        finally:
            save();b.close()
if __name__=='__main__': main()
