"""Generate same-camera model photograph panels, a common-scale overview, and pixel changes."""

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
PAPER = "#f5f5f0"
INK = "#193830"
MUTED = "#546760"
NAMES = {"front": "正面全身", "back": "安装背面", "port": "安装接口近景", "face": "正面细节"}
FONT_DIR = Path("/usr/share/fonts/opentype/noto")


def font(px, bold=False):
    filename = "NotoSansCJK-Bold.ttc" if bold else "NotoSansCJK-Regular.ttc"
    return ImageFont.truetype(str(FONT_DIR / filename), px, index=2)


def scale(draw, x, y, px_per_m, length_mm):
    end = x + round(px_per_m * length_mm / 1000)
    draw.line((x, y, end, y), fill=INK, width=3)
    for edge in [x, end]:
        draw.line((edge, y - 6, edge, y + 6), fill=INK, width=2)
    draw.text((end + 10, y), f"{length_mm} mm", font=font(17), fill=MUTED, anchor="lm")


def verified_image(folder, asset, view, record):
    path = folder / f"{asset}-{view}.png"
    if hashlib.sha256(path.read_bytes()).hexdigest() != record["sha256"]:
        raise ValueError(f"PNG digest mismatch: {path}")
    return Image.open(path).convert("RGB")


def delta(a, b):
    r, g, blue = ImageChops.difference(a, b).split()
    histogram = ImageChops.lighter(r, ImageChops.lighter(g, blue)).histogram()
    return sum(histogram[9:])


def common_scale(catalog, records, folder, out, view):
    # Photograph all five finished models at an equal physical image scale.
    # Common registration marks the lower image-plane silhouette, not a mounting datum.
    ppm = 1450
    keys = [k for k in catalog if k != "plate"]
    col = 298
    tallest = max(
        (
            records[k]["views"][view]["pixelBoundingBox"][3]
            - records[k]["views"][view]["pixelBoundingBox"][1]
        )
        * ppm
        / records[k]["views"][view]["pixelsPerMetre"]
        for k in keys
    )
    stage_height = max(690, round(tallest) + 46)
    height = stage_height + 162
    sheet = Image.new("RGB", (col * len(keys) + 64, height), PAPER)
    draw = ImageDraw.Draw(sheet)
    draw.text((32, 18), f"R11 工具全库 · {NAMES[view]}", font=font(36, True), fill=INK)
    scale(draw, sheet.width - 250, 53, ppm, 100)
    stage = Image.new("RGB", (col * len(keys), stage_height), "#d4dada")
    for j, key in enumerate(keys):
        meta = records[key]["views"][view]
        im = verified_image(folder, key, view, meta)
        if j == 0:
            stage.paste(im.getpixel((0, 0)), (0, 0, stage.width, stage.height))
        crop = im.crop(meta["pixelBoundingBox"])
        ratio = ppm / meta["pixelsPerMetre"]
        size = tuple(max(1, round(n * ratio)) for n in crop.size)
        fitted = crop.resize(size, Image.Resampling.LANCZOS)
        stage.paste(
            fitted, (round((j + 0.5) * col - fitted.width / 2), stage.height - 18 - fitted.height)
        )
    sheet.paste(stage, (32, 86))
    for j, key in enumerate(keys):
        draw.text(
            (32 + (j + 0.5) * col, height - 48),
            catalog[key]["label"],
            font=font(20, True),
            fill=INK,
            anchor="mm",
        )
    sheet.save(out / f"R11-lineup-{view}.jpg", quality=94, subsampling=0)


def detail_preview(catalog, records, folder, out):
    views = {
        "single": "face",
        "eight": "port",
        "head200": "face",
        "head1000": "port",
        "gripper": "port",
        "plate": "face",
    }
    cols, cell_w, cell_h = 3, 320, 403
    width, height = 32 * 2 + cols * cell_w, 92 + cell_h * 2 + 17
    sheet = Image.new("RGB", (width, height), PAPER)
    draw = ImageDraw.Draw(sheet)
    draw.text((32, 15), "工具铭牌与安装接口", font=font(34, True), fill=INK)
    draw.text((width - 32, 33), "Flex Lab  /  R11", font=font(20), fill=MUTED, anchor="rm")
    for n, (key, view) in enumerate(views.items()):
        record = records[key]["views"][view]
        source = verified_image(folder, key, view, record)
        source.thumbnail((301, 333), Image.Resampling.LANCZOS)
        x = 32 + (n % cols) * cell_w
        y = 83 + (n // cols) * cell_h
        draw.text((x, y), catalog[key]["label"], font=font(20, True), fill=INK)
        sheet.paste(source, (x, y + 35))
        ppm = record["pixelsPerMetre"] * source.height / record["size"][1]
        scale(draw, x + 5, y + source.height + 49, ppm, 10)
    sheet.save(out / "R11-details.jpg", quality=92, subsampling=0)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("before", type=Path)
    ap.add_argument("after", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--cameras", type=Path, default=HERE / "cameras.json")
    ap.add_argument("--assets", nargs="+")
    args = ap.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    base = json.loads((args.before / "photos.json").read_text())
    release = json.loads((args.after / "photos.json").read_text())
    catalog = json.loads(args.cameras.read_text())
    for field in ["exposure", "hdrSHA256", "three", "rendererSHA256"]:
        if base[field] != release[field]:
            raise ValueError(f"Lighting or renderer differs: {field}")
    if any(r.get("errors") or r.get("externalRequests") for r in [base, release]):
        raise ValueError("A capture has browser errors or network requests")
    metrics = {}
    keys = args.assets or list(catalog)
    for key in keys:
        b, a = base["assets"][key], release["assets"][key]
        if b["asset"] != a["asset"] or b["sha256"] == a["sha256"]:
            raise ValueError(f"Expected distinct revisions of the same asset: {key}")
        views = ["front", "back", "face", "port"]
        photo_w, photo_h = b["views"]["front"]["size"]
        tile_w = photo_w + 18
        margin = 32
        sheet = Image.new("RGB", (2 * margin + len(views) * tile_w - 18, 2 * photo_h + 265), PAPER)
        draw = ImageDraw.Draw(sheet)
        draw.text((margin, 10), catalog[key]["label"], font=font(41, True), fill=INK)
        draw.text(
            (margin, 70), "R10 与 R11 · 固定正交相机、摄影棚 HDR 与曝光", font=font(22), fill=MUTED
        )
        rows = [141, 141 + photo_h + 84]
        changes = {}
        for j, view in enumerate(views):
            left, right = b["views"][view], a["views"][view]
            for field in ["target", "direction", "span", "eye", "size", "pixelsPerMetre"]:
                if left[field] != right[field]:
                    raise ValueError(f"Camera differs: {key}/{view}/{field}")
            old = verified_image(args.before, key, view, left)
            new = verified_image(args.after, key, view, right)
            changes[view] = delta(old, new)
            x = margin + j * tile_w
            for i, image in enumerate([old, new]):
                y = rows[i]
                draw.text((x, y - 30), "R10" if i == 0 else "R11", font=font(20, True), fill=INK)
                draw.text((x + 60, y - 30), NAMES[view], font=font(20), fill=MUTED)
                sheet.paste(image, (x, y))
                mm = 50 if view in ("front", "back") else 10
                scale(draw, x + 12, y + photo_h + 17, right["pixelsPerMetre"], mm)
        sheet.save(args.output / f"{key}-comparison.jpg", quality=94, subsampling=0)
        metrics[key] = {
            "asset": a["asset"],
            "baselineSHA256": b["sha256"],
            "releaseSHA256": a["sha256"],
            "pixelsChangedOver8": changes,
        }
    if keys == list(catalog):
        if "plate" in catalog:
            detail_preview(catalog, release["assets"], args.after, args.output)
        for view in ["front", "back"]:
            common_scale(catalog, release["assets"], args.after, args.output, view)
    (args.output / "comparison.json").write_text(
        json.dumps(
            {"hdrSHA256": release["hdrSHA256"], "exposure": release["exposure"], "assets": metrics},
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
