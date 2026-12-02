"""Build a two-by-two Chinese comparison of actual closed-window release captures."""
import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def contact(before, after, output):
    reports=[json.loads((folder/'visibility.json').read_text()) for folder in (before,after)]
    if reports[0]['stage']!='mounted' or reports[1]['stage']!='mounted':
        raise ValueError("Expected the matched installed assembly")
    if reports[0]['loaded']!=reports[1]['loaded'] or reports[0]['sha256']==reports[1]['sha256']:
        raise ValueError("Release hash or mounted assembly mismatch")
    fonts=Path('/usr/share/fonts/opentype/noto')
    def font(size,weight='Regular'):
        return ImageFont.truetype(str(fonts/f'NotoSansCJK-{weight}.ttc'),size,index=2)
    page=Image.new('RGB',(1192,766),'#F5F6F2')
    d=ImageDraw.Draw(page)
    ink='#14372C';gray='#4D655B'
    d.text((26,15),'关闭 Flex 机窗时的甲板可见度',font=font(37,'Bold'),fill=ink)
    d.text((28,73),'同一间实验室、同一套已安装耗材、同一机位。两栏的机窗均保持关闭。',font=font(19),fill=gray)
    for x,label in [(28,'R12 · 修复前'),(610,'R12.1 · 修复后')]:
        d.text((x,111),label,font=font(24,'Bold'),fill=ink)
    crops={'front':(46,101,534,311),'left':(18,87,537,308)}
    for row,(name,title) in enumerate([('front','前窗'),('left','左侧窗')]):
        y=158+row*298
        for i,(folder,r) in enumerate(zip((before,after),reports)):
            meta=r['camera'][name];capture=meta['frames'][name+'-closed-all'];key=folder/(name+'-closed-all.png')
            if meta['pose']!=reports[0]['camera'][name]['pose'] or capture['hiddenIds'] or hashlib.sha256(key.read_bytes()).hexdigest()!=capture['sha256']:
                raise ValueError("Photography controls differ")
            with Image.open(key) as source:
                sx,sy=source.width/560,source.height/350
                box=[round(coord*(sx,sy)[n%2]) for n,coord in enumerate(crops[name])]
                crop=source.crop(box).convert('RGB')
                crop.thumbnail((560,238),Image.Resampling.LANCZOS)
                # Keep the matched crop at its native aspect ratio in both versions.
                crop=crop.resize((560,round(560*crop.height/crop.width)),Image.Resampling.LANCZOS)
                page.paste(crop,(28+582*i,y))
        d.text((28,y+244),title+('  ·  D2 深孔板在黑色枪头架右侧，C2 平底板在其后方。' if row==0 else '  ·  B1 热振模块上的深孔板与 C2 平底板可从左侧观察。'),font=font(18),fill=gray)
    output.parent.mkdir(exist_ok=True,parents=True)
    page.save(output,'JPEG',quality=94,subsampling=0,optimize=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for field in ('before','after','output'):cli.add_argument(field,type=Path)
    a=cli.parse_args();contact(a.before,a.after,a.output)
