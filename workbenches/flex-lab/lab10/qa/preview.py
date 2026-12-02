"""Render normalized action poses from actual portable GLBs and compare their images."""

import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path
from urllib.parse import urlparse, unquote

from PIL import Image, ImageDraw, ImageFont, ImageChops
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
HTML = """<!doctype html><meta charset="utf-8"><body style="margin:0">
<script type="importmap">{"imports":{"three":"/vendor/build/three.module.js","three/addons/":"/vendor/examples/jsm/"}}</script>
<script type="module" src="/qa/preview.js"></script></body>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", type=Path)
    parser.add_argument("audit", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--shot", required=True, action="append", metavar="ASSET_ID=CLIP")
    parser.add_argument(
        "--background",
        choices=["light", "dark"],
        default="light",
        help="Contrast background; lighting and exposure stay fixed",
    )
    parser.add_argument(
        "--angle",
        choices=["upper", "lower"],
        default="upper",
        help="Inspect tops or undersides from a pair of opposing azimuths",
    )
    parser.add_argument("--focus", choices=["asset", "target"], default="asset")
    parser.add_argument(
        "--strict-visible",
        action="store_true",
        help="Require at least two changed pixels at delta > 8/255 in an inspected view",
    )
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    items = {a["asset"]: a for a in json.loads(args.audit.read_text())["assets"]}
    source = None
    errors = []
    blocked = []
    summary = []

    def route(req):
        url = urlparse(req.request.url)
        if url.hostname != "flex-proof.invalid":
            blocked.append(url.hostname)
            req.abort()
            return
        name = unquote(url.path)
        if name == "/":
            req.fulfill(content_type="text/html", body=HTML)
            return
        if name == "/asset.glb" and source is not None:
            req.fulfill(content_type="model/gltf-binary", path=source)
            return
        for prefix, folder in [("/qa/", HERE), ("/vendor/", HERE / "node_modules/three")]:
            if name.startswith(prefix):
                f = (folder / name.removeprefix(prefix)).resolve()
                if f.is_relative_to(folder.resolve()) and f.is_file():
                    req.fulfill(content_type="text/javascript", path=f)
                    return
        req.abort()

    with sync_playwright() as pw:
        exe = os.environ.get("CHROMIUM")
        if not exe and Path("/tmp/chromium").is_file():
            exe = "/tmp/chromium"
        browser = pw.chromium.launch(
            executable_path=exe,
            args=[
                "--no-sandbox",
                "--use-gl=angle",
                "--use-angle=swiftshader",
                "--enable-unsafe-swiftshader",
                "--ignore-gpu-blocklist",
                "--disable-dev-shm-usage",
            ],
        )
        ctx = browser.new_context(
            offline=True, viewport={"width": 520, "height": 356}, device_scale_factor=1
        )
        page = ctx.new_page()
        page.set_default_timeout(120000)
        page.route("**/*", route)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto("http://flex-proof.invalid/")
        page.wait_for_function("window.flexActionProof!==undefined")
        previous = None
        for shot in args.shot:
            aid, name = shot.split("=", 1)
            item = items[aid]
            clip = next(c for c in item["clips"] if c["name"] == name)
            if aid != previous:
                source = (args.models / (aid + ".glb")).resolve()
                if not source.is_relative_to(args.models.resolve()):
                    raise ValueError(aid)
                if hashlib.sha256(source.read_bytes()).hexdigest() != item["sha256"]:
                    raise ValueError("Audit refers to different asset bytes: " + aid)
                if name not in page.evaluate("flexActionProof.load()"):
                    raise ValueError("Animation missing from imported GLB: " + name)
                previous = aid
            phases = [0, 0.5, 1]
            if clip["observedShape"] == "returns-to-start":
                phases = sorted({0, 0.25, 0.5, 0.75, 1, round(clip["peakPhase"], 6)})
            proof = page.evaluate(
                "args=>flexActionProof.panels(args)",
                {
                    "clipName": name,
                    "phases": phases,
                    "directions": (
                        [[0.8, 0.55, 1], [-0.7, 1, -0.8]]
                        if args.angle == "upper"
                        else [[0.7, -0.22, 1], [-0.55, -0.35, -1]]
                    ),
                    "background": "#d3d9d8" if args.background == "light" else "#46575b",
                    "focus": args.focus,
                },
            )
            folder = args.out / (aid.replace("/", "__") + "__" + name)
            folder.mkdir(exist_ok=True)
            draw_rows = []
            views = []
            for vi, view in enumerate(proof["views"]):
                frames = []
                for phase, data in zip(phases, view.pop("images")):
                    im = Image.open(io.BytesIO(base64.b64decode(data))).convert("RGB")
                    im.save(folder / f"view-{vi+1}-{phase:.6f}.png")
                    frames.append(im)
                delta = []
                for im in frames:
                    r, g, b = ImageChops.difference(im, frames[0]).split()
                    hist = ImageChops.lighter(r, ImageChops.lighter(g, b)).histogram()
                    delta.append(sum(hist[9:]))
                views.append({**view, "changedPixelsAbove8VsStart": delta})
                draw_rows.append(frames)
            visible = any(max(v["changedPixelsAbove8VsStart"]) >= 2 for v in views)
            summary.append(
                {
                    "asset": aid,
                    "clip": name,
                    "sha256": item["sha256"],
                    "observedShape": clip["observedShape"],
                    "phases": phases,
                    "durationSeconds": proof["durationSeconds"],
                    "focus": args.focus,
                    "angle": args.angle,
                    "background": args.background,
                    "boundsMetres": proof["boundsMetres"],
                    "visibleChangeInCapturedViews": visible,
                    "views": views,
                }
            )
            w, h = draw_rows[0][0].size
            panel = Image.new("RGB", (len(phases) * w, 2 * h + 85), "#f0f0ec")
            dr = ImageDraw.Draw(panel)
            font = ImageFont.truetype("DejaVuSans.ttf", 20)
            dr.text((12, 5), aid + "  /  " + name, font=font, fill="#183934")
            for i, phase in enumerate(phases):
                dr.text(
                    (i * w + 12, 38),
                    f'{phase:.1%}  |  {phase*clip["durationSeconds"]:.2f} s',
                    font=font,
                    fill="#31594f",
                )
            for vi, frames in enumerate(draw_rows):
                for j, im in enumerate(frames):
                    panel.paste(im, (j * w, 76 + vi * h))
            panel.save(folder / "poses.jpg", quality=94, subsampling=0)
            print(
                name,
                "pixel change visible" if visible else "no change in captured views",
                flush=True,
            )
        browser.close()
    (args.out / "preview.json").write_text(
        json.dumps({"clips": summary, "externalRequests": blocked, "errors": errors}, indent=2)
        + "\n"
    )
    if (
        errors
        or blocked
        or (args.strict_visible and any(not c["visibleChangeInCapturedViews"] for c in summary))
    ):
        raise SystemExit("See preview.json for unmet conditions")


if __name__ == "__main__":
    main()
