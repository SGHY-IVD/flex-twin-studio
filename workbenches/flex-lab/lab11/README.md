# Flex Lab R11 · 工具安装面与丝印

R11 以 R10 `41d112a` 为基线。可独立检视单道 1000 µL、八道 1000 µL、96 道 200 µL、96 道 1000 µL、Flex Gripper 以及 96 道双座安装板。整机和整室中的工具也使用同一组外观修订。

## 打开与检视

解压 `Flex_Lab_R11_Offline.zip`，用支持 WebGL 2 的桌面浏览器打开 `Flex_Lab_R11.html`。在资产目录中搜索下表所列关键词，选中后点击「单件检视」。拖动旋转到安装面，滚轮放大。若查看丝印或孔壁，切换「实物比色光」可以获得稳定的中性照明。移液器仍可执行取枪头和退枪头，抓手可开合。

| 工具 | 目录搜索词 |
| --- | --- |
| 单道、八道 1000 µL | `flex_pipette_single`、`flex_pipette_8ch` |
| 96 道 200 µL、1000 µL | `flex_96channel_200`、`flex_96channel_1000` |
| 跨两侧移液器安装座的固定板 | `flex_96channel_mounting_plate` |
| 抓手 | `flex_gripper` |

单道和八道的正面可见青色 FLEX、量程与通道数。转到背面，可见浅银安装面、定位孔、偏置接触座和识别标签。96 道工具使用深石墨色背板，跨双座安装板是另一件可单独取出的资产。抓手在窄侧设有独立的安装面，夹指胶垫随各自手指运动。

全背实拍证据来自八道 50 µL 和 96 道 1000 µL 样件。单道背面、八道 1000 µL 与 96 道 200 µL 的部分细节，按各自共用安装座、厂方安装图和同系列实物推定。抓手依据厂方侧视图和安装演示。孔深、插口内部与触点节距用于外观展示。见[逐件依据与原图链接](reference/README.md)。

[单道与八道外观对照](narrow/reference-comparison.jpg) · [96 道与安装板近景](wide/comparison.webp) · [抓手三面近景](gripper/sample.webp)

`Flex_Lab_R11_Tools.zip` 提供独立工具与安装板的 GLB，内含外观、贴图和原有动作。离线工作台包内的 `extract_models.py` 可从 HTML 验证并恢复整库 129 件模型和摄影棚 HDR。在解压目录运行 `python extract_models.py`，再运行 `python -m http.server 8000`，即可通过 `http://localhost:8000/Flex_Lab_R11_Stream.html` 访问按需加载版本。

## 复现

在仓库根目录运行，`--base` 指向 R10 完整构建目录，或指向解压后的 R10 离线发布包。后者的独立 GLB 由发布包自带的解包器恢复。依赖使用 R10 相同的 Python 3、NumPy 和 Pillow。

```sh
python workbenches/flex-lab/lab11/build.py --base /path/to/R10 --out /path/to/R11
```

构建核对输入模型的 SHA-256，保留原有锚点、动画通道和关键帧数据，并从离线页面重组每件 GLB，与独立文件逐字节核验。其他资产继续沿用 R10 的原文件。参考依据、视图范围及无法量测的细节见 `reference/` 和各工具目录；固定机位及近景截图脚本见 `qa/`。
