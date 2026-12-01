"""Compose side-by-side image pairs and report exact image and camera differences."""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat

HERE=Path(__file__).resolve().parent
PLAN=json.loads((HERE/'shots.json').read_text(encoding='utf-8'))


def font(filename,size):
    return ImageFont.truetype(str(filename),size,index=2)


def sheet(before, after, views, title, out, fonts, columns=('R08','R09'), suffixes=('','')):
    pad, gap, cell, top = 32, 16, 760, 104
    boxes = []
    for name,caption in views:
        pair=[Image.open(folder/(name+suffix+'.png')).convert('RGB')
              for folder,suffix in zip((before,after),suffixes)]
        if pair[0].size!=pair[1].size:
            raise ValueError(f'Mismatched {name} screenshot dimensions')
        height=round(pair[0].height*cell/pair[0].width)
        boxes.append((caption,[im.resize((cell,height),Image.Resampling.LANCZOS) for im in pair]))
    panel=Image.new('RGB',(pad*2+cell*2+gap,top+pad+sum(50+pair[0].height for _,pair in boxes)), '#f5f5f0')
    draw=ImageDraw.Draw(panel)
    draw.text((pad,12),title,font=font(fonts[1],30),fill='#172c2b')
    for x,version in zip((pad,pad+cell+gap),columns):
        draw.text((x,61),version,font=font(fonts[1],23),fill='#32544d')
    y=top
    for caption,pair in boxes:
        draw.line((pad,y,panel.width-pad,y),fill='#b7c6bf',width=1)
        draw.text((pad,y+3),caption,font=font(fonts[0],22),fill='#213834')
        y += 40
        panel.paste(pair[0],(pad,y));panel.paste(pair[1],(pad+cell+gap,y))
        y += pair[0].height+10
    panel.save(out,quality=95,subsampling=0,optimize=True)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('before',type=Path); cli.add_argument('after',type=Path); cli.add_argument('out',type=Path)
    cli.add_argument('--regular',type=Path,default=Path('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'))
    cli.add_argument('--bold',type=Path,default=Path('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'))
    args=cli.parse_args(); args.out.mkdir(exist_ok=True,parents=True)
    baseline,revised=[json.loads((d/'capture.json').read_text()) for d in (args.before,args.after)]
    results={}
    for key in PLAN:
        a=baseline['captures'][key];b=revised['captures'][key]
        for field in ('size','exposure','pose'):
            if a[field]!=b[field]: raise ValueError(f'{key} changed {field}')
        left,right=[Image.open(d/(key+'.png')).convert('RGB') for d in (args.before,args.after)]
        diff=ImageChops.difference(left,right)
        red,green,blue=diff.split()
        maxdiff=ImageChops.lighter(red,ImageChops.lighter(green,blue))
        pixels=left.width*left.height
        results[key]={'mean_absolute_rgb_difference':round(sum(ImageStat.Stat(diff).mean)/3,3),
                      'fraction_max_channel_delta_greater_than_8':round(sum(maxdiff.histogram()[9:])/pixels,5)}
    for field in ('eye','direction'):
        if any(abs(a-b)>1e-6 for a,b in zip(baseline['captures']['immersive'][field],revised['captures']['immersive'][field])):
            raise ValueError(f'First person camera differs in {field}')
    (args.out/'pair-checks.json').write_text(json.dumps(results,indent=2)+'\n')
    fonts=(args.regular,args.bold)
    main_views=[(k,PLAN[k]['title']) for k in ('chamber','rack','heater','plate','carboy')]
    sheet(args.before,args.after,main_views,'Flex 实验室  /  材质与结构细节',args.out/'Flex_R08_R09_Materials.jpg',fonts)
    other_views=[('immersive','第一人称 · 同一机位对准前门'),('rack-seam',PLAN['rack-seam']['title']),('rack-mounted',PLAN['rack-mounted']['title']),
                 ('heater-body',PLAN['heater-body']['title']),('rails',PLAN['rails']['title'])]
    sheet(args.before,args.after,other_views,'Flex 实验室  /  交互与装配',args.out/'Flex_R08_R09_Workbench.jpg',fonts)
    if 'rails-unlit' in revised['captures'] and 'chamber-unlit' in revised['captures']:
        views=[('rails','左右灯带与扩散罩'),('chamber','后壁、甲板与已安装部件')]
        for name,_ in views:
            on=revised['captures'][name]
            off=revised['captures'][name+'-unlit']
            if on['pose']!=off['pose'] or on['exposure']!=off['exposure']:
                raise ValueError(f'Lighting camera/exposure differs for {name}')
            if on['sha256']==off['sha256']:
                raise ValueError(f'Lighting switch produced identical images for {name}')
        sheet(args.after,args.after,views,'Flex 实验室  /  R09 机内工作灯',args.out/'Flex_R09_Worklights.jpg',
              fonts,columns=('关闭','开启'),suffixes=('-unlit',''))


if __name__=='__main__':
    main()
