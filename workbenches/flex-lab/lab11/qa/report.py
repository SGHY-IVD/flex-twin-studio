"""Compose a Chinese, offline-readable PDF from verified same-camera photographs."""

import argparse
import base64
import hashlib
from html import escape
import io
import json
import os
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

from compare import verified_image

HERE = Path(__file__).resolve().parent
DOCS = "https://docs.opentrons.com/flex/"
WEB = "https://opentrons.com/products/"
GIT = (
    "https://github.com/Opentrons/opentrons/blob/"
    "072c2cf2c1fea085ff1a67e8a9c205a2602e2282/app/src/assets/"
)
INSTALL = DOCS + "installation/instruments/"
SOURCES = {
    "p1": ("单通道移液器", "Opentrons 产品图", WEB + "opentrons-flex-1-channel-pipette"),
    "rear8": (
        "八通道 50 µL 工具背面",
        "第三方二手设备实物照片",
        "https://www.ebay.com/itm/236774194027",
    ),
    "p8": ("八通道移液器", "Opentrons 产品图", WEB + "opentrons-flex-8-channel-pipette"),
    "pw": ("96 通道移液器", "Opentrons 产品图", WEB + "opentrons-flex-96-channel-pipette"),
    "narrow": (
        "单、八通道工具安装",
        "Opentrons App 教学动画",
        GIT.replace(
            "072c2cf2c1fea085ff1a67e8a9c205a2602e2282", "cb3227a0901b52ef7c737ffb530ec492110332c5"
        )
        + "videos/pipette-wizard-flows/Pipette_Attach_1_8_L.webm",
    ),
    "wide": (
        "双座安装板装配",
        "Opentrons App 教学动画",
        GIT + "videos/pipette-wizard-flows/Pipette_Attach_Plate_96.webm",
    ),
    "plate": (
        "96 通道安装板",
        "Opentrons App 部件图",
        GIT + "images/change-pip/mounting-plate-96-channel.png",
    ),
    "rear": (
        "1000 µL 工具背部",
        "LabX 二手设备实物照片",
        "https://cdn.labx.com/v2/images/catalog/product/5635226/SCP-0891c131-b24f-4182-b042-812b4613d618.webp",
    ),
    "grip": ("Flex Gripper", "Opentrons 产品图", WEB + "opentrons-flex-gripper-gen1"),
    "jaw": ("夹爪组件及夹指", "Opentrons 官方结构图", DOCS + "images/gripper-components.png"),
    "gmount": (
        "夹爪安装",
        "Opentrons App 教学动画",
        GIT + "videos/gripper-wizards/MOUNT_GRIPPER.webm",
    ),
    "install": ("安装口及固持结构", "Opentrons 安装文档", INSTALL),
}
DETAILS = {
    "single": (
        ["p1", "narrow", "rear8"],
        "查看黑色前面板丝印与背面导向孔。安装侧参照同系列工具资料，接口尺寸为近似还原。",
    ),
    "eight": (
        ["p8", "narrow", "rear8"],
        "查看 1000 µL 正面标识与窄安装面。背面另参考同系列 50 µL 工具照片。",
    ),
    "head200": (
        ["pw", "wide", "rear"],
        "对照 200 µL 标识与双座工具背板。配合面参考同系列 1000 µL 实物照片，机械尺寸为模型近似。",
    ),
    "head1000": (["pw", "wide", "rear"], "对照 1000 µL 标识、前面板固持结构与背部纵向接触区。"),
    "gripper": (
        ["grip", "jaw", "gmount"],
        "查看夹指、前面板校准针区域及安装侧。背面接触区的具体排布为近似还原。",
    ),
    "plate": (
        ["plate", "wide", "install"],
        "查看双座固定板两面的孔套和导向销。装配关系参考厂家安装板图与教学动画。",
    ),
}


def photo(image):
    encoded = io.BytesIO()
    image.convert("RGB").save(encoded, "JPEG", quality=94, subsampling=0)
    return "data:image/jpeg;base64," + base64.b64encode(encoded.getvalue()).decode()


def source_links(keys):
    return "　·　".join(
        f'<a href="{escape(SOURCES[k][2],quote=True)}">{escape(SOURCES[k][0])}（{escape(SOURCES[k][1])}）</a>'
        for k in keys
    )


CSS = """
@page {size:210mm 297mm;margin:0}
*{box-sizing:border-box}
body{margin:0;background:#f6f6f1;color:#183830;font-family:"Noto Sans CJK SC",sans-serif}
.page{width:210mm;height:297mm;padding:12mm 12mm 10mm;overflow:hidden;position:relative;break-after:page}
.page:last-child{break-after:auto}
h1,h2,p{margin:0} h1{font-size:27pt;line-height:1.2;font-weight:700;letter-spacing:-.7pt}
h2{font-size:20pt;line-height:1.2;font-weight:700}
.run{display:flex;align-items:center;justify-content:space-between;font-size:8.2pt;color:#48685e;line-height:1.25;padding-bottom:3mm;border-bottom:.35mm solid #99afa4;margin-bottom:4mm}
.lede{font-size:10.1pt;line-height:1.55;color:#48655c;margin-top:3mm}
.label{font-size:9pt;line-height:1.4;font-weight:500}
.comparison{margin-top:4mm;display:grid;grid-template-columns:1fr 1fr;column-gap:4mm;row-gap:3.2mm}
.tilehead{display:flex;justify-content:space-between;align-items:baseline;font-size:9.4pt;padding-bottom:1.1mm}
.tilehead b{font-weight:650;color:#173b31}
.tilehead span{font-size:8pt;color:#456558}
.frame{height:84mm;background:#d4dada;display:flex;justify-content:center;align-items:center;overflow:hidden}
.frame img{height:84mm;width:auto;display:block}
.scale{display:flex;align-items:center;gap:1.6mm;height:5.8mm;font-size:7.5pt;color:#3a564c}
.bar{height:1.6mm;border-bottom:.38mm solid #284e40;position:relative}
.bar:before,.bar:after{content:"";width:.35mm;height:1.6mm;background:#284e40;position:absolute;bottom:-.7mm}
.bar:before{left:0}.bar:after{right:0}
.caption{font-size:9.1pt;line-height:1.55;margin-top:3mm}
.refs{font-size:7.6pt;line-height:1.7;color:#476259;position:absolute;left:12mm;right:12mm;bottom:15mm}
a{color:#285a4b;text-decoration:underline;text-underline-offset:1pt}
.foot{position:absolute;bottom:7mm;left:12mm;right:12mm;display:flex;justify-content:space-between;color:#59736a;font-size:7.4pt}
.overview{width:91%;height:auto;display:block;margin:4mm auto 1mm}
.cover-note{font-size:10.5pt;line-height:1.75;max-width:172mm;margin-top:5mm}
.photo-spec{border-top:.35mm solid #9aad9f;padding-top:2mm;display:flex;gap:10mm;margin-top:5mm;font-size:8pt;color:#506b60}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ["before", "after", "comparison", "output"]:
        parser.add_argument(field, type=Path)
    parser.add_argument("--chromium", default=os.environ.get("CHROMIUM"))
    parser.add_argument("--cameras", type=Path, default=HERE / "cameras.json")
    args = parser.parse_args()
    cam = json.loads(args.cameras.read_text())
    verified = json.loads((args.comparison / "comparison.json").read_text())
    docs = [
        json.loads((folder / "photos.json").read_text()) for folder in (args.before, args.after)
    ]
    if set(verified["assets"]) != set(cam):
        raise ValueError("Comparison report does not cover all configured assets")
    pages = []

    def page(content, foot):
        number = len(pages) + 1
        pages.append(
            f'<section class="page"><div class="run"><span>FLEX TWIN STUDIO</span><span>R10 / R11 &nbsp; 工具外观复核</span></div>{content}<div class="foot"><span>{escape(foot)}</span><span>{number:02d}</span></div></section>'
        )

    cover = '<h1>工具外观与安装接口</h1><p class="lede">R11 工具资产 · 单通道、八通道、96 通道移液器与夹爪</p>'
    for v in ["front", "back"]:
        img = Image.open(args.comparison / f"R11-lineup-{v}.jpg")
        cover += f'<img class="overview" src="{photo(img)}">'
    cover += '<p class="cover-note">两张总览以相同的毫米比例展示五件工具。后续每件资产含一组全身和一组近景，左栏为 R10，右栏为 R11。安装板单独列页。</p><div class="photo-spec"><span>独立 GLB</span><span>正交投影</span><span>R10 摄影棚 HDR</span><span>曝光 0.89</span></div>'
    page(cover, "图像均由交付模型离线 WebGL 渲染")
    for key, spec in cam.items():
        asset = spec["asset"]
        refs, note = DETAILS[key]
        for views, section_name in [
            (["front", "back"], "全身对照"),
            (["face", "port"], "局部对照"),
        ]:
            sections = ['<div class="comparison">']
            labels = {
                "front": "正面",
                "back": "安装背面",
                "face": "前面板细节",
                "port": "安装接口细节",
            }
            if key == "plate":
                labels = {
                    "front": "朝向工具侧",
                    "back": "朝向主机侧",
                    "face": "工具侧导向销",
                    "port": "主机侧近景",
                }
            for view in views:
                for i, (d, folder) in enumerate(zip(docs, [args.before, args.after])):
                    rec = d["assets"][key]
                    expected = verified["assets"][key][
                        "baselineSHA256" if i == 0 else "releaseSHA256"
                    ]
                    if rec["sha256"] != expected:
                        raise ValueError("Comparison and GLB digest differ: " + key)
                    meta = rec["views"][view]
                    image = verified_image(folder, key, view, meta)
                    millimetres = 50 if view in ("front", "back") else 10
                    length_mm = 84 / meta["size"][1] * meta["pixelsPerMetre"] * millimetres / 1000
                    sections.append(
                        f'<div class="tile"><div class="tilehead"><b>{"R10" if i==0 else "R11"}</b><span>{labels[view]}</span></div><div class="frame"><img src="{photo(image)}"></div><div class="scale"><i class="bar" style="width:{length_mm:.5f}mm"></i>{millimetres} mm</div></div>'
                    )
            sections.append("</div>")
            sheet = f'<h2>{escape(spec["label"])} · {section_name}</h2>' + "".join(sections)
            sheet += f'<p class="caption">{escape(note)}</p><div class="refs">核对依据　{source_links(refs)}</div>'
            before_sha = docs[0]["assets"][key]["sha256"][:14]
            after_sha = docs[1]["assets"][key]["sha256"][:14]
            page(sheet, f"{asset}   ·   SHA-256   R10 {before_sha} / R11 {after_sha}")
    html = f'<!doctype html><meta charset="utf-8"><style>{CSS}</style>' + "".join(pages)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=args.chromium, args=["--no-sandbox", "--disable-dev-shm-usage"]
        )
        tab = browser.new_page(viewport={"width": 900, "height": 1000})
        tab.set_content(html)
        tab.evaluate("document.fonts.ready")
        tab.evaluate("Promise.all([...document.images].map(i=>i.decode()))")
        tab.pdf(path=str(args.output), prefer_css_page_size=True, print_background=True)
        browser.close()
    print(len(pages), "pages,", args.output)


if __name__ == "__main__":
    main()
