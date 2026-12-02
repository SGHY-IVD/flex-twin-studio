"""Test the shipped R09 HTML at a file URI across two Chromium processes sharing a new profile."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import tempfile

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
RELEASE = "57010d9131d9710f879741394b739ddaea426f3de9d4243da8cab5f345299360"
MAGNET = "R03/modules/flex_magnetic_block_v1"
THERMAL = "R03/modules/flex_thermocycler_module_v2"
THERMAL_SHA256 = "06a85ecdf92cda9d29c14d5d66561a2e8e9be1d646c0a31b52b275415fd286ed"
A2 = f"r=>r.slot==='A2' && r.assetId==={json.dumps(MAGNET)}"


def digest(buf):
    return hashlib.sha256(buf).hexdigest()


def placed(page):
    return page.evaluate("flexReview.state().placed.filter("+A2+")")


def open_release(chromium, profile, exe, uri, report):
    ctx = chromium.launch_persistent_context(str(profile),executable_path=exe,offline=True,
        accept_downloads=True,viewport={"width":960,"height":630},device_scale_factor=.75,
        args=["--no-sandbox","--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader",
              "--disable-dev-shm-usage","--ignore-gpu-blocklist","--disable-background-networking"])
    ctx.on("request",lambda req:report["externalRequests"].append(req.url[:300])
           if req.url.startswith(("http:","https:","ws:","wss:")) else None)
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.on("pageerror",lambda e:report["pageErrors"].append(str(e)[:1300]))
    page.on("console",lambda msg:report["consoleErrors"].append(msg.text[:1000]) if msg.type=="error" else None)
    page.on("websocket",lambda ws:report["externalRequests"].append(ws.url))
    page.set_default_timeout(240000)
    page.goto(uri,wait_until="commit",timeout=240000)
    page.wait_for_function("window.flexReview && (flexReview.state().failed || flexReview.state().ready)")
    assert page.evaluate("flexReview.state().ready")
    page.wait_for_function("flexReview.state().calls > 0")
    return ctx,page


def read_glb(payload):
    magic,version,total,json_size,ctype = struct.unpack_from("<4sIII4s",payload)
    assert (magic,version,total,ctype)==(b"glTF",2,len(payload),b"JSON")
    gltf=json.loads(payload[20:20+json_size])
    binary_size,binary_type=struct.unpack_from("<I4s",payload,20+json_size)
    assert binary_type==b"BIN\x00" and 28+json_size+binary_size==len(payload)
    assert all("uri" not in x for x in gltf.get("buffers",[])+gltf.get("images",[]))
    return gltf


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html",nargs="?",type=Path,default=HERE.parent/"out/Flex_Lab_R09.html")
    parser.add_argument("--chromium",default=os.getenv("CHROMIUM") or ("/tmp/chromium" if Path("/tmp/chromium").exists() else "chromium"))
    parser.add_argument("--out",type=Path,default=HERE/"offline-recovery.json")
    args=parser.parse_args()
    release=digest(args.html.read_bytes())
    assert release==RELEASE, f"Unexpected HTML hash {release}"
    uri=args.html.resolve().as_uri()
    report={"html":args.html.name,"sha256":release,"fileURI":True,"offline":True,
            "persistence":"two Chromium processes; same fresh persistent profile and file URI",
            "externalRequests":[],"pageErrors":[],"consoleErrors":[]}
    with tempfile.TemporaryDirectory(prefix="flex-r09-profile-") as tmp,sync_playwright() as pw:
        profile=Path(tmp)/"profile"
        ctx,page=open_release(pw.chromium,profile,args.chromium,uri,report)
        report.update(chromium=ctx.browser.version,initial=page.evaluate("""() => {
          const s=flexReview.state();return {threeRevision:s.revision,catalog:s.count,installed:s.placed.length,
            calls:s.calls,lightmap:s.lightmap,benchContact:s.benchContact};}"""))
        assert not placed(page)
        print("first process ready",flush=True)
        page.locator("[data-shot=device]").click()
        page.locator("#regions").click()
        assert page.locator("#regions").get_attribute("aria-pressed")=="true"
        page.locator("#regions").click()
        page.locator("[data-mode=photo]").click()
        report["photoWidth"]=page.locator("#productPhoto").evaluate("img=>img.complete && img.naturalWidth")
        assert report["photoWidth"]>=1000
        page.locator("#exitInspect").click()
        page.locator("[data-mode=walk]").click()
        start=page.evaluate("flexReview.state().pos")
        page.keyboard.down("w")
        try:
            page.wait_for_function("start=>flexReview.state().pos.some((v,i)=>Math.abs(v-start[i])>0.001)",arg=start)
        finally:
            page.keyboard.up("w")
        report["walkDisplaced"]=True
        page.keyboard.press("Escape")
        page.locator("#family").select_option("modules")
        page.locator(f'#assets [data-asset="{MAGNET}"]').click()
        page.locator("#mountTo").select_option("A2")
        page.locator("#mount").click()
        page.wait_for_function("flexReview.state().placed.some("+A2+")")
        record=placed(page)
        page.wait_for_function("Object.values(localStorage).some(x=>x.includes('magnetic_block_v1') && x.includes('A2'))")
        report["mounted"]=record
        print("A2 placed and written; closing process",flush=True)
        # Closing all renderers before reopening avoids retaining two 52 MB app instances
        # and GPU resources in the same software WebGL process during navigation.
        ctx.close()
        print("first process closed",flush=True)
        ctx,page=open_release(pw.chromium,profile,args.chromium,uri,report)
        assert placed(page)==record
        report["restored"]=placed(page)
        print("A2 restored in a new browser process",flush=True)
        page.locator("[data-tab=installed]").click()
        page.locator(f'#installed [data-asset="{MAGNET}"]').first.click()
        page.locator("#remove").click()
        page.wait_for_function("!flexReview.state().placed.some("+A2+")")
        report["afterRemoval"]=placed(page)
        page.locator("[data-tab=catalog]").click()
        page.locator("#family").select_option("modules")
        page.locator(f'#assets [data-asset="{THERMAL}"]').click()
        page.locator("#inspect").click()
        page.wait_for_function("flexReview.state().preview && flexReview.state().mode==='inspect'")
        assert page.locator("#clip").input_value()=="thermalLid"
        # Inspect a central region of the actual canvas, excluding the button and asset sidebar.
        box=page.locator("canvas").first.bounding_box()
        sample={"x":box["x"]+box["width"]*.20,"y":box["y"]+box["height"]*.16,
                "width":box["width"]*.47,"height":box["height"]*.60}
        snap=lambda:Image.open(io.BytesIO(page.screenshot(clip=sample))).convert("RGB")
        before=snap()
        page.locator("#play").click()
        page.wait_for_function("flexReview.state().playing")
        changed=0
        for _ in range(5):
            page.wait_for_timeout(180)
            after=snap()
            diff=ImageChops.difference(before,after)
            changed=sum(1 for r,g,b in diff.getdata() if max(r,g,b)>8)
            if changed>60:break
        assert changed>60, "Thermal lid playback produced no visible change"
        report["thermalLid"]={"clip":"thermalLid","playing":True,"changedCanvasPixels":changed,
                               "samplePixels":before.width*before.height,"channelThreshold":8}
        print("thermal movement observed",flush=True)
        with page.expect_download() as dl:page.locator("#export").click()
        payload=Path(dl.value.path()).read_bytes()
        gltf=read_glb(payload)
        outline=sum(n.get("extras",{}).get("fdt_render_layer")=="engineering" for n in gltf["nodes"])
        assert outline>0
        assert dl.value.suggested_filename=="R03_modules_flex_thermocycler_module_v2_R09.glb"
        assert digest(payload)==THERMAL_SHA256
        report["export"]={"filename":dl.value.suggested_filename,"bytes":len(payload),"sha256":digest(payload),
                          "nodes":len(gltf["nodes"]),"engineeringNodes":outline,"embeddedBuffersAndImages":True}
        assert not report["externalRequests"] and not report["pageErrors"] and not report["consoleErrors"],report
        ctx.close()
    args.out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    print("PASS",args.out,flush=True)


if __name__=="__main__":
    main()
