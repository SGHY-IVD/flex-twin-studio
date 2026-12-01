"""Build a labeled, unretouched side-by-side from the six raw WebGL PNGs."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
D=Path(__file__).resolve().parent
font='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
bold='/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
def f(s,b=False):return ImageFont.truetype(bold if b else font,s,index=2)
r7,r8=D/'r07',D/'r08'
size=Image.open(r7/'device.png').size
w,h=size
margin=32; gap=16;head=94; lab=48
out=Image.new('RGB',(margin*2+w*2+gap,head+3*(lab+h+14)+margin),(242,243,239));can=ImageDraw.Draw(out)
x0=margin;x1=margin+w+gap
ink=(28,37,36); mute=(77,90,88)
can.text((x0,12),'Flex 实验室  /  同机位实时渲染对照',font=f(29,True),fill=ink)
for x,text in [(x0,'R07'),(x1,'R08')]:
    can.text((x,58),text,font=f(21,True),fill=mute)
for r,(view,name) in enumerate([('device','整机与台面'),('tips','D1  /  穿过前门看枪头盒'),('shaker','B1  /  移开适配器后，掠视热振荡平台')]):
    y=head+r*(lab+h+14)
    can.line([(margin,y),(out.width-margin,y)],fill=(193,202,198),width=1)
    can.text((margin,y+4),name,font=f(23),fill=ink)
    for d,x in [(r7,x0),(r8,x1)]:
        im=Image.open(d/(view+'.png')).convert('RGB')
        if im.size != size:raise ValueError((d,view,im.size,size))
        out.paste(im,(x,y+lab))
out.save(D/'Flex_R07_R08_Comparison.jpg',quality=95,subsampling=0,optimize=True)
