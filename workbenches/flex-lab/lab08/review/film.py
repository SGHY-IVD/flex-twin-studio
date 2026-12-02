"""Assemble the actual WebGL frames into an explicitly labeled review film."""
from pathlib import Path
import subprocess
from PIL import Image,ImageDraw,ImageFont
D=Path(__file__).resolve().parent
font='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
heavy='/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
def f(s,b=False):return ImageFont.truetype(heavy if b else font,s,index=2)
main=sorted((D/'r08orbit/device-frames').glob('*.jpg'))
a=sorted((D/'r07motion/shaker-frames').glob('*.jpg'))
b=sorted((D/'r08motion/shaker-frames').glob('*.jpg'))
if not main or len(a)!=len(b) or not a or len(main)<24:raise ValueError((len(main),len(a),len(b)))
# Each screen is resized only for the final 1024×576 video layout.
w,h=1024,576
out=D/'Flex_R08_Orbit.mp4'
p=subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pixel_format','rgb24','-video_size',f'{w}x{h}','-r','12','-i','pipe:0','-an','-c:v','libx264','-preset','medium','-crf','16','-pix_fmt','yuv420p','-movflags','+faststart',str(out)],stdin=subprocess.PIPE)
ink=(35,47,44); paper=(239,241,236)
def feed(frame):p.stdin.write(frame.convert('RGB').tobytes())
def tag(frame,label):
    panel=Image.new('RGBA',frame.size,(0,0,0,0));d=ImageDraw.Draw(panel)
    d.rounded_rectangle((20,18,245,60),radius=8,fill=(24,38,34,196))
    d.text((32,22),label,font=f(21),fill='white')
    return Image.alpha_composite(frame.convert('RGBA'),panel)
for path in main:
    with Image.open(path) as img:feed(tag(img.convert('RGB').resize((w,h),Image.Resampling.LANCZOS),'R08  /  闭门整机绕视'))
for pa,pb in zip(a,b):
    frame=Image.new('RGB',(w,h),paper);d=ImageDraw.Draw(frame)
    d.text((24,40),'B1  /  热振荡平台掠视',font=f(32,True),fill=ink)
    d.text((24,96),'R07',font=f(25,True),fill=ink);d.text((w//2+24,96),'R08',font=f(25,True),fill=ink)
    for path,x in [(pa,0),(pb,w//2)]:
        with Image.open(path) as img:frame.paste(img.convert('RGB').resize((w//2,288),Image.Resampling.LANCZOS),(x,155))
    d.text((24,484),'两版采用同一相机轨迹，临时移开 B1 适配器。',font=f(22),fill=ink)
    feed(frame)
p.stdin.close()
if p.wait()!=0:raise RuntimeError('ffmpeg exited with error')
print(out,len(main),len(a),round((len(main)+len(a))/12,3))
