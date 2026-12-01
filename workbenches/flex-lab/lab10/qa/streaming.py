"""Check a real streamed R10 workbench, its release registry, and the timing of model GETs."""
import argparse
from collections import Counter
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from threading import Thread
from urllib.parse import unquote, urlsplit

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
PIPETTE = "R03/robot/flex_pipette_8ch"


def file_hash(path):
    h = sha256()
    with path.open("rb") as payload:
        for part in iter(lambda:payload.read(1024*1024), b""):
            h.update(part)
    return h.hexdigest()


def glbs(requests):
    return [r["path"].removeprefix("/models/").removesuffix(".glb") for r in requests
            if r["path"].startswith("/models/") and r["path"].endswith(".glb")]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",nargs="?",type=Path,default=HERE.parent/"out")
    parser.add_argument("--chromium",default=os.getenv("CHROMIUM") or ("/tmp/chromium" if Path("/tmp/chromium").exists() else None))
    parser.add_argument("--report",type=Path,default=HERE.parent/"review/streaming.json")
    args=parser.parse_args()
    base=args.out.resolve()
    manifest_path=base/"assets-r10.json"
    manifest=json.loads(manifest_path.read_bytes())
    models={asset["id"]:asset for asset in manifest["assets"]}
    assert manifest["revision"]=="R10" and len(models)==len(manifest["assets"])==129
    assert {x["model"] for x in models.values()}=={p.relative_to(base).as_posix() for p in (base/"models").rglob("*.glb")}
    for row in models.values():
        src=base/row["model"]
        assert src.stat().st_size==row["bytes"] and file_hash(src)==row["sha256"],row["id"]
    hdr=base/"studio.hdr"
    if not hdr.is_file(): hdr=HERE.parents[2]/"lab08/pack/studio.hdr"
    assert file_hash(hdr)==manifest["studioHDRSha256"]
    entry=base/"Flex_Lab_R10_Stream.html"
    report={"entry":entry.name,"htmlSha256":file_hash(entry),"manifestSha256":file_hash(manifest_path),
            "manifestRevision":"R10","verifiedIndependentGLBs":len(models),"verifiedStudioHDR":file_hash(hdr),
            "externalRequests":[],"pageErrors":[],"httpErrors":[],"consoleErrors":[]}
    class Handler(SimpleHTTPRequestHandler):
        def do_GET(self):
            if urlsplit(self.path).path=="/favicon.ico":
                self.send_response(204)
                self.end_headers()
            else:
                super().do_GET()
        def translate_path(self, path):
            if urlsplit(path).path=="/studio.hdr":return str(hdr)
            return super().translate_path(path)
        def log_message(self,*_):pass
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=base))
    origin=f"http://localhost:{server.server_port}"
    srv=Thread(target=server.serve_forever,daemon=True);srv.start()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=args.chromium,args=["--no-sandbox","--use-gl=angle",
                "--use-angle=swiftshader","--enable-unsafe-swiftshader","--disable-dev-shm-usage","--ignore-gpu-blocklist"])
            ctx=browser.new_context(viewport={"width":960,"height":625},device_scale_factor=.65)
            page=ctx.new_page();page.set_default_timeout(240000)
            report["browser"]=browser.version
            stage=["initial"]
            requests=[]
            def route(r):
                url=r.request.url
                if url.startswith(("http:","https:")) and not url.startswith(origin+"/"):
                    report["externalRequests"].append(url);r.abort();return
                r.continue_()
            ctx.route("**/*",route)
            def response(r):
                if not r.url.startswith(origin+"/"): return
                path=unquote(urlsplit(r.url).path)
                requests.append({"phase":stage[0],"path":path,"status":r.status})
                if r.status>=400: report["httpErrors"].append([path,r.status])
            ctx.on("response",response)
            page.on("websocket",lambda ws:report["externalRequests"].append(ws.url))
            page.on("pageerror",lambda e:report["pageErrors"].append(str(e)[:1300]))
            page.on("console",lambda s:report["consoleErrors"].append(s.text[:1200]) if s.type=="error" else None)
            page.goto(origin+"/"+entry.name,wait_until="commit")
            page.wait_for_function("window.flexReview && (flexReview.state().failed||flexReview.state().ready)")
            initial=page.evaluate("""() => {const s=flexReview.state();
              return {ready:s.ready,revision:s.revision,catalog:s.count,placed:s.placed,
                atlas:s.lightmap,hasCryptoSubtle:!!crypto.subtle};}""")
            assert initial["ready"] and initial["catalog"]==128 and initial["hasCryptoSubtle"],initial
            page.wait_for_function("flexReview.state().calls>0")
            registry=page.evaluate("""() => {const index=JSON.parse(document.querySelector('#flex-pack-index').textContent);
              return {models:index.models,hdr:index.external.hdr};}""")
            assert registry["models"]=={i:r["sha256"] for i,r in models.items()}
            assert registry["hdr"]==manifest["studioHDRSha256"]
            report["embeddedRegistryEntries"]=len(registry["models"])
            ids=glbs(requests)
            mounted = {r["assetId"] for r in initial["placed"]}
            started = {"R03/modules/flex_heater_shaker_module_v1_left",
                       "R04/shaker/opentrons_96_deep_well_adapter","R03/stacker/flex_stacker_gen1"}
            assert started<=mounted,mounted
            # The stacker assembly policy includes a separate deck plate and sideWindow.
            # mountAux(sideWindow) supplies the lower side panel and its access covers.
            stacker_helpers = {"R03/plates/flex_stacker_deck_plate",
                               "R03/windows/flex_stacker_right_lower_window",
                               "R03/windows/flex_stacker_window_access_cover"}
            expected = {"room"}|started|stacker_helpers
            assert Counter(ids)==Counter(expected) and PIPETTE not in ids,ids
            initial["stackerAssemblyHelpers"]=sorted(stacker_helpers)
            assert not any(r["path"]=="/studio.hdr" for r in requests)
            report["initial"]={**initial,"glbGETs":dict(Counter(ids)),"initialRequestedModelCount":len(set(ids))}
            print("room ready, assembly GETs",ids,flush=True)
            stage[0]="selected"
            page.locator("#family").select_option(models[PIPETTE]["family"])
            page.locator(f'#assets [data-asset="{PIPETTE}"]').click()
            page.wait_for_function("id=>flexReview.state().selected===id",arg=PIPETTE)
            page.evaluate("() => new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))")
            assert glbs(requests)==ids
            stage[0]="inspected"
            page.locator("#inspect").click()
            page.wait_for_function("id=>flexReview.state().preview && flexReview.state().mode==='inspect' && flexReview.state().selected===id",arg=PIPETTE)
            after=glbs([r for r in requests if r["phase"]=="inspected"])
            assert Counter(after)==Counter({PIPETTE:1}),after
            assert [r["path"] for r in requests if r["path"]=="/studio.hdr"]==["/studio.hdr"]
            assert all(r["status"]==200 for r in requests if r["path"].endswith((".glb",".hdr")))
            report["selection"]={"assetId":PIPETTE,"catalogSelectionGLBRequests":0,"previewGLBGETs":after,
                                 "sha256":models[PIPETTE]["sha256"],"previewReady":True}
            report["sameOriginResponses"]=requests
            assert not any(report[k] for k in ("externalRequests","httpErrors","pageErrors","consoleErrors")),report
            print("8-channel preview loaded on demand",flush=True)
            ctx.close();browser.close()
    finally:
        server.shutdown();srv.join();server.server_close()
    args.report.parent.mkdir(exist_ok=True,parents=True)
    args.report.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
    print("PASS",args.report,flush=True)


if __name__=="__main__":
    main()
