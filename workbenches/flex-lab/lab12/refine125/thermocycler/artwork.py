"""Recreate the printed face artwork. The pack reads the baked RGBA atlas."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
SIZE = (1024, 512)
PINCH = (4, 4, 248, 218)
HOT = (260, 4, 504, 218)
CAL_TEXT = (10, 238, 792, 400)
DARK_LOGO = (520, 10, 712, 202)
PALE_LOGO = (734, 10, 926, 202)


def triangle(draw, cx, inset, color):
    points = [(cx - 116 + inset, 14 + inset / 2), (cx + 116 - inset, 14 + inset / 2),
              (cx, 210 - inset)]
    draw.polygon(points, fill=color)
    draw.line(points + points[:1], fill=color, width=7, joint='curve')


def build():
    from io import BytesIO
    import subprocess

    canvas = Image.new('RGBA', SIZE)
    draw = ImageDraw.Draw(canvas)
    dark = (30, 29, 25)
    for cx in (126, 382):
        for inset, tint in [(2, (222, 222, 213)), (8, (238, 210, 46)), (18, dark), (30, (239, 211, 50))]:
            triangle(draw, cx, inset, tint)
    # Re-drawn roller / hand and hot-surface symbols, seen at different depths in photo 09.
    for x, y, radius in [(105, 97, 17), (150, 74, 17)]:
        draw.ellipse((x-radius, y-radius, x+radius, y+radius), fill=dark)
        draw.ellipse((x-4, y-4, x+4, y+4), fill=(239, 211, 50))
    draw.polygon([(90, 53), (111, 54), (124, 63), (127, 82), (143, 96),
                  (149, 108), (142, 113), (126, 93), (134, 115), (128, 119),
                  (116, 95), (111, 80), (99, 68)], fill=dark)
    for dx in (-22, 0, 22):
        xy = [(382+dx, 113), (378+dx, 99), (383+dx, 87), (387+dx, 75), (383+dx, 61)]
        draw.line(xy, fill=dark, width=6, joint='curve')
    draw.line((346, 122, 418, 122), fill=dark, width=6)
    font = ImageFont.truetype('LiberationSans-Bold.ttf', 68)
    for line, y in [('Thermocycler Module', 244), ('Calibration Adapter', 320)]:
        draw.text((16, y), line, font=font, fill=(44, 44, 40), anchor='lt')
    svg = HERE / 'opentrons-droplet.svg'
    raster = subprocess.run(['inkscape', str(svg), '--export-type=png', '--export-filename=-',
                             '--export-width=182', '--export-height=181'], check=True, capture_output=True)
    mask = Image.open(BytesIO(raster.stdout)).convert('RGBA').getchannel('A')
    for box, color in [(DARK_LOGO, (45, 45, 41)), (PALE_LOGO, (186, 184, 171))]:
        ink = Image.new('RGBA', mask.size, color)
        ink.putalpha(mask)
        canvas.alpha_composite(ink, (box[0]+5, box[1]+5))
    canvas.save(HERE / 'prints.png', optimize=True)


if __name__ == '__main__':
    build()
