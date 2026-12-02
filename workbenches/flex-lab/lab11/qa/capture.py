"""Photograph actual self-contained GLBs using fixed orthographic cameras and the R10 studio HDR."""

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
from urllib.parse import unquote, urlparse

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
HTML = """<!doctype html><meta charset=utf-8><style>body{margin:0}</style>
<script type=importmap>{"imports":{"three":"/three/build/three.module.js","three/addons/":"/three/examples/jsm/"}}</script>
<script type=module src=/studio.js></script>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--three", required=True, type=Path, help="Installed three package directory"
    )
    parser.add_argument("--hdr", required=True, type=Path)
    parser.add_argument("--chromium", default=os.environ.get("CHROMIUM"))
    parser.add_argument("--assets", nargs="+")
    parser.add_argument(
        "--views",
        nargs="+",
        choices=["front", "back", "port", "face"],
        default=["front", "back", "port", "face"],
    )
    parser.add_argument("--cameras", type=Path, default=HERE / "cameras.json")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    catalog = json.loads(args.cameras.read_text())
    keys = args.assets or list(catalog)
    for k in keys:
        if k not in catalog:
            parser.error("Unknown camera asset " + k)
    models = args.models.resolve()
    three = args.three.resolve()
    errors, requests = [], []
    output_json = args.output / "photos.json"
    settings = {
        "three": json.loads((three / "package.json").read_text())["version"],
        "hdrSHA256": hashlib.sha256(args.hdr.read_bytes()).hexdigest(),
        "rendererSHA256": hashlib.sha256((HERE / "studio.js").read_bytes()).hexdigest(),
        "exposure": 0.89,
    }
    data = {**settings, "assets": {}}
    if output_json.is_file():
        data = json.loads(output_json.read_text())
        if any(data.get(key) != value for key, value in settings.items()):
            raise ValueError("Existing screenshots use different renderer settings")

    def route(req):
        url = urlparse(req.request.url)
        if url.hostname != "flex-photo.invalid":
            requests.append(req.request.url)
            req.abort()
            return
        path = unquote(url.path)
        if path == "/":
            req.fulfill(content_type="text/html", body=HTML)
            return
        if path == "/studio.js":
            req.fulfill(content_type="text/javascript", path=HERE / "studio.js")
            return
        if path == "/studio.hdr":
            req.fulfill(content_type="application/octet-stream", path=args.hdr)
            return
        if path.startswith("/model/") and path[7:] in catalog:
            model = models / (catalog[path[7:]]["asset"] + ".glb")
            req.fulfill(content_type="model/gltf-binary", path=model)
            return
        target = (three / path.removeprefix("/three/")).resolve()
        if path.startswith("/three/") and target.is_relative_to(three) and target.is_file():
            req.fulfill(content_type="text/javascript", path=target)
            return
        req.abort()

    with sync_playwright() as p:
        b = p.chromium.launch(
            executable_path=args.chromium,
            args=[
                "--no-sandbox",
                "--use-gl=angle",
                "--use-angle=swiftshader",
                "--enable-unsafe-swiftshader",
                "--disable-dev-shm-usage",
            ],
        )
        ctx = b.new_context(
            offline=True, viewport={"width": 520, "height": 680}, device_scale_factor=1
        )
        page = ctx.new_page()
        page.set_default_timeout(180000)
        page.route("**/*", route)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.goto("http://flex-photo.invalid/")
        page.wait_for_function("Boolean(window.r11Photo)")
        for key in keys:
            spec = catalog[key]
            raw = models / (spec["asset"] + ".glb")
            digest = hashlib.sha256(raw.read_bytes()).hexdigest()
            entry = data["assets"].setdefault(
                key, {"asset": spec["asset"], "sha256": digest, "views": {}}
            )
            if entry["sha256"] != digest:
                raise ValueError("Output contains a different model: " + key)
            entry["geometry"] = page.evaluate("k=>r11Photo.load(k)", key)
            for view in args.views:
                pose = (
                    spec[view]
                    if view in ("port", "face")
                    else {"target": spec["target"], "span": spec["span"], "direction": spec[view]}
                )
                frame = page.evaluate("p=>r11Photo.frame(p)", pose)
                png = base64.b64decode(frame.pop("image"))
                target = args.output / f"{key}-{view}.png"
                target.write_bytes(png)
                with Image.open(target) as im:
                    area = ImageChops.difference(
                        im.convert("RGB"), Image.new("RGB", im.size, im.getpixel((0, 0))[:3])
                    ).getbbox()
                    if not area:
                        raise ValueError("Empty frame: " + target.name)
                entry["views"][view] = {
                    **pose,
                    **frame,
                    "sha256": hashlib.sha256(png).hexdigest(),
                    "pixelBoundingBox": area,
                }
            data["errors"] = errors
            data["externalRequests"] = requests
            output_json.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
            print(key, ",".join(args.views), flush=True)
        b.close()
    if errors or requests:
        raise SystemExit("Unexpected browser errors or external traffic; see photos.json")


if __name__ == "__main__":
    main()
