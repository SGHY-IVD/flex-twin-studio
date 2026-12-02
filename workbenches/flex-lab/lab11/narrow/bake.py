"""Rebuild authored identity and subtle anisotropy-free, tileable mould/finish maps."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import numpy as np

HERE=Path(__file__).resolve().parent


def nameplate(n):
    img=Image.new("RGB",(480,480),(35,36,36));d=ImageDraw.Draw(img)
    d.rounded_rectangle((2,2,477,477),radius=5,outline=(39,40,40),width=2)
    fonts="/usr/share/fonts/truetype/dejavu/"
    # Scale outlines to the measured width and height in the 1280-px official front view.
    for txt,face,box,cy,ink in (("FLEX","DejaVuSans-Oblique",(232,78),120,(0,136,223)),
              ("1000 µL","DejaVuSans-Bold",(365,88),247,(233,234,233)),
              (f"{n}-Channel","DejaVuSans",(251,48),346,(194,195,194))):
        font=ImageFont.truetype(fonts+face+".ttf",120)
        mask=Image.new("L",(900,220));ImageDraw.Draw(mask).text((17,3),txt,fill=255,font=font)
        mask=mask.crop(mask.getbbox()).resize(box,Image.Resampling.LANCZOS)
        img.paste(ink,((480-box[0])//2,cy-box[1]//2),mask)
    img.save(HERE/f"label-{n}.png",optimize=True)


def back_tag():
    im=Image.new("RGB",(165,288),(196,196,192));d=ImageDraw.Draw(im)
    fonts="/usr/share/fonts/truetype/dejavu/"
    d.text((12,12),"FLEX",font=ImageFont.truetype(fonts+"DejaVuSans.ttf",22),fill=(106,107,104))
    d.line((12,47,151,47),fill=(128,128,125),width=1)
    # A schematic print field. No serial, hardware ID, or scannable device code is copied.
    for y in range(58,215,4):
        d.line((13,y,151,y),fill=((116,117,114) if y%12 else (89,91,88)),width=1+(y%7==0))
    d.line((13,239,144,239),fill=(118,120,117),width=2)
    d.line((13,251,109,251),fill=(122,124,120),width=2)
    im.save(HERE/"rear-label.png",optimize=True)


def grain():
    rng=np.random.default_rng(584)
    a=rng.normal(0,1,(96,96));dx=np.roll(a,1,0)-np.roll(a,-1,0);dy=np.roll(a,1,1)-np.roll(a,-1,1)
    dx*=.062;dy*=.062
    normals=np.stack([-dx,-dy,np.ones_like(a)],axis=-1)
    normals=normals/np.linalg.norm(normals,axis=-1,keepdims=True)
    Image.fromarray(np.clip((.5*normals+.5)*255,0,255).astype('uint8')).save(HERE/"satin-normal.png",optimize=True)


if __name__=="__main__":
    nameplate(1);nameplate(8);back_tag();grain()
