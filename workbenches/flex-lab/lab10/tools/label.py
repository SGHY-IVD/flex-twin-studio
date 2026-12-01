"""Rasterize the verified three-line eight-channel front-panel legend."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent


def label_png():
    import io
    # An authored ink decal. The source photography and manufacturer's PDF are never embedded.
    im = Image.new("RGBA",(512,430),(35,39,42,255))
    draw = ImageDraw.Draw(im)
    regular = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    bold = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    for text, font, size, y, color in (("FLEX","/usr/share/fonts/truetype/dejavu/DejaVuSans-BoldOblique.ttf",83,92,(42,143,180,255)),
                        ("1000 µL",bold,81,211,(222,225,224,255)),
                        ("8-Channel",regular,48,316,(209,211,210,255))):
        draw.text((256,y),text,font=ImageFont.truetype(font,size),fill=color,anchor="mm")
    buf=io.BytesIO(); im.save(buf,"PNG",optimize=True);return buf.getvalue()


if __name__ == "__main__":
    (HERE/"eight-channel-ink.png").write_bytes(label_png())
