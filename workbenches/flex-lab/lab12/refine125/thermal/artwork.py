"""Author the small hardware prints seen in reference photographs 02, 10, 13, 14 and 17."""
from math import cos, pi, sin
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
SIZE = (1024, 512)
HEAT = (4, 4, 200, 164)
POWER = (211, 8, 319, 116)
TEMP_CADDY = (4, 171, 504, 333)
SHAKER_CADDY = (4, 343, 504, 505)
FLEX_BADGE = (520, 5, 1016, 127)
IDENTITY = (520, 142, 1016, 318)


def draw_atlas():
    atlas = Image.new("RGBA", SIZE)
    ink = ImageDraw.Draw(atlas)
    wordmark = Image.open(HERE.parents[2] / "lab10/enclosure/wordmark.png").convert("L")

    def font(size, italic=False):
        return ImageFont.truetype("DejaVuSans-Oblique.ttf" if italic else "DejaVuSans.ttf", size)

    def word(x, y, width, color):
        mask = wordmark.resize((width, round(width * wordmark.height / wordmark.width)), Image.Resampling.LANCZOS)
        layer = Image.new("RGBA", mask.size, color)
        layer.putalpha(mask)
        atlas.alpha_composite(layer, (x, y))

    def drop(x, y, diameter, color):
        # Open ring around the droplet, as printed on the caddy tray.
        r = diameter / 2
        box = (x-r, y-r, x+r, y+r)
        ink.arc(box, -78, 260, fill=color, width=round(diameter*.11))
        pts = [(x, y-r*.59)]
        for angle in range(-36, 218, 6):
            a = angle * pi / 180
            pts.append((x+r*.36*cos(a), y+r*.17+r*.36*sin(a)))
        ink.polygon(pts, fill=color)

    dark, yellow, white = (35,34,30), (247,215,37), (232,232,222)
    for triangle, color, radius in [
        ([(16,16),(188,16),(102,154)], white, 11),
        ([(19,19),(185,19),(102,150)], yellow, 8),
        ([(31,31),(173,31),(102,141)], dark, 5),
        ([(40,36),(164,36),(102,132)], yellow, 3),
    ]:
        ink.polygon(triangle, fill=color)
        ink.line([*triangle, triangle[0]], fill=color, width=radius, joint="curve")
    ink.line([(65,46),(139,46)], fill=dark, width=5)
    for x in (83,101,119):
        ink.line([(x+3.6*sin(t*pi*2/40),59+t) for t in range(44)], fill=dark, width=4)

    # On the outboard end, the break in the ring faces the module.
    ink.arc((226,22,304,100), -55, 235, fill=white, width=10)
    ink.line([(265,11),(265,57)], fill=white, width=10)

    for region, caption in ((TEMP_CADDY,"Temperature Module"), (SHAKER_CADDY,"Heater Shaker Module")):
        x, y, right, bottom = region
        center = (x+right)/2
        gray = (82,84,83)
        drop(center, y+57, 106, gray)
        ink.text((center, bottom-22),caption,anchor="mm",font=font(32),fill=gray)

    x,y,r,b=FLEX_BADGE
    ink.rounded_rectangle((x+2,y+2,r-2,b-2),radius=5,fill=(23,26,31))
    drop(x+51,(y+b)/2,62,(232,234,227))
    word(x+99,y+36,248,(239,240,233))
    ink.text((x+359,(y+b)/2),"FLEX",font=font(43,True),anchor="lm",fill=(48,139,202))

    x,y,r,b=IDENTITY
    ink.rounded_rectangle((x+3,y+3,r-3,b-3),radius=4,fill=(35,36,38),outline=(122,123,119),width=3)
    word(x+24,y+26,130,(238,238,230))
    ink.text((x+25,y+81),"www.opentrons.com",font=font(15),fill=(225,225,217))
    ink.line([(x+194,y+22),(x+194,b-20)],fill=(175,177,171),width=2)
    for j,line in enumerate(("Heater-Shaker Module","36 V DC    6.1 A","Opentrons Labworks Inc.")):
        ink.text((x+213,y+32+j*38),line,font=font(18),fill=(231,231,224))
    return atlas


if __name__ == "__main__":
    draw_atlas().save(HERE / "thermal-prints.png", optimize=True)
