"""Photograph the R12.4 and refined GLBs with the same neutral studio and camera."""
import argparse
from base64 import b64decode
from functools import partial
from http.server import ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from threading import Thread

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[2]
sys.path.insert(0, str(LAB))
from lab08.pack.build import compact, encode_glb, read_glb
from lab12.refine125.auxiliary.surface import HEPA, LID, READER, apply
from lab12.silver.compare.capture import QuietHandler


VIEWS = [
    ("HEPA/UV  /  cover and side wrap", HEPA, [0, .072, 0], [.99, .75, 1.15], .82),
    ("HEPA/UV  /  front controls", HEPA, [.3345, .026, .319], [.13, .07, 1], .068),
    ("HEPA/UV  /  captive socket", HEPA, [-.204, .134, .194], [.4, 1, .56], .022),
    ("Plate reader  /  removable illuminator", LID, [.073, .029, -.043], [.6, .9, 1.4], .153),
    ("Plate reader  /  seating face and contacts", READER, [.089, 0, -.037], [.14, 1.55, .8], .115),
    ("Vacuum  /  QC manifold quick connect", "R03/vacuum/QC/vacuum_module_v1",
     [.065, .0118, -.09374], [.53, .20, -1.1], .020),
]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("baseline", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--chromium", help="Chromium executable path")
    args = cli.parse_args()
    baseline = args.baseline.resolve()
    font = ImageFont.truetype("DejaVuSans.ttf", 19)
    sheet = Image.new("RGB", (1360, len(VIEWS)*350+40), "#F2F2EF")
    draw = ImageDraw.Draw(sheet)
    for x, header in ((12, "R12.4"), (692, "R12.5   /   auxiliary surfaces")):
        draw.text((x, 4), header, font=font, fill="#202427")

    with TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp/"three").symlink_to(baseline/"stage/lab08/node_modules/three", target_is_directory=True)
        shutil.copyfile(LAB/"lab12/silver/compare/view.js", tmp/"view.js")
        (tmp/"index.html").write_text(
            '<script type="importmap">{"imports":{"three":"/three/build/three.module.js",'
            '"three/addons/":"/three/examples/jsm/"}}</script><script type="module" src="/view.js"></script>')
        assets = {aid: i for i, aid in enumerate(sorted({v[1] for v in VIEWS}))}
        for aid, i in assets.items():
            source = baseline/"models"/(aid+".glb")
            shutil.copyfile(source, tmp/f"{i}-before.glb")
            doc, binary = apply(*read_glb(source), aid)
            (tmp/f"{i}-after.glb").write_bytes(encode_glb(compact(doc), binary))
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=tmp))
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=args.chromium, args=[
                    "--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--disable-dev-shm-usage"])
                page = browser.new_page()
                page.goto(f"http://127.0.0.1:{server.server_port}")
                page.wait_for_function("!!window.shot")
                for j, (title, aid, centre, direction, span) in enumerate(VIEWS):
                    draw.text((12, 40+350*j), title, font=font, fill="#202427")
                    for k, version in enumerate(("before", "after")):
                        spec = {"center": centre, "direction": direction, "span": span}
                        uri = page.evaluate("([url,s])=>window.shot(url,s)", [f"/{assets[aid]}-{version}.glb", spec])
                        sheet.paste(Image.open(BytesIO(b64decode(uri))).convert("RGB"), (k*680, 68+350*j))
                browser.close()
        finally:
            server.shutdown()
            server.server_close()
    sheet.save(args.output, quality=89, method=6)


if __name__ == "__main__":
    main()
