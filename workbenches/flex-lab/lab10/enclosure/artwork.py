"""Rebuild the embedded print/relief atlas using Pillow and the local wordmark."""
from pathlib import Path
import argparse
import math
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
SIZE = 2048
REAR = (8,8,1544,1488)
LOGO = (8,1512,680,1620)
SIDE_L = (1560,8,1756,488)
SIDE_R = (1774,8,1970,488)
PLATE = (1054,1520,2014,1840)
POWER = (752,1560,856,1636)
PORTS = (8,1690,1032,1850)


def build(fonts):
    atlas = Image.new('RGBA',(SIZE,SIZE))
    draw = ImageDraw.Draw(atlas)
    def f(size, italic=False):
        return ImageFont.truetype(str(fonts/('DejaVuSans-Oblique.ttf' if italic else 'DejaVuSans.ttf')),size)
    def rear(u,y):
        return (round(REAR[0]+(u+.40)/.80*(REAR[2]-REAR[0])),
                round(REAR[1]+(.673-y)/.77*(REAR[3]-REAR[1])))
    def line(xy,width,fill):
        draw.line([rear(*p) for p in xy],fill=fill,width=width,joint='curve')
    # Panel relief from the Quickstart rear view. Two upper joggle notches
    # and two cropped corners belong to one removable cover.
    route=[(-.376,.209),(-.325,.209),(-.323,.205),(-.323,.193),(-.318,.189),
           (-.302,.189),(-.298,.193),(-.298,.206),(-.295,.209),(.263,.209),
           (.266,.205),(.266,.193),(.270,.189),(.284,.189),(.289,.193),
           (.289,.206),(.293,.209),(.375,.209),(.379,.205),(.379,-.011),
           (.368,-.011),(.368,-.028),(.250,-.028),(.247,-.014),(-.214,-.014),
           (-.217,-.028),(-.367,-.028),(-.367,-.011),(-.379,-.011),(-.379,.206),(-.376,.209)]
    line([(u,y-.0009) for u,y in route],3,(79,80,80,255))
    line(route,3,(21,22,24,255))
    # Baked slots have a neutral reflected lower lip. Keep the surrounding
    # original powder coat visible through the transparent portions of the atlas.
    def slot(u,v,w,h):
        a,b=rear(u-w/2,v+h/2);c,d=rear(u+w/2,v-h/2)
        rad=max(1,round(min(c-a,d-b)*.4))
        draw.rounded_rectangle((a,b+1,c,d+1),rad,fill=(85,85,85,255))
        draw.rounded_rectangle((a,b,c,d-1),rad,fill=(18,19,20,255))
    for center in (-.241,0,.241):
        slot(center,.644,.070,.009)
    for center in (-.107,.107):
        radius, cy = .056, .317
        for ix in range(-7,8):
            u = ix*.007
            length=2*math.sqrt(max(0,radius**2-u**2))
            # Cross-braces break the long louvers into three spans.
            for lo,hi in ((-length/2,-.020),(-.014,.014),(.020,length/2)):
                if hi-lo>.005:
                    slot(center+u,cy+(hi+lo)/2,.0038,hi-lo)
        for i in (0,1,2,3):
            angle=math.pi/4+i*math.pi/2
            u=center+.068*math.cos(angle);v=cy+.068*math.sin(angle)
            x,y=rear(u,v)
            draw.ellipse((x-4,y-4,x+4,y+4),fill=(58,58,58,255),outline=(28,28,28,255))
            draw.line((x-2,y+1,x+2,y-1),fill=(23,23,23,255))
    # The original production mark sits above the left end of the status lens.
    # The manufacturer word is a cropped alpha mask from the manufacturer SVG.
    word=Image.open(HERE/'wordmark.png').convert('L')
    word.thumbnail((471,99),Image.Resampling.LANCZOS)
    p=Image.new('RGBA',word.size,(237,239,241,255));p.putalpha(word)
    atlas.alpha_composite(p,(14,1525))
    draw.text((495,1565),'FLEX',font=f(71,True),fill=(52,169,218),anchor='lm')
    for region,start in ((SIDE_L,1),(SIDE_R,5)):
        x0,y0,x1,y1=region
        for i in range(4):
            y=y0+32+i*120
            draw.text(((x0+x1)//2,y),f'USB-{start+i}',font=f(22),fill=(191,195,199),anchor='mm')
    # Data-port silkscreen. The type labels are published by Opentrons.
    for q,name in zip((.15,.345,.545,.80),('AUX-1','AUX-2','USB-B','ETHERNET')):
        x=PORTS[0]+(PORTS[2]-PORTS[0])*q
        draw.text((x,1770),name,font=f(37),fill=(194,198,201),anchor='mm')
    draw.text((804,1590),'I   O',font=f(43),fill=(203,204,204),anchor='mm')
    # The documentation publishes a specimen with a blank serial label.
    # Use the printed identity and input rating, keeping the serial field clear.
    x0,y0,x1,y1=PLATE
    draw.rounded_rectangle(PLATE,17,fill=(180,181,178),outline=(144,145,143),width=3)
    logo=word.resize((188,40),Image.Resampling.LANCZOS)
    ink=Image.new('RGBA',logo.size,(46,49,50,255));ink.putalpha(logo)
    atlas.alpha_composite(ink,(x0+36,y0+31))
    draw.text((x0+254,y0+48),'FLEX',font=f(49,True),fill=(53,55,55),anchor='lm')
    draw.text((x0+37,y0+135),'MODEL  FLX1',font=f(37),fill=(55,57,56),anchor='lm')
    draw.text((x0+37,y0+200),'100–240 V AC   50/60 Hz',font=f(31),fill=(55,57,56),anchor='lm')
    draw.text((x0+37,y0+260),'Opentrons Labworks Inc.',font=f(28),fill=(61,62,61),anchor='lm')
    draw.rounded_rectangle((x0+515,y0+155,x1-32,y1-35),9,outline=(130,132,132),width=3)
    draw.text((x0+533,y0+182),'ROBOT SERIAL NUMBER',font=f(17),fill=(107,109,108),anchor='lm')
    return atlas


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--fonts',type=Path,default=Path('/usr/share/fonts/truetype/dejavu'))
    cli.add_argument('--output',type=Path,default=HERE/'enclosure-atlas.png')
    args=cli.parse_args()
    build(args.fonts).save(args.output,optimize=True)
