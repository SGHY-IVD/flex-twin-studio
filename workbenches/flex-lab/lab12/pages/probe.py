"""Exercise a staged Pages project subpath in Chromium with local TLS and WebGL 2."""

import argparse
import base64
from functools import partial
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlsplit
from urllib.request import urlopen

from playwright.sync_api import sync_playwright


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def probe(site, report_dir, chromium):
    report_dir.mkdir(parents=True, exist_ok=True)
    root_path = "/" + site.name + "/"
    lab_path = root_path + "flex-lab/"
    handler = partial(QuietHandler, directory=str(site.parent))
    with TemporaryDirectory() as temporary, ThreadingHTTPServer(
        ("127.0.0.1", 0), handler
    ) as server:
        cert, key = [Path(temporary) / name for name in ("cert.pem", "key.pem")]
        subprocess.run(
            [
                "openssl",
                "req",
                "-x509",
                "-newkey",
                "rsa:2048",
                "-nodes",
                "-days",
                "1",
                "-subj",
                "/CN=localhost",
                "-addext",
                "subjectAltName=IP:127.0.0.1",
                "-keyout",
                key,
                "-out",
                cert,
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(cert, key)
        server.socket = tls.wrap_socket(server.socket, server_side=True)
        Thread(target=server.serve_forever, daemon=True).start()
        origin = f"https://127.0.0.1:{server.server_port}"
        try:
            with urlopen(
                origin + root_path, context=ssl.create_default_context(cafile=str(cert))
            ) as root:
                root_content = root.read()
                assert (
                    root.status == 200
                    and root_content == (site / "index.html").read_bytes()
                )
            with sync_playwright() as pw:
                browser = pw.chromium.launch(
                    executable_path=chromium,
                    args=[
                        "--no-sandbox",
                        "--use-angle=swiftshader",
                        "--enable-unsafe-swiftshader",
                        "--disable-dev-shm-usage",
                        "--disable-gpu-watchdog",
                    ],
                )
                page = browser.new_page(
                    ignore_https_errors=True,
                    viewport={"width": 848, "height": 510},
                    device_scale_factor=0.75,
                )
                page.goto(origin + root_path, wait_until="domcontentloaded")
                link = page.locator('a[href="./flex-lab/"]')
                link.wait_for(state="visible", timeout=60000)
                href = link.evaluate("a=>a.href")
                assert href == origin + lab_path
                print("Project root and lab link verified", flush=True)
                page.add_init_script(
                    """
                  const originalMark=performance.mark.bind(performance);
                  performance.mark=(name, options)=>{
                    const mark=originalMark(name,options);
                    if(name==='flex.startup.rendered' && !window.pagesFrame){
                      const gl=document.querySelector('#view'), snapshot=document.createElement('canvas');
                      snapshot.width=Math.min(640,gl.width);
                      snapshot.height=Math.round(gl.height*snapshot.width/gl.width);
                      snapshot.getContext('2d').drawImage(gl,0,0,snapshot.width,snapshot.height);
                      window.pagesFrame=snapshot.toDataURL('image/jpeg', .85).split(',')[1];
                    }
                    return mark;
                  };
                """
                )
                requests, errors = [], []
                page.on(
                    "request",
                    lambda r: (
                        requests.append(r.url)
                        if r.url.startswith(("http:", "https:"))
                        else None
                    ),
                )
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on(
                    "response",
                    lambda r: (
                        errors.append(str(r.status) + " " + r.url)
                        if r.status >= 400
                        else None
                    ),
                )
                page.goto(href, wait_until="domcontentloaded", timeout=180000)
                page.wait_for_function(
                    "window.flexReview?.state().ready && document.querySelector('#startup').hidden",
                    timeout=240000,
                )
                result = page.evaluate(
                    """() => {
                  const state=flexReview.state(), index=JSON.parse(document.querySelector('#flex-pack-index').textContent);
                  return {href:location.pathname,secure:isSecureContext,sha256API:!!crypto.subtle,mode:state.mode,
                    ready:state.ready,drawCalls:state.calls,registryCount:Object.keys(index.models).length,
                    catalogCount:state.count,firstRenderedFrameMs:Math.round(performance.getEntriesByName('flex.startup.rendered')[0].startTime),firstContentfulPaintMs:Math.round(performance.getEntriesByName('first-contentful-paint')[0]?.startTime||0)};
                }"""
                )
                (report_dir / "frame.jpg").write_bytes(
                    base64.b64decode(page.evaluate("window.pagesFrame"))
                )
                from PIL import Image, ImageStat

                with Image.open(report_dir / "frame.jpg") as frame:
                    assert (
                        max(ImageStat.Stat(frame).stddev) > 3
                    ), "Empty first rendered frame"
                print("Captured WebGL first frame and network requests", flush=True)
                browser.close()
        finally:
            server.shutdown()
    unexpected = [url for url in requests if not url.startswith(origin + lab_path)]
    initial = sorted(
        {urlsplit(u).path[len(lab_path) :] for u in requests if u.endswith(".glb")}
    )
    assert (
        result["ready"]
        and result["secure"]
        and result["sha256API"]
        and result["drawCalls"] > 0
    )
    assert 0 < len(initial) < result["registryCount"] and "models/room.glb" in initial
    assert not unexpected and not errors, (unexpected, errors)
    result.update(
        rootHTTPStatus=200,
        rootLabLink=urlsplit(href).path,
        labIndexSHA256=hashlib.sha256(
            (site / "flex-lab/index.html").read_bytes()
        ).hexdigest(),
        rootIndexSHA256=hashlib.sha256(root_content).hexdigest(),
        initialModels=initial,
        initialModelCount=len(initial),
        externalRequests=unexpected,
        browserErrors=errors,
        websiteBytes=sum(p.stat().st_size for p in site.rglob("*") if p.is_file()),
    )
    (report_dir / "https.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "site",
        type=Path,
        help="Directory named like the GitHub project, with the original root index and flex-lab/",
    )
    parser.add_argument("report_dir", type=Path)
    parser.add_argument("--chromium")
    options = parser.parse_args()
    probe(options.site.resolve(), options.report_dir, options.chromium)
