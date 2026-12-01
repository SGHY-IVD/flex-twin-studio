"""Arrange external reference images beside fixed-pose deployment captures for review."""
import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent
VIEWS = {
    "heater_rear": ("Heater-Shaker · 裸机端面", "官网后侧斜视图。对照夹轨、端面和长边金属壳。实验室默认状态与官网热态指示灯不同。"),
    "deep": ("B1 · 96 深孔适配器", "官网将接触面表现为连续的浅圆凹座。中心通孔、竖向导爪和角部独立保留。"),
    "hepa_top": ("HEPA / UV · 上盖", "对照盖板、固定顶框和银色侧围。厂家图中的开盖工具槽沿原有几何保留。"),
    "reader": ("吸光度读板器 · 可卸光源盖", "左图裁自整机带盖视角，右侧两图展示独立盖。比对顶盖厚度、石墨色面与边缘。"),
    "stacker": ("Flex Stacker · 塔体", "官网图中塔内已装载板，模型只显示独立堆栈。明亮塔壳与深色观察窗的边界可直接对照。"),
    "vac_exploded": ("真空泵 · 控制箱", "对照银色外壳、石墨盖与独立控制区。接头、密封圈和脚垫使用各自的表面参数。"),
}
W = 1296
CW = 396
CH = 220
LEFT = 40
COLS = (LEFT,450,860)
BG = "#f6f6f2"
INK = "#202927"
MUTED = "#4d5b56"
FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"


def txt(draw, xy, s, size, color=INK):
    draw.text(xy, s, font=ImageFont.truetype(FONT,size),fill=color)


def contain(image, size):
    return ImageOps.contain(image,size,Image.Resampling.LANCZOS)


def source_image(directory, key):
    img = Image.open(directory/("ref_"+key+".png")).convert("RGBA")
    if key=="reader":
        w,h=img.size
        crop=tuple(round(a*b) for a,b in zip((.49,.175,.915,.392),(w,h,w,h)))
    else:
        crop=img.getchannel("A").point(lambda a: 255 if a>=238 else 0).getbbox()
    img=img.crop(crop)
    canvas=Image.new("RGB",img.size,"white")
    canvas.paste(img,mask=img.getchannel("A"))
    return canvas


def cell(canvas,img,x,y,bg="white"):
    canvas.paste(bg,(x,y,x+CW,y+CH))
    img=contain(img,(CW,CH))
    canvas.paste(img,(x+(CW-img.width)//2,y+(CH-img.height)//2))


def board(args,keys,filename,scene=False):
    row_h=316
    start=118
    h=start+row_h*(len(keys)+int(scene))+25
    canvas=Image.new("RGB",(W,h),BG)
    draw=ImageDraw.Draw(canvas)
    txt(draw,(LEFT,16),"Flex Lab  /  模块外观对照",34)
    txt(draw,(LEFT,76),"Opentrons 官方原图",20)
    txt(draw,(COLS[1],76),"R08 · 原版",20)
    txt(draw,(COLS[2],76),"R09 · 修订版",20)
    y=start
    if scene:
        txt(draw,(LEFT,y),"B1 · 设备安装实拍",21)
        ref=Image.open(args.images/"ref_real_heater.jpg").convert("RGB")
        # Same official installation photo; crop to its physical module and deck.
        w,h=ref.size
        ref=ref.crop(tuple(round(a*b) for a,b in zip((.20,.205,.88,.86),(w,h,w,h))))
        old=Image.open(args.r08_scene)
        new=Image.open(args.r09_scene)
        for x,im in zip(COLS,(ref,old,new)):
            cell(canvas,im,x,y+38)
        txt(draw,(LEFT,y+263),"左图是实验室实拍，装有孔板并使用不同甲板。右侧两列使用同一台 Flex 的同机位，比较外壳、夹轨与接触面。",16,MUTED)
        y+=row_h
    for key in keys:
        title,caption=VIEWS[key]
        txt(draw,(LEFT,y),title,21)
        for i,image in enumerate((source_image(args.images,key),Image.open(args.r08/(key+".png")),Image.open(args.r09/(key+".png")))):
            cell(canvas,image,COLS[i],y+38,"white" if i==0 else "#b7c2bc")
        txt(draw,(LEFT,y+263),caption,16,MUTED)
        y+=row_h
    canvas.save(args.output/filename,quality=92,optimize=True,subsampling=0)


def catalog_handoff(args):
    # Raster inputs originate from ../catalog/render.py. A newer single-asset
    # capture can replace only the relevant input after a material iteration.
    sources=json.loads((ROOT/"face_samples.json").read_text())["views"]
    by_key={row["id"]:row for row in sources}
    frames={}
    def raster(root,index,view,asset):
        folder=args.deep_override if root==args.r09 and index==64 and args.deep_override else root
        path=folder/f"{index:03}-{view}.jpg"
        record=json.loads((folder/"render-inputs.json").read_text()).get(asset)
        if not record and root==args.r08:
            # Earlier baseline frames recorded camera coordinates before a
            # per-image renderer receipt was added to the catalog's capturer.
            ref_model=ROOT.parents[1]/"models"/(asset+".glb")
            record={"glb":hashlib.sha256(ref_model.read_bytes()).hexdigest(),
                    "camera":json.loads((folder/"cameras.json").read_text())[asset],
                    "environment":None,"browser":None,"settings":None}
        if not record:
            raise ValueError(f"No R09 GLB provenance for {asset}")
        frames.setdefault(asset,{})["R09" if root==args.r09 else "R08"]={
            "glbSha256":record["glb"],"imageSha256":hashlib.sha256(path.read_bytes()).hexdigest(),
            "viewIndex":view,"frame":record["camera"][view],"environmentSha256":record["environment"],
            "browser":record["browser"],"rendererSettingsSha256":record["settings"],
        }
        return Image.open(path).convert("RGB")
    rows=[
        ("real_heater",5,0,"R03/modules/flex_heater_shaker_module_v1_left","B1 · 加热振荡器",
         "厂家实拍中安装了孔板。右侧以相同机位比较独立模块，保留对应 Flex 托架；重点看夹轨与银色外壳。"),
        ("deep",64,1,"R04/shaker/opentrons_96_deep_well_adapter","B1 · 96 深孔适配器",
         "产品图库可见 96 个浅圆凹座和中心安装孔。右侧保留原轮廓，并以烘焙法线表达圆弧加工面。"),
        ("hepa_top",3,0,"R03/hepa/flex_hepa_uv_module","HEPA / UV · 维护盖和固定框",
         "上方两块面均为石墨色。银灰侧壁、操作按键与密封缝保留各自的明暗和反射特征。"),
        ("reader",9,0,"R03/modules/opentrons_flex_lid_absorbance_plate_reader_module","读板器 · 独立光源盖",
         "左栏裁自厂家整机图，只比较上表面及边沿。右侧是可卸光源盖本体。"),
        ("stacker",24,0,"R03/stacker/flex_stacker_gen1","Flex Stacker · 观察窗",
         "厂家图带耗材，图库模型为独立塔体。两侧加载状态不同，可比较外壳与观察窗边界。"),
        ("vac_exploded",36,0,"R03/vacuum/common/vacuum_control_box","真空泵 · 控制箱",
         "箱体侧面银灰、顶盖石墨、前端接头为暖金属色；其他小端口沿用各自的颜色和表面。"),
    ]
    for suffix,title,subset in [
            ("B1-official-and-glb.jpg","B1  /  加热振荡器与深孔适配器",rows[:2]),
            ("module-covers-and-pump.jpg","模块  /  顶盖、观察窗与真空泵",rows[2:])]:
        height=148+len(subset)*322
        canvas=Image.new("RGB",(W,height),BG);draw=ImageDraw.Draw(canvas)
        txt(draw,(LEFT,12),title,33)
        txt(draw,(LEFT,71),"Opentrons 官方参考",20)
        txt(draw,(COLS[1],71),"R08 · 原始 GLB",20)
        txt(draw,(COLS[2],71),"R09 · 修订 GLB",20)
        y=116
        for key,index,view,asset,header,note in subset:
            if key=="real_heater":
                ref=Image.open(args.images/"ref_real_heater.jpg").convert("RGB")
                w,h=ref.size
                ref=ref.crop(tuple(round(a*b) for a,b in zip((.20,.18,.86,.86),(w,h,w,h))))
            else:
                ref=source_image(args.images,key)
            txt(draw,(LEFT,y),header,21)
            for col,im in zip(COLS,(ref,raster(args.r08,index,view,asset),raster(args.r09,index,view,asset))):
                cell(canvas,im,col,y+38,"white" if col==LEFT else "#b8babc")
            txt(draw,(LEFT,y+268),note,16,MUTED)
            y+=322
        canvas.save(args.output/suffix,quality=93,subsampling=0,optimize=True)
    receipt={
        "method":"Official source crop in left column. Released GLB geometry, matched R08/R09 cameras in the two right columns. Both use the same neutral studio lighting. Manufacturer optics and lighting are unspecified. Camera poses are approximate relative to the original product illustrations.",
        "sourceImages":{k:{"image":by_key[k]["image"],"sha256":by_key[k]["sha256"]} for k,*_ in rows},
        "assets":frames,
    }
    (args.output/"capture-sources.json").write_text(json.dumps(receipt,indent=2)+"\n")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for field in ("images","r08","r09","output"):
        p.add_argument(field,type=Path)
    p.add_argument("--catalog",action="store_true",help="Use the paired outputs of ../catalog/render.py")
    p.add_argument("--deep-override",type=Path,help="Latest single-asset catalog capture of the deep adapter")
    p.add_argument("--r08-scene",type=Path)
    p.add_argument("--r09-scene",type=Path)
    args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    if args.catalog:
        catalog_handoff(args)
        return
    board(args,("heater_rear","deep","hepa_top","reader"),"official-modules-r09.jpg",bool(args.r08_scene and args.r09_scene))
    board(args,("stacker","vac_exploded"),"official-stacker-vacuum-r09.jpg")


if __name__=="__main__":
    main()
