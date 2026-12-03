"""Embed the installation assets and the existing offline viewer in one document."""
from pathlib import Path
from base64 import b64encode
import sys

HERE=Path(__file__).resolve().parent
def build(out):
    template=(HERE.parent/'heater_shaker_master/Sources/review-shell.html.in').read_text()
    engine=template[template.index('<script>'):template.index('var Di=document.querySelector("main")')]
    # Templates contain one JS bundle after the two inert model scripts.
    style=template[template.index('<style>'):template.index('</style>')+8]
    files=[HERE.parent/'bare_host/GLB/Flex_Bare_Host_LOD1.glb',HERE/'GLB/Flex_Wide_Tile_Col1.glb',HERE/'GLB/Flex_Temperature_GEN2_LOD1.glb',HERE/'GLB/Flex_Heater_Shaker_GEN1_LOD1.glb']
    nav=''.join(f'<button data-view="{key}">{label}</button>' for key,label in [('assembly','横梁与三件装配'),('full','整机'),('tile','D1 普通甲板'),('temperature','C1 温控'),('shaker','B1 热振荡')])
    body=f"""<header><h1>Flex 甲板安装复核</h1></header><div class="toolbar"><nav>{nav}</nav></div>
<div class="motion"><button id="end"></button><button id="bolt">隐藏安装螺丝</button></div>
<main><output>正在载入装配模型…</output></main><footer>拖动旋转 · 滚轮缩放 · 右键平移</footer>"""
    blocks=''.join('<script type="application/octet-stream" data-model>'+b64encode(f.read_bytes()).decode()+'</script>' for f in files)
    out.write_text('<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Flex 甲板安装复核</title>'+style+'<body>'+body+blocks+engine+(HERE/'review.js').read_text()+'})();</script></body></html>')
if __name__=='__main__':build(Path(sys.argv[1]))
