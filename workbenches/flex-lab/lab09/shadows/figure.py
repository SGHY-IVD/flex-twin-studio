"""Render a contact sheet from the depth-grid PNGs emitted by verify_browser.py."""
import argparse
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def figure(source,output):
    font=lambda n:ImageFont.truetype('NotoSansCJK-Regular.ttc',n)
    c=Image.new('RGB',(1050,686),'#f3f2ee');draw=ImageDraw.Draw(c)
    draw.text((26,15),'移动部件的实时阴影',font=font(29),fill='#20342b')
    draw.text((26,58),'固定光源视角　·　绿色表示深度变化超过 8 / 65,535　·　从实际 PCF 阴影贴图读取',font=font(15),fill='#39584c')
    def data(name):return np.array(Image.open(source/(name+'.png')),dtype=np.int32)
    def row(top,reference,entries,title):
        values=[data(name) for name,_ in entries];base=data(reference)
        union=np.logical_or.reduce([np.abs(im-base)>8 for im in values]);ys,xs=np.nonzero(union)
        radius=max(xs.max()-xs.min(),ys.max()-ys.min())*.63+4
        xm=(xs.max()+xs.min())/2;ym=(ys.max()+ys.min())/2
        x0,x1=max(0,int(xm-radius)),min(base.shape[1],int(xm+radius)+1)
        y0,y1=max(0,int(ym-radius)),min(base.shape[0],int(ym+radius)+1)
        layers=np.stack(values);lo,hi=np.percentile(layers[:,y0:y1,x0:x1],[2,98])
        draw.text((26,top),title,font=font(17),fill='#284b3c')
        for i,((name,label),v) in enumerate(zip(entries,values)):
            changed=np.abs(v-base)>8
            gray=np.clip(52+175*(v-lo)/max(1,hi-lo),45,235).astype('uint8')
            rgb=np.repeat(gray[:,:,None],3,axis=2);rgb[changed]=[0,139,99]
            thumb=Image.fromarray(rgb[y0:y1,x0:x1]).resize((235,187),Image.Resampling.NEAREST)
            left=26+i*254;c.paste(thumb,(left,top+32))
            draw.text((left,top+228),label,font=font(15),fill='#20342b')
            draw.text((left,top+250),f'{int(changed.sum()):,} 个采样点发生变化',font=font(12),fill='#52685f')
    row(95,'empty',[('empty','空台面'),('A2','磁力模块装入 A2'),('B2','磁力模块装入 B2'),('B2-removed','卸下模块')],'磁力模块　/　机舱照明')
    row(386,'room-0',[('room-0','关门'),('room-115','打开至 115 ms'),('room-230','打开至 230 ms'),('room-475','完全打开 / 475 ms')],'实验室房门　/　窗光')
    c.save(output,optimize=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('capture_dir',type=Path);p.add_argument('output',type=Path)
    args=p.parse_args();figure(args.capture_dir,args.output)
