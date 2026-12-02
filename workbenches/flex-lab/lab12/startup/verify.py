"""Run release-page startup checks against real WebGL, embedded data and chunked HTTP."""

import argparse
from contextlib import contextmanager
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading

from playwright.sync_api import sync_playwright


PHASES = ["document", "graphics", "room", "structure", "materials", "assembly", "frame", "rendered", "interactive"]
TRACK = """(() => {
  const samples = window.startSamples = [];
  let old = '';
  const capture = () => {
    const s = document.querySelector('#startup');
    if (!s || !document.querySelector('#startup-detail')) return;
    const detail = document.querySelector('#startup-detail').textContent;
    const phase = document.querySelector('#startup-label').textContent;
    const hidden = s.hidden;
    const guard = Array.from(document.querySelectorAll('[data-workbench]')).every(n => n.inert && n.getAttribute('aria-hidden') === 'true' && getComputedStyle(n).visibility === 'hidden');
    const value = document.querySelector('#startup-progress').value;
    const key = JSON.stringify([phase, detail, hidden, guard, value]);
    if (key !== old) samples.push({phase, detail, hidden, guard, value});
    old = key;
  };
  new MutationObserver(capture).observe(document, {childList:true, subtree:true, attributes:true, characterData:true});
  document.addEventListener('DOMContentLoaded', capture);
})();"""


@contextmanager
def server(directory):
    release = threading.Event()
    class Handler(SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.path != "/models/room.glb":
                return super().do_GET()
            if self.server.fail:
                self.send_error(503, "Room model unavailable")
                return
            path = directory / "models/room.glb"
            self.send_response(200)
            self.send_header("Content-Type", "model/gltf-binary")
            self.send_header("Content-Length", str(path.stat().st_size))
            self.end_headers()
            try:
                with path.open("rb") as stream:
                    self.wfile.write(stream.read(4 * 1024 * 1024))
                    release.wait(timeout=90)
                    while chunk := stream.read(256 * 1024):
                        self.wfile.write(chunk)
            except (BrokenPipeError, ConnectionResetError):
                pass
    http = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(directory)))
    http.fail = True
    thread = threading.Thread(target=http.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{http.server_port}", http, release
    finally:
        release.set()
        http.shutdown()
        http.server_close()


def get_summary(page):
    info = page.evaluate("""() => ({
      marks: performance.getEntriesByType('mark').filter(m => m.name.startsWith('flex.startup.')).map(m => [m.name.slice(13),Math.round(m.startTime)]),
      samples: window.startSamples,
      ready: window.flexReview.state().ready,
      workspaceVisible: !!document.querySelector('#view').getClientRects().length && [...document.querySelectorAll('[data-workbench]')].every(n => !n.inert)
    })""")
    assert info["ready"] and info["workspaceVisible"]
    assert [p for p, _ in info["marks"]] == PHASES, info["marks"]
    assert all(s["guard"] and s["value"] < 7 for s in info["samples"] if not s["hidden"])
    marks = info.pop("marks")
    info["stageElapsedMs"] = {key: end - start for (key, start), (_, end) in zip(marks, marks[1:])}
    samples = info.pop("samples")
    info["phases"] = list(dict.fromkeys(s["phase"] for s in samples if not s["hidden"]))
    reads = [s["detail"] for s in samples if s["phase"] == "正在读取实验室模型" and "MiB" in s["detail"]]
    assert len(reads) >= 2, reads
    info["realReadings"] = [reads[0], reads[len(reads)//2], reads[-1]]
    info["guardedUntilFirstFrame"] = True
    return info


def run(args):
    out, photos = args.path.resolve(), args.images.resolve()
    photos.mkdir(parents=True, exist_ok=True)
    offline, stream = out / "Flex_Lab_R12.html", out / "Flex_Lab_R12_Stream.html"
    result = {
        "sha256": {p.name: sha256(p.read_bytes()).hexdigest() for p in [offline, stream]},
        "timingContext": "Local Chromium software WebGL at 460×320. The stream test pauses at 4 MiB to take two screenshots. Values are elapsed stage times in this run, not hardware or transfer benchmarks.",
    }
    with server(out) as (url, http, transfer), sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium, args=[
            "--no-sandbox", "--disable-gpu-watchdog", "--use-angle=swiftshader",
            "--enable-unsafe-swiftshader", "--disable-dev-shm-usage"])
        result["browser"] = browser.version + " / SwiftShader"
        static = browser.new_page(java_script_enabled=False, viewport={"width":390,"height":844})
        static.goto(offline.as_uri())
        assert static.locator("noscript p").is_visible()
        assert static.locator("main").get_attribute("inert") is not None and not static.locator("main").is_visible()
        static.keyboard.press("Tab")
        assert static.locator("main :focus").count() == 0
        result["withoutJavaScript"] = "Static cover and instructions visible; catalog and controls inert, hidden and unfocusable"
        static.close()
        print("Static startup complete", flush=True)

        page = browser.new_page(viewport={"width":460,"height":320})
        page.set_default_timeout(180_000)
        page.add_init_script(TRACK)
        page.goto(url + "/" + stream.name, wait_until="domcontentloaded")
        page.locator("#startup-retry").wait_for()
        failure = page.locator("#startup-detail").inner_text()
        assert "models/room.glb" in failure and page.locator("#startup-retry").evaluate("n=>n===document.activeElement")
        assert not page.locator("main").is_visible()
        print("Recovery screen complete", flush=True)
        http.fail = False
        page.locator("#startup-retry").click()
        page.wait_for_function("document.querySelector('#startup-detail')?.textContent.includes('4.0 /')")
        room_bar = page.locator("#startup-progress").evaluate("n=>n.value")
        assert 2 < room_bar < 3, room_bar
        result["progressAt4MiB"] = room_bar
        page.set_viewport_size({"width":1366,"height":768})
        version = page.locator(".launch-revision").inner_text().strip().replace(".", "_")
        page.screenshot(path=photos/f"Flex_Lab_{version}_Startup_Desktop.jpg", quality=92, animations="allow")
        page.set_viewport_size({"width":390,"height":844})
        page.emulate_media(reduced_motion="reduce")
        assert page.locator(".launch-hero").evaluate("n=>getComputedStyle(n).animationName")== "none"
        rect = page.locator("#startup-title").bounding_box()
        assert 0 <= rect["x"] <= 390 - rect["width"]
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        page.screenshot(path=photos/f"Flex_Lab_{version}_Startup_Mobile.jpg", quality=92)
        page.locator("#search").evaluate("n=>n.focus()")
        assert page.locator("main :focus").count() == 0
        page.set_viewport_size({"width":460,"height":320})
        print("Both viewport screenshots complete", flush=True)
        transfer.set()
        page.locator("#startup").wait_for(state="hidden")
        print("Stream first frame drawn", flush=True)
        result["stream"] = get_summary(page)
        result["errorAndRetry"] = {"error":failure, "focus":"retry", "samePageRetryRecovered":True}
        result["mobile"] = {"viewport":[390,844], "titleBounds":rect, "reducedMotion":"none"}
        if page.evaluate("flexReview.state().mode") == "walk":
            page.keyboard.press("Escape")
        page.locator("#inspect").click()
        page.wait_for_function("window.flexReview.state().preview")
        print("Single model inspection complete", flush=True)
        assert page.locator("#startup").is_hidden()
        assert page.evaluate("performance.getEntriesByName('flex.startup.document').length") == 1
        result["singleAsset"] = {"mode":page.evaluate("window.flexReview.state().mode"),"startupRestarts":0}
        page.close()

        page = browser.new_page(viewport={"width":460,"height":320})
        page.add_init_script(TRACK)
        page.set_default_timeout(180_000)
        requests = []
        page.on("request", lambda req: requests.append(req.url) if req.url.startswith(("http:", "https:")) else None)
        page.goto(offline.as_uri(),wait_until="domcontentloaded")
        page.locator("#startup").wait_for(state="hidden")
        print("Offline first frame drawn", flush=True)
        result["offline"] = get_summary(page)
        assert not requests
        assert any("页" in reading for reading in result["offline"]["realReadings"])
        result["offline"]["httpRequests"] = requests
        browser.close()
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("--chromium", default=None)
    parser.add_argument("--images", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    summary = run(args)
    args.output.write_text(json.dumps(summary,indent=2,ensure_ascii=False)+"\n")
    print(args.output, flush=True)
