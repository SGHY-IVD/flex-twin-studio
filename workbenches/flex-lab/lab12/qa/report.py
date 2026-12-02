"""Build a Chinese offline visual review and its printable PDF from the actual workbench."""
import argparse
import base64
import hashlib
from html import escape
from io import BytesIO
import json
import math
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps
from playwright.sync_api import sync_playwright


HERE = Path(__file__).resolve().parent
GROUPS = [
    ("光照与默认装配", ["room", "overview"], "两版均按各自发布设置曝光。观察后墙和台面能否分开，以及主机内侧能否辨认。"),
    ("机身后盖", ["rear", "back-face"], "上排从已装配的主机背后观察，下排将同一主机放入工作台的单件检视。比较大平面横贯三角形的明暗断层。"),
    ("左右侧挡板", ["left", "right"], "左侧取自实验室，右侧取自工作台的单件检视。从两侧可分别辨认前、后挡板的轮廓。"),
    ("支脚与台面", ["feet", "stacker"], "两幅均保留默认 B3 堆栈器。沿桌面看主机前脚、右侧堆栈器与承托面之间的接触位置。"),
    ("底面与前门把手", ["underside", "handle"], "底面检视能同时看清四个支点；下排从主机正面查看关闭状态下把手与下窗的连结。"),
    ("横梁字标与触控屏", ["brand", "screen"], "横梁视野覆盖原有两组标记。对照触控屏的文字、色块、玻璃反射及边框附近的亮度。"),
    ("温控与热振托架", ["caddy-thermal", "caddy-heater"], "两款左侧托架均使用同一白色参考光。比较银色面板与冲孔、紧固处的高光，以及侧面的按钮结构。"),
    ("银色表面与孔口", ["caddy-thermal-right", "silver-block"], "右侧托架和铝制 96 孔温控块各用同一参考光照，在机加工孔缘和连续金属表面之间比较细节。")
]
PATCHES={"caddy-thermal-right":(706,225,764,263),"caddy-heater":(120,265,196,307)}

def patch_roughness(image, box):
    # Remove a planar lighting gradient after blurring four pixels of the full frame.
    gray=np.asarray(image.convert("L").filter(ImageFilter.GaussianBlur(4)).crop(box),dtype=float)
    y,x=np.indices(gray.shape)
    design=np.column_stack((x.ravel(),y.ravel(),np.ones(gray.size)))
    model=design@np.linalg.lstsq(design,gray.ravel(),rcond=None)[0]
    return float(np.sqrt(np.mean((gray.ravel()-model)**2)))


STYLES = """
@page{size:297mm 210mm;margin:0}*{box-sizing:border-box}
body{margin:0;background:#dfe5e2;color:#172c27;font:10pt "Noto Sans CJK SC",sans-serif}
.page{position:relative;margin:6mm auto;background:#f8f9f5;width:297mm;height:210mm;padding:8mm 12mm 10mm;break-after:page;overflow:hidden}
.page:last-child{break-after:auto}.head,.footer,.sub,.labels{display:flex;align-items:center;justify-content:space-between}
.head{color:#517167;border-bottom:.35mm solid #a1b1a8;padding-bottom:2mm;font-size:8pt;letter-spacing:.2pt}
h1,h2,p{margin:0}h1{font-size:27pt;margin-top:5mm}h2{font-size:18pt;margin:2.5mm 0 .5mm}.desc{color:#466057;font-size:9pt;line-height:1.55}
.items{margin-top:2mm}.labels{font-size:8pt;color:#45655a;margin:.8mm 0 1mm}
.double{display:grid;grid-template-columns:1fr 1fr;gap:3mm;text-align:center}.double img{width:100%;height:68mm;object-fit:contain;background:#e8eeeb;display:block}
.tit{font-size:9pt;font-weight:600;color:#243f34}.footnote{font-size:7pt;color:#45655a;margin-top:.8mm}
.footer{border-top:.25mm solid #b5c5bd;position:absolute;left:12mm;right:12mm;bottom:3mm;padding-top:1mm;color:#4a665c;font-size:7pt}
.hero{display:block;width:100%;height:135mm;object-fit:contain;margin:4mm 0 2mm}
.mono{font-family:"DejaVu Sans Mono",monospace;font-size:7.25pt}
.trip{display:grid;grid-template-columns:repeat(3,1fr);gap:2mm;margin:1.5mm 0 3mm}.trip img{width:100%;display:block}
table{border-collapse:collapse;width:100%;font-size:8.5pt;line-height:1.5;margin:2mm 0 3mm}td,th{text-align:left;padding:1mm 2mm;border-bottom:.2mm solid #becbc3}
th{color:#48695a;background:#e4ede6}.intro{font-size:10.5pt;line-height:1.7;margin-top:3mm}.data{font-size:8.3pt;line-height:1.6;color:#486257}
@media print{body{background:white}.page{margin:0}.panel{break-inside:avoid}}
"""


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def jpeg_url(image):
    output = BytesIO()
    image.convert("RGB").save(output, "JPEG", quality=93, subsampling=0, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(output.getvalue()).decode("ascii")


def vector(values):
    return "[" + ", ".join(f"{v:.3f}" for v in values) + "]"


def pose(frame):
    camera = frame["camera"]
    return f'眼位 {vector(camera["eye"])}　目标 {vector(camera["target"])}　垂直视角 {camera["fov"]}°'


def rotation(node):
    return math.degrees(math.atan2(node["world"][6], node["world"][5]))


def mechanism(frames):
    out = []
    for name in ("door-000", "door-050", "door-100"):
        nodes = {item["name"]: item for item in frames[name]["parts"]}
        upper = nodes["FRONT_UPPER_DOOR_HINGE_X"]
        lower = nodes["FRONT_LOWER_DOOR_HINGE_X"]
        pull = nodes.get("R12_FRONT_DOOR_PULL")
        a, b = rotation(upper), rotation(lower)
        value = {"upperDegrees":a, "lowerRelativeDegrees":(b-a+180)%360-180}
        if pull:
            mat = lambda obj: np.array(obj["world"]).reshape(4, 4).T
            value["pullParent"] = pull["parent"]
            value["pullInLower"] = (np.linalg.inv(mat(lower)) @ mat(pull)).tolist()
        out.append(value)
    return out


def build(before, after, target, chromium, preview, supplements, covers):
    folders = [before, after]
    reports = [json.loads((d / "capture.json").read_text()) for d in folders]
    locations = [{name: folder for name in report["views"]} for folder,report in zip(folders,reports)]
    sources = [{report["sha256"]:report["html"]} for report in reports]
    for index,alt in supplements:
        other = json.loads((alt/"capture.json").read_text())
        sources[index][other["sha256"]] = other["html"]
        for name,frame in other["views"].items():
            reports[index]["views"][name] = frame
            locations[index][name] = alt
    if reports[0]["sha256"] == reports[1]["sha256"]:
        raise ValueError("Expected two separate releases")
    required = [k for _, ids, _ in GROUPS for k in ids]
    required += ["door-000", "door-050", "door-100"]
    metrics = {"workbenchSources":sources,"views":{}}
    photos = [{}, {}]
    for name in required:
        frames = [r["views"][name] for r in reports]
        for field in ("size", "eye", "direction", "fov"):
            if not np.allclose(frames[0][field], frames[1][field], atol=1e-9):
                raise ValueError(f"Camera {field} differs in {name}")
        if frames[0]["camera"]["target"] != frames[1]["camera"]["target"]:
            raise ValueError(f"Camera target differs in {name}")
        material = frames[0]["camera"].get("materialLight",False)
        if material:
            for field in ("toneMapping", "exposure", "environmentIntensity", "lights"):
                if frames[0][field] != frames[1][field]:
                    raise ValueError(f"Reference light {field} differs in {name}")
        values = []
        for i,frame in enumerate(frames):
            path = locations[i][name] / (name + ".png")
            if sha(path) != frame["sha256"] or min(frame["percentiles"]) == max(frame["percentiles"]) or frame["calls"] <= 0:
                raise ValueError(f"Missing or invalid pixels for {path}")
            with Image.open(path) as image:
                photos[i][name] = jpeg_url(image)
            values.append({"workbenchSHA256":frame.get("sourceSHA256",reports[i]["sha256"]),**{k:frame[k] for k in ["meanLuma","percentiles","whiteFraction","sha256","exposure","calls"]}})
        metrics["views"][name] = {"camera":frames[0]["camera"],"size":frames[0]["size"],"versions":values,"matchedMaterialLighting":material}
    mechanisms = list(map(lambda r:mechanism(r["views"]), reports))
    metrics["door"] = mechanisms
    pull = [s["pullInLower"] for s in mechanisms[1]]
    if any(s["pullParent"] != "FRONT_LOWER_DOOR_HINGE_X" for s in mechanisms[1]):
        raise ValueError("The pull is missing its lower hinge")
    deviation = float(np.max(np.abs(np.array(pull) - pull[0])))
    metrics["pullRelativeTransformMaxDeviation"] = deviation
    if deviation > 1e-7:
        raise ValueError(f"Door pull drifted: {deviation}")
    machine = [n for n in reports[1]["measurements"] if n["name"] in {"R12_FLEX_FOOT_FL","R12_FLEX_FOOT_FR","R12_FLEX_FOOT_RL","R12_FLEX_FOOT_RR"}]
    stacker = [n for n in reports[1]["measurements"] if n["name"].startswith("SUPPORT_FOOT_") and n["name"].endswith("_MESH")]
    if len(machine) != 4 or len(stacker) != 4:
        raise ValueError("Expected four mounted feet on both machine and Stacker")
    lower = {n["name"]:n["bounds"][0][1] for n in machine+stacker}
    spread = (max(lower.values())-min(lower.values()))*1000
    if spread > 0.1:
        raise ValueError("Support soles are not coplanar at 0.1 mm tolerance")
    metrics["soleWorldMetres"] = lower
    pages = []
    def page(title, body):
        n=len(pages)+1
        pages.append(f'<section class="page"><div class="head"><b>FLEX TWIN STUDIO</b><span>R11 / R12　工作台视觉验收</span></div>{title}{body}<div class="footer"><span>Opentrons Flex 数字模型工作台　·　固定机位 WebGL 画面</span><span>{n:02d}</span></div></section>')
    poster = after / "scene.jpg"
    with Image.open(poster) as image:
        hero = jpeg_url(image)
    revision = reports[1]["initial"]["revision"]
    dims = " × ".join(str(v) for v in reports[1]["views"]["room"]["size"])
    page('<h1>Flex 工作台视觉对照</h1>',
         f'<p class="desc">实验室光照、机身外观、折叠前门与银色模块托架</p><img class="hero" src="{hero}"><p class="desc">R12 默认装配的实时画面。后续对照左为 R11，右为 R12；取自两版工作台的实验室场景或内置单件检视。图像尺寸 {dims}，三维渲染器为 Three.js r{escape(revision)}。</p>')
    def optical(frame):
        return f'平均亮度 {frame["meanLuma"]:.1f} / 255　亮度中位 {frame["percentiles"][1]}'
    for title, names, desc in GROUPS:
        if names[0]=="feet":
            desc += f' 按当前装配的世界坐标测得，八个支点的底面均位于 Y = {min(lower.values()):.4f} m，最大高差小于 0.01 mm。' if spread < 0.01 else f' 八个支点底面的最大高差为 {spread:.2f} mm。'
        items=[]
        for name in names:
            f=reports[0]["views"][name]
            text = escape(f["camera"]["title"])
            titles = [f"R11　{optical(f)}", f'R12　{optical(reports[1]["views"][name])}']
            items.append(f'<div class="panel"><div class="labels"><b class="tit">{text}</b><span>{escape(pose(f))}</span></div><div class="double"><div><img src="{photos[0][name]}"><p class="footnote">{titles[0]}</p></div><div><img src="{photos[1][name]}"><p class="footnote">{titles[1]}</p></div></div></div>')
        page(f'<h2>{title}</h2><p class="desc">{desc}</p>', '<div class="items">'+''.join(items)+'</div>')
    if covers:
        actions=json.loads((covers/"controls.json").read_text())
        if len(actions["clicks"]) != 8 or not actions["restoreVerified"] or actions["errors"]:
            raise ValueError("Four cover removal and restoration controls were not verified")
        states=[]
        for key,file,label in [("installedPNG","side-installed.png","四块挡板均已安装"),("oneRemovedPNG","side-one-removed.png","已执行「拆下左前侧盖」")]:
            img=covers/file
            if sha(img)!=actions[key]:
                raise ValueError(f"Panel action photograph {file} changed")
            with Image.open(img) as im:
                states.append(f'<div><img style="height:85mm" src="{jpeg_url(im)}"><p class="footnote">{label}</p></div>')
        changes=''.join(f'<tr><td>{escape(click["menuLabel"])}</td><td>{escape(click["command"])}</td><td>{sum(click["visible"].values())} / 4</td></tr>' for click in actions["clicks"])
        page('<h2>侧挡板的装拆</h2><p class="desc">同一台 R12 裸机在工作台「单件检视」中的两个状态。左前盖拆下后，从开口能看到背后部件与凹入的内壁。其余三块仍在原位。</p>','<div class="double">'+''.join(states)+'</div><p class="data">眼位 [−0.904, −0.018, −0.064]　目标 [−0.203, −0.080, −0.217]　垂直视角 33°　原图 500 × 310 像素</p><table style="font-size:7.1pt;line-height:1.05"><tr><th>工作台按钮</th><th>命令</th><th>可见挡板</th></tr>'+changes+'</table>')
        metrics["coverActions"]=actions
    patch_rows=[]
    for name,pixel_box in PATCHES.items():
        frames=[r["views"][name] for r in reports]
        scale=np.array([frames[0]["size"][0]/840,frames[0]["size"][1]/525]*2)
        box=np.round(np.array(pixel_box)*scale).astype(int).tolist()
        samples=[]
        for i in (0,1):
            with Image.open(locations[i][name]/(name+".png")) as im:
                score=patch_roughness(im,box)
                patch=im.crop(box)
                samples.append((jpeg_url(patch),score))
        metrics["views"][name]["flatPatch"]={"boxXYXY":box,"gaussianSigmaPixels":4,"planeDetrendedRMS":[q[1] for q in samples]}
        patch_rows.append(f'<div class="labels"><b>{escape(frames[0]["camera"]["title"])}</b><span>像素范围 {box}，左上角为原点</span></div><div class="double">'+''.join(f'<div><img style="height:42mm;width:100%;object-fit:contain" src="{pixel}"><p class="footnote">{"R11" if i==0 else "R12"}　低频亮度波动 {score:.2f} / 255</p></div>' for i,(pixel,score) in enumerate(samples))+'</div>')
    page('<h2>金属平面取样</h2><p class="desc">放大两处连续金属表面，取样时避开螺孔、按钮和边框。左右使用同一原始像素范围。</p>','<div class="items">'+''.join(patch_rows)+'</div><p class="data">图像显示未经平滑的原始样本。数值先对整帧灰度亮度做 4 像素高斯平滑，再在选区减去最佳拟合平面，计算残差均方根。较大的数值表示这个视角下存在更强的宽条纹或斑纹。</p>')
    series = []
    for i,v in enumerate(["R11","R12"]):
        images = []
        for index,step in enumerate([0,50,100]):
            angles = mechanisms[i][index]
            key = f"door-{step:03d}"
            images.append(f'<div><img src="{photos[i][key]}"><p class="footnote">行程 {step}%　上轴 {angles["upperDegrees"]:.1f}°　下轴相对上轴 {angles["lowerRelativeDegrees"]:.1f}°</p></div>')
        series.append(f'<strong>{v}</strong><div class="trip">{"".join(images)}</div>')
    seq = reports[1]["views"]["door-000"]
    page('<h2>前门开合与把手随动</h2><p class="desc">两版均由页面本身的开门逻辑执行。行程百分比是开门用时的比例；下轴角度描述上下窗的相对折叠。</p>',
         '<div class="items">'+''.join(series)+f'<p class="data">{escape(pose(seq))}。R12 的把手与下门板共用下铰链，三个姿态间把手相对铰链变换的最大分量差为 {deviation:.2g}。</p></div>')
    comp = ['<tr><th>位置</th><th>R11 中位亮度</th><th>R12 中位亮度</th><th>R11 近白像素</th><th>R12 近白像素</th><th>曝光 R11 / R12</th></tr>']
    for name in ["room","overview","rear","brand","screen","caddy-thermal","silver-block"]:
        f,g = [r["views"][name] for r in reports]
        comp.append(f'<tr><td>{escape(g["camera"]["title"])}</td><td>{f["percentiles"][1]}</td><td>{g["percentiles"][1]}</td><td>{f["whiteFraction"]:.2%}</td><td>{g["whiteFraction"]:.2%}</td><td>{f["exposure"]:.2f} / {g["exposure"]:.2f}</td></tr>')
    provenance = ''.join(f'<p class="data">{v} · {escape(name)}　<span class="mono">{digest}</span></p>' for v,records in zip(("R11","R12"),sources) for digest,name in records.items())
    page('<h2>摄像机与亮度记录</h2>',
         '<p class="intro">相机位置和目标使用米，垂直视角使用角度。纳入本册的每组图都核对了两版的视点、方向、视角与输出分辨率。房间照片沿用各自发布光照；托架与热块使用工作台的实物比色光，并统一环境反射强度。</p><table>'+''.join(comp)+'</table><p class="data">平均值和中位数取自整张原始 PNG 的 8 位灰度亮度，近白像素指灰度值至少为 245 的像素。图中不含界面控件。默认装配中的设备与耗材一直参与房间渲染，单件检视使用工作台内置的摄影棚。离线图册内嵌 JPEG 以控制文件大小，校验使用原始 PNG 的 SHA-256。R12 的房间与门序列取自模型定版后的工作台，默认单件光照取自调校摄影棚主灯后的发布页。</p><br>'+provenance)
    target.mkdir(parents=True,exist_ok=True)
    html=target / "Flex_Lab_R12_Visual_Review.html"
    html.write_text('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Flex 工作台视觉对照 · R12</title><style>'+STYLES+'</style><body>'+''.join(pages)+'</body></html>')
    (target / "visual-metrics.json").write_text(json.dumps(metrics,ensure_ascii=False,indent=2)+"\n")
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=chromium,args=["--no-sandbox","--disable-gpu","--disable-dev-shm-usage"])
        tab=browser.new_page()
        tab.goto(html.resolve().as_uri(),wait_until="load")
        tab.evaluate("document.fonts.ready")
        tab.pdf(path=target/"Flex_Lab_R12_Visual_Review.pdf",prefer_css_page_size=True,print_background=True)
        browser.close()
    if preview:
        preview.parent.mkdir(parents=True,exist_ok=True)
        collage=Image.new("RGB",(840,525),(227,234,227))
        for i,key in enumerate(["overview","left","rear","caddy-thermal"]):
            with Image.open(locations[1][key] / (key+".png")) as image:
                collage.paste(ImageOps.fit(image,(418,261)),((i%2)*422,(i//2)*264))
        collage.save(preview,"JPEG",quality=88,optimize=True)
    print(f"{len(pages)} pages, {len(required)} release comparisons: {html}")


if __name__ == "__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    for arg in ("before","after","output"):
        cli.add_argument(arg,type=Path)
    cli.add_argument("--chromium",default=os.getenv("CHROMIUM"));cli.add_argument("--preview",type=Path)
    cli.add_argument("--add-before",type=Path,action="append",default=[]);cli.add_argument("--add-after",type=Path,action="append",default=[])
    cli.add_argument("--covers",type=Path,help="Directory written by panels/verify_workbench.py")
    args=cli.parse_args()
    build(args.before,args.after,args.output,args.chromium,args.preview,[(0,p) for p in args.add_before]+[(1,p) for p in args.add_after],args.covers)
