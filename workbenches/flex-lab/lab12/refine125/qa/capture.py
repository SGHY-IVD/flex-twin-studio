"""Compare two releases under fixed lighting, crop, orientation and exposure."""
import argparse
from base64 import b64decode
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from threading import Thread

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--three", type=Path)
    parser.add_argument("--chromium")
    parser.add_argument("--views", nargs="+")
    parser.add_argument("--palettes", action="store_true", help="also render the portable thermocycler GLB variants")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    specs = json.loads((HERE / "views.json").read_text())
    if args.views:
        specs = [s for s in specs if s["key"] in args.views]
    rows = []
    with TemporaryDirectory() as tmp:
        site = Path(tmp)
        for name, root in (("before", args.before), ("after", args.after)):
            (site / name).symlink_to((root / "models").resolve(), target_is_directory=True)
        (site / "three").symlink_to((args.three or args.before / "stage/lab08/node_modules/three").resolve(),
                                     target_is_directory=True)
        (site / "studio.hdr").symlink_to((args.before / "studio.hdr").resolve())
        shutil.copyfile(HERE / "view.js", site / "view.js")
        (site / "index.html").write_text('<!doctype html><meta charset="utf-8"><script type="importmap">'
            '{"imports":{"three":"/three/build/three.module.js","three/addons/":"/three/examples/jsm/"}}'
            '</script><script type="module" src="/view.js"></script>')
        server = ThreadingHTTPServer(("127.0.0.1",0), partial(Quiet, directory=site))
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=args.chromium, args=["--no-sandbox",
                    "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--disable-dev-shm-usage"])
                page = browser.new_page()
                page.on("pageerror", lambda error: print(error, flush=True))
                page.goto(f"http://127.0.0.1:{server.server_port}")
                page.wait_for_function("!!window.captureHardware", timeout=90000)
                for spec in specs:
                    frames = []
                    for rev in ("before", "after"):
                        raw = page.evaluate("async ([url,s])=>await captureHardware(url,s)",
                                            [f"/{rev}/{spec['asset']}.glb",spec])
                        pic = Image.open(BytesIO(b64decode(raw))).convert("RGB")
                        frames.append(np.asarray(pic, dtype="int16"))
                        pic.save(args.out / f"{spec['key']}-{rev}.jpg", quality=94, subsampling=0)
                    delta = np.abs(frames[1] - frames[0]).mean(axis=2)
                    rows.append({"view":spec["key"], "rgbChangedByAtLeast4":round(float((delta>=4).mean()),5)})
                    print(spec["key"], rows[-1]["rgbChangedByAtLeast4"], flush=True)
                if args.palettes:
                    cyc = next(s for s in json.loads((HERE/"views.json").read_text()) if s["key"]=="cycler")
                    for name in ("factory","ink","sand"):
                        raw = page.evaluate("async ([url,s])=>await captureHardware(url,s)",
                                            [f"/after/{cyc['asset']}.glb",{**cyc,"palette":name}])
                        pic = Image.open(BytesIO(b64decode(raw))).convert("RGB")
                        pic.save(args.out/f"variant-{name}.jpg",quality=94,subsampling=0)
                browser.close()
        finally:
            server.shutdown()
            server.server_close()
    (args.out / "pixel-differences.json").write_text(json.dumps(rows, indent=2) + "\n")


if __name__ == "__main__":
    main()
