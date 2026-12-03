"""Build an offline, synchronized inspection page for the released fixtures."""
from pathlib import Path
import base64
import json
import sys

HOME = Path(__file__).resolve().parents[1]


def build(out):
    shell = (HOME.parent/'heater_shaker_master/Sources/review-shell.html.in').read_text()
    style = shell[shell.index('<style>'):shell.index('</style>')]
    engine = shell[shell.index('<script>'):shell.index('var Di=document.querySelector("main")')]
    assets = json.loads((HOME/'QA/release.json').read_text())['assets']
    blocks = []
    for key, entry in assets.items():
        for index, product in enumerate(entry['products']):
            encoded = base64.b64encode((HOME/product['path']).read_bytes()).decode()
            blocks.append(f'<script type="application/octet-stream" data-key="{key}" data-level="{index}">{encoded}</script>')
    opts=''.join(f'<option value="{key}">{label}</option>' for key,label in zip(assets,('第 1 列长甲板','第 2 列短甲板','第 3 列长甲板','A1 扩展盖板'),strict=True))
    html = f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Flex 甲板 · 双档对照</title>{style}
body{{grid-template-rows:auto auto minmax(100px,1fr) auto}} select{{padding:5px;font:inherit}}
</style><body><header><h1>Flex 甲板 · 双档对照</h1></header>
<div class="toolbar"><select aria-label="选择资产">{opts}</select><nav><button data-view="top">正面</button><button data-view="back">背面</button><button data-view="bolt">安装螺丝</button></nav></div>
<main><div id="panes"><div class="pane"><div class="caption"><strong>LOD0</strong><span></span></div></div><div class="pane"><div class="caption"><strong>LOD1</strong><span></span></div></div></div><output>正在载入…</output></main>
<footer>拖动同步旋转 · 滚轮缩放 · 右键平移</footer>'''
    out.write_text(html+''.join(blocks)+engine+'const assets='+json.dumps(assets)+';\n'+(HOME/'Sources/review.js').read_text()+'})();</script></body></html>')


if __name__=='__main__':
    build(Path(sys.argv[1]))
