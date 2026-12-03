"""Draw the service label and operator legends, without unit-specific markings."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
SIZE = 1024
PLATE = (8, 8, 1016, 418)
DATA = (8, 446, 1016, 610)
INLET = (8, 645, 192, 774)
POWER = (221, 645, 350, 774)


def build(fonts=Path('/usr/share/fonts/truetype/dejavu')):
    atlas = Image.new('RGBA', (SIZE, SIZE))
    draw = ImageDraw.Draw(atlas)

    def font(size, bold=False):
        family = 'DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf'
        return ImageFont.truetype(str(fonts / family), size)

    ivory = (221, 222, 218)
    mid = (201, 202, 198)
    draw.rectangle(PLATE, fill=(65, 66, 64), outline=(98, 99, 95), width=2)
    word = Image.open(HERE.parents[2] / 'lab10/enclosure/wordmark.png').convert('L')
    word.thumbnail((222, 55), Image.Resampling.LANCZOS)
    logo = Image.new('RGBA', word.size, ivory)
    logo.putalpha(word)
    atlas.alpha_composite(logo, (64, 65))
    draw.text((173, 141), 'www.opentrons.com', font=font(19), fill=ivory, anchor='mm')
    draw.rounded_rectangle((42, 212, 311, 284), 10, fill=(204, 205, 200))
    draw.text((54, 227), 'S/N', font=font(16), fill=(80, 81, 79))
    draw.line((344, 37, 344, 384), fill=ivory, width=3)
    for y, size, bold, label in (
        (47, 25, True, 'PRODUCT  Opentrons FLEX'),
        (89, 23, True, 'INPUT  100–240 V AC'),
        (130, 22, True, '50/60 Hz'),
        (205, 20, False, 'Opentrons Labworks Inc.'),
        (242, 19, False, 'www.opentrons.com'),
        (280, 18, False, 'docs.opentrons.com/flex'),
    ):
        draw.text((367, y), label, font=font(size, bold), fill=ivory)
    # Only the photographed warning pictograms. The generic model carries no
    # approvals, certification logos, bar pattern, serial or machine identity.
    for y, electric in ((54, True), (140, False)):
        draw.line([(931,y),(960,y+54),(902,y+54),(931,y)], fill=mid, width=4, joint='curve')
        if electric:
            draw.polygon([(934,y+11),(922,y+34),(931,y+34),(926,y+47),
                          (943,y+23),(935,y+23)], fill=mid)
        else:
            draw.line((931,y+18,931,y+35),fill=mid,width=4)
            draw.ellipse((929,y+40,933,y+44),fill=mid)

    # The symbol centres use the same coordinates as the corresponding sockets.
    centers = [int(DATA[0] + (u + .208) / .160 * (DATA[2]-DATA[0]))
               for u in (-.184, -.153, -.121, -.080)]
    for i, (x, label) in enumerate(zip(centers, ('AUX-1','AUX-2','USB-B','Ethernet'))):
        y = 495
        if i < 2:
            draw.ellipse((x-28,y-28,x+28,y+28),outline=ivory,width=5)
            draw.ellipse((x-21,y-21,x+21,y+21),outline=ivory,width=3)
            for dx,dy in ((-7,-6),(7,-6),(-7,6),(7,6)):
                draw.ellipse((x+dx-2,y+dy-2,x+dx+2,y+dy+2),fill=ivory)
        elif i == 2:
            draw.line([(x-18,y+14),(x+18,y+14),(x+18,y-5),(x+10,y-16),
                       (x-10,y-16),(x-18,y-5),(x-18,y+14)],fill=ivory,width=5,joint='curve')
        else:
            draw.rounded_rectangle((x-32,y-25,x+32,y+26),4,outline=ivory,width=5)
            draw.rectangle((x-23,y-11,x+23,y+16),fill=ivory)
            draw.rectangle((x-11,y-18,x+11,y-10),fill=ivory)
        draw.text((x,559),label,font=font(27,True),fill=ivory,anchor='mm')

    x,y=100,705
    draw.line([(x-61,y-42),(x+61,y-42),(x+61,y+10),(x+37,y+35),
               (x-37,y+35),(x-61,y+10),(x-61,y-42)],fill=ivory,width=6,joint='curve')
    for dx,dy in ((-32,-12),(32,-12),(0,8)):
        draw.rounded_rectangle((x+dx-5,y+dy-10,x+dx+5,y+dy+10),2,fill=ivory)
    x,y=286,706
    draw.arc((x-33,y-33,x+33,y+33),-55,235,fill=ivory,width=9)
    draw.line((x,y-41,x,y-1),fill=ivory,width=9)
    return atlas


if __name__ == '__main__':
    build().save(HERE / 'rear-print.png', optimize=True)
