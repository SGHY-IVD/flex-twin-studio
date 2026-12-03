"""Print the Chinese visual handoff from actual same-camera review frames."""
import argparse
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

PAGES = [
    ("甲板与固定承力架", [
        ("frame","固定承力板与十根梁","单独显示承力架。6 根横梁、4 根纵梁和开孔板恢复银色，26 个背面安装块暂沿用黑色。"),
        ("deck","可拆甲板","甲板与机身共用银漆外观。蓝色角夹、透明被动角夹与中心金属螺钉各自保留材质。")]),
    ("主机后盖与工具挂座", [
        ("rear","电源摇臂与铭牌","铭牌移至开关上方。背面双圆格栅所在区域在照片和 STEP 中均为连续钣金，已去掉旧图案。"),
        ("mount","未装移液器的双挂座","银色导向销、两列触点、实际沉孔与白色对齐线跟随挂座运动。独立移液器与挂座的模型孔底余量为 0.25 mm。")]),
    ("温控与热循环", [
        ("temperature","温控模块与 caddy","重建双位七段显示窗、热表面警示标和电源符号。断电时保留段码底影；通电且无温度数据时显示横杠。"),
        ("cycler-side","热循环仪侧面进气与热盖","每侧 15 × 8 个方孔通向暗腔。盖板、固定护罩和后出风道分材质，开盖至 110° 的过程中分别跟随各自运动分支。")]),
    ("热振荡与磁力块", [
        ("shaker","热振荡模块与 caddy","托架印字、按片和紧固件分开，裸机底部另补银色底板与两枚压片。装机时底板受 caddy 遮挡。"),
        ("magnetic","磁力块与可动承载面","96 个磁环共享几何，顶面、内孔和外壁分别控制反光，保留原弹性承载面受压、释放动作。")]),
    ("读板器与 HEPA/UV", [
        ("reader-lid","读板器灯盖","官方开盖图可辨认出深色顶帽、浅色腰壳和名称。铭牌按可见内容重绘，盖件可单独移出。"),
        ("hepa","HEPA/UV 检修盖与围板","顶盖和固定框改为石墨色，竖板保留银色。前沿滚轮、按钮光导和检修盖防脱螺钉分件。")]),
    ("堆栈供电与真空接口", [
        ("hub","Stacker Power/Data Hub","S1–S4 端口分出金属环、绝缘芯、孔底和插入方向标记。实拍 12 未覆盖端口面，接口排布另以官方安装图核对。"),
        ("vacuum","真空底座后侧接头","接头端面增加倒角、内壁与孔底。两个版本保留各自的软管轴线与安装尺寸，内孔深度仍是视觉估计。")])
]

STYLE = """
@page{size:A4 landscape;margin:0}*{box-sizing:border-box}body{margin:0;color:#182927;font-family:'Noto Sans CJK SC',sans-serif}
.page{width:297mm;height:210mm;padding:8mm 12mm 7mm;position:relative;overflow:hidden;break-after:page}
.page:last-child{break-after:auto}.overline{color:#476660;font-size:8pt;letter-spacing:.08em}h1{font-size:29pt;margin:1mm 0 3mm;line-height:1.36}
h2{margin:1mm 0 2mm;font-size:19pt;line-height:1.25}h3{font-size:11pt;margin:1mm 0 1mm}p{font-size:9.4pt;line-height:1.5;margin:1.2mm 0}
.foot{position:absolute;left:12mm;right:12mm;bottom:3mm;border-top:.25mm solid #c7d0cb;padding-top:1mm;color:#536761;font-size:7.1pt}
.hero{display:grid;grid-template-columns:1.64fr 1fr;gap:8mm;margin:6mm 0;align-items:start}.hero img{width:100%;border-radius:2mm}
.hero p{margin:2mm 0 5mm}.fine{color:#50605c;font-size:8.5pt}.pair{margin:1mm 0 3mm}.names,.images{display:grid;grid-template-columns:1fr 1fr;gap:3mm}
.names{font:8pt sans-serif;color:#546860}.images img{width:100%;height:61.5mm;object-fit:contain;background:#747f88}
.pair p{font-size:9pt;margin:0}.swatches{display:grid;grid-template-columns:1fr 1fr 1fr;gap:3mm;margin:5mm 0}.swatches img{width:100%;height:58mm;object-fit:contain;background:#e4e8e6}
.shots{display:grid;grid-template-columns:1fr 1fr;gap:3mm 8mm;margin-top:6mm}.shots p{border-top:.25mm solid #c7d0cb;padding-top:2mm}
"""


def img(path):
    if not path.is_file():
        raise FileNotFoundError(path)
    return '<img src="' + escape(path.resolve().as_uri()) + '">'


def section(title, content, page):
    return (f'<section class="page"><div class="overline">FLEX TWIN STUDIO　/　硬件视觉精修</div><h2>{title}</h2>'
            + content + f'<div class="foot">R12.5　·　工程基线 R12.4　　同机位比较使用实际发行 GLB　　　{page}</div></section>')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("shots",type=Path)
    p.add_argument("palettes",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--chromium")
    a=p.parse_args()
    cover = Path(__file__).resolve().parents[1] / "scene.jpg"
    first = (f'<h1>Flex 硬件精修对照</h1><div class="hero">{img(cover)}<div>'
        '<h3>主机、甲板和模块</h3><p>以一份主机 STEP、19 张实拍和厂家图文为依据，核对 67 个硬件条目与装机场景。'
        '重点是装配比例、可见分件、动作归属和两类外壳漆面。</p>'
        '<h3>看图时可以关注</h3><p>拆下甲板时露出的梁，裸挂座上的触点，温控关机时的段码，以及热盖关闭和打开时哪些结构随动。</p>'
        '<h3>测量边界</h3><p>STEP 含固定承力结构和外壳，可拆甲板未随图提供。漆面参数按多张照片校准，'
        '不同光源下的照片颜色不作色卡使用。</p></div></div>'
        '<p class="fine">封面取自实际工作台。后续左右对照均为同一相机、同一曝光与同一 HDR。左侧为 R12.4，右侧为 R12.5。</p>')
    pages = [section("视觉交接",first,1)]
    for title,rows in PAGES:
        content = ""
        for key,label,caption in rows:
            content += (f'<div class="pair"><h3>{label}</h3><div class="names"><span>R12.4</span><span>R12.5</span></div>'
                f'<div class="images">{img(a.shots/f"{key}-before.jpg")}{img(a.shots/f"{key}-after.jpg")}</div><p>{caption}</p></div>')
        pages.append(section(title,content,len(pages)+1))
    colours = '<div class="swatches">' + ''.join(
        f'<div><h3>{name}</h3>{img(a.palettes/f"variant-{key}.jpg")}</div>'
        for key,name in (("factory","实物银黑"),("ink","墨蓝与石墨"),("sand","暖砂与炭黑"))) + '</div>'
    last = (colours + '<p>三图直接读取同一个热循环仪 GLB 内的标准材质变体。工作台顶栏“涂装”控制同一组漆面。灯件、标签、密封和触点各有自己的表面。</p>'
        '<div class="shots"><p><b>优先补拍甲板与门框</b><br>拆相邻两块托板，俯拍梁和背面小安装块。闭门正视、侧视各拍一张，'
        '短尺与门板同平面，保留完整玻璃边和铰轴。</p><p><b>优先补拍活动机构</b><br>固定机位拍热循环后铰链闭合、半开、全开；'
        '同法拍热振锁爪全开与全闭。温控黑色上件可另拍拆下前后。</p>'
        '<p><b>确认深度与装配</b><br>从下方斜拍主机两个接线井。堆栈供电件补端口面与托盘底面。真空围框用尺量底边至顶沿，并带版本标识。</p>'
        '<p><b>细化反射和小部件</b><br>同一光位下补磁力块前排、读板器灯盖底面及 HEPA 按钮和固定耳。'
        '银漆和黑漆可与中性灰卡同框。</p></div><p class="fine">官方对照　'
        '<a href="https://docs.opentrons.com/flex/system-description/robot/">主机与甲板</a>　'
        '<a href="https://docs.opentrons.com/flex/modules/">模块手册</a>　'
        '<a href="https://insights.opentrons.com/hubfs/Products/Modules/Thermocycler%20GEN2%20White%20Paper.pdf">热循环仪白皮书</a>　'
        '<a href="https://insights.opentrons.com/hubfs/Products/Modules/Temperature%20Module%20White%20Paper.pdf">温控模块白皮书</a></p>')
    pages.append(section("涂装变体与下一轮实拍",last,len(pages)+1))
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        source=Path(tmp)/"report.html"
        source.write_text('<!doctype html><meta charset="utf-8"><title>Flex R12.5 硬件精修</title><style>'+STYLE+'</style>'+''.join(pages))
        browser=pw.chromium.launch(executable_path=a.chromium,args=["--no-sandbox","--disable-dev-shm-usage"])
        page=browser.new_page()
        page.goto(source.as_uri())
        page.evaluate("document.fonts.ready")
        assert page.evaluate("Array.from(document.images).every(i=>i.complete&&i.naturalWidth>0)")
        page.pdf(path=a.output,print_background=True,prefer_css_page_size=True)
        browser.close()


if __name__ == "__main__":
    main()
