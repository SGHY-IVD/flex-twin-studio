"""Regenerate the embedded front-label artwork using Liberation Sans."""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def bake(font_directory, output):
    regular = font_directory / "LiberationSans-Regular.ttf"
    bold = font_directory / "LiberationSans-Bold.ttf"
    def font(path, size):
        return ImageFont.truetype(str(path), size * 2)
    output.mkdir(exist_ok=True)
    for capacity in (20, 50, 200, 1000):
        for filtered in (False, True):
            # Type is set from scratch so the product photos remain reference only.
            im = Image.new("RGB", (1344,384), "#f8f8f6")
            draw = ImageDraw.Draw(im)
            def line(y, value, face, color):
                draw.text((672, y*2), value, font=face, fill=color, anchor="mm")
            line(36, "opentrons FLEX", font(bold,28), "#202528")
            kind = "Filter Tip" if filtered else "Tip"
            line(86, f"{capacity} µL {kind}", font(bold,48), "#202326")
            line(136, "Free of human DNA, PCR inhibitors, RNase/DNase,", font(regular,19), "#313538")
            line(159, "pyrogens, and endotoxins", font(regular,19), "#313538")
            name = f"{capacity}{'_filter' if filtered else ''}.png"
            im.resize((672,192),Image.Resampling.LANCZOS).save(output/name,optimize=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("font_directory", type=Path)
    bake(parser.parse_args().font_directory, Path(__file__).resolve().parent/"labels")
