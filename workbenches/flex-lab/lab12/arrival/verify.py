"""Verify arrival, actual cursor capture after activation, released input and touch controls."""

import argparse
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent


class LocalFiles(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def run(entry, report, chromium):
    server = ThreadingHTTPServer(("127.0.0.1",0),partial(LocalFiles,directory=entry.parent))
    Thread(target=server.serve_forever,daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/{entry.name}"
    qa = {"releaseSha256":sha256(entry.read_bytes()).hexdigest(),"checks":[],"errors":[]}

    def passed(name):
        qa["checks"].append(name)
        print(name,flush=True)
        report.write_text(json.dumps(qa,ensure_ascii=False,indent=2)+"\n")

    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(executable_path=chromium,args=["--no-sandbox","--disable-dev-shm-usage",
                "--disable-gpu-watchdog","--use-angle=swiftshader","--enable-unsafe-swiftshader"])
            qa["browser"] = b.version
            def start(touch):
                ctx = b.new_context(viewport={"width":640,"height":420}, device_scale_factor=.45,
                        has_touch=touch,is_mobile=touch,reduced_motion="reduce" if touch else "no-preference")
                ctx.add_init_script(path=HERE/"observe.js")
                p = ctx.new_page()
                p.set_default_timeout(120000)
                p.on("pageerror",lambda e:qa["errors"].append(str(e)))
                p.goto(url,wait_until="domcontentloaded")
                p.wait_for_function("window.flexWalkControls?.state().arrival.phase === 'door-open'")
                return ctx,p

            ctx,p = start(False)
            frames = p.evaluate("arrivalAudit.frames")
            events = p.evaluate("arrivalAudit.events")
            first = frames[0]
            assert first["mode"] == "walk" and first["splash"] and first["input"] == "waiting"
            assert abs(first["y"]-1.80)<1e-5 and first["door"]==0
            assert all(not e["splash"] for e in events)
            assert [e["phase"] for e in events]==["start","landed","door-open"]
            assert p.evaluate("arrivalAudit.requests")==0 and p.locator("#walkHelp").get_attribute("role")=="button"
            qa["desktopFirstFrame"] = first
            qa["events"] = events
            qa["sampledHeights"] = [round(f["y"],4) for f in frames[:26]]
            qa["sampledDoorProgress"] = [round(f["door"],4) for f in frames[:26]]
            assert p.evaluate("Math.abs(flexReview.state().pos[1] - 1.62) < 1e-6 && flexReview.state().doorProgress === 1")
            passed("First actual world frame is first-person, landing begins after splash release, original door opens once without requesting pointer lock")
            assert p.evaluate("flexWalkControls.state().regions") and p.locator("#regions").get_attribute("aria-pressed")=="true"
            p.locator("#view").click(position={"x":145,"y":115})
            print("Capture after canvas click",p.evaluate("({state:flexWalkControls.state(),lock:document.pointerLockElement?.id,requests:arrivalAudit.requests})"),flush=True)
            p.wait_for_function("flexWalkControls.state().input === 'locked' && document.pointerLockElement?.id === 'view'",timeout=12000)
            old = p.evaluate("""() => {
              window.mouseDirections=[];
              window.addEventListener('mousemove',e=>{
                if (e.isTrusted && (e.movementX || e.movementY)) mouseDirections.push(flexReview.state().view);
              });
              return flexReview.state().view;
            }""")
            p.mouse.move(263,176)
            p.wait_for_function("old=>mouseDirections.some(v=>v.some((x,i)=>Math.abs(old[i]-x)>.0001))",arg=old, timeout=12000)
            passed("First trusted canvas click captures the pointer and native mouse movement turns the view")
            if p.locator("#deckHud").count():
                p.keyboard.press("f")
                via = "F"
            else:
                p.evaluate("flexWalkControls.suspend()")
                via = "public suspend/resume API"
            p.wait_for_function("flexWalkControls.state().input==='suspended' && !document.pointerLockElement")
            assert p.evaluate("flexReview.state().mode")== "walk"
            pos = p.evaluate("flexReview.state().pos")
            p.keyboard.down("w");p.wait_for_timeout(170);p.keyboard.up("w")
            assert pos == p.evaluate("flexReview.state().pos")
            if via=="F":p.keyboard.press("Escape")
            else:p.evaluate("flexWalkControls.resume()")
            p.wait_for_function("flexWalkControls.state().input==='waiting'")
            p.get_by_role("button",name="点击场景，接管视角").focus()
            p.keyboard.press("Enter")
            p.wait_for_function("document.pointerLockElement?.id === 'view'")
            qa["suspensionDriver"] = via
            passed("Panel suspension keeps first-person pose, clears movement and unlocks; resume and Enter recapture with user activation")
            p.keyboard.press("Escape")
            p.wait_for_function("flexReview.state().mode==='orbit' && !document.pointerLockElement")
            p.locator("#regions").click()
            assert not p.evaluate("flexWalkControls.state().regions") and p.locator("#regions").get_attribute("aria-pressed")=="false"
            # Chrome applies a short re-entry cooldown after its default Escape gesture.
            p.wait_for_timeout(1600)
            p.locator('[data-mode=walk]').click()
            p.wait_for_function("document.pointerLockElement?.id === 'view' && flexReview.state().mode==='walk'")
            assert p.evaluate("arrivalAudit.events.filter(e=>e.phase==='start').length")==1
            passed("Escape returns to orbit; region layer toggles off and re-entering walk preserves it without replaying the arrival")
            ctx.close()

            ctx,p = start(True)
            first = p.evaluate("arrivalAudit.frames[0]")
            assert first["input"]=="touch" and first["mode"]=="walk" and abs(first["y"]-1.62)<1e-6
            assert p.evaluate("arrivalAudit.requests")==0
            qa["reducedMotionTouchFirstFrame"] = first
            assert p.evaluate("arrivalAudit.events.every(e=>e.reducedMotion && !e.splash)")
            canvas = p.locator("#view").bounding_box()
            x, y = canvas["x"]+canvas["width"]*.64, canvas["y"]+canvas["height"]*.48
            cdp=ctx.new_cdp_session(p)
            view=p.evaluate("flexReview.state().view")
            cdp.send("Input.dispatchTouchEvent", {"type":"touchStart","touchPoints":[{"x":x,"y":y}]})
            cdp.send("Input.dispatchTouchEvent", {"type":"touchMove","touchPoints":[{"x":x+30,"y":y+8}]})
            cdp.send("Input.dispatchTouchEvent", {"type":"touchEnd","touchPoints":[]})
            p.wait_for_function("old=>flexReview.state().view.some((v,i)=>Math.abs(v-old[i])>.01)",arg=view)
            passed("Reduced-motion touch entry starts grounded, samples the open hinge pose directly, and a real touch drag turns the camera")
            ctx.close()
            b.close()
            assert not qa["errors"],qa["errors"]
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    a=argparse.ArgumentParser()
    a.add_argument("entry",type=Path);a.add_argument("--output",type=Path,required=True)
    a.add_argument("--chromium",default=None)
    opts=a.parse_args()
    run(opts.entry.resolve(),opts.output,opts.chromium)
