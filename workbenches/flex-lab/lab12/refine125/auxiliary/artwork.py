"""Bake the small lettering atlas. Provide the white Opentrons droplet from the manual."""
from argparse import ArgumentParser
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("droplet", type=Path, help="white droplet SVG already rasterized with transparency")
    cli.add_argument("--font", default="DejaVuSans.ttf")
    cli.add_argument("--output", type=Path, default=Path(__file__).with_name("panel-markings.png"))
    args = cli.parse_args()
    size = (512, 128)
    alpha = Image.new("L", size)
    ink = ImageDraw.Draw(alpha)
    for caption, box in (("FAN", (0, 0, 140, 59)), ("UV LIGHT", (148, 0, 390, 59))):
        font = ImageFont.truetype(args.font, 39)
        center = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
        ink.text(center, caption, font=font, anchor="mm", fill=255)
    drop = Image.open(args.droplet).convert("RGBA").getchannel("A")
    drop = drop.crop(drop.getbbox()).resize((41, 41), Image.Resampling.LANCZOS)
    alpha.paste(drop, (5, 78))
    ink.text((56, 98), "Plate Reader Module", font=ImageFont.truetype(args.font, 42), anchor="lm", fill=255)
    atlas = Image.new("RGBA", size, "white")
    atlas.putalpha(alpha)
    atlas.save(args.output, optimize=True)


if __name__ == "__main__":
    main()
