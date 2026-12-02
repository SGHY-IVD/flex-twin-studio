# 工作台实拍与同机位对照

`views.json` 给出实验室世界或单件检视中的摄像机眼位、目标点和垂直视角。距离以米计。默认渲染尺寸为 840 × 525，海报为 1280 × 720。镜头使用交付页面的 Three.js、已装配场景、材质、灯光和活动摄像机。脚本向临时页面加入摄像机读写和像素回读，运行时会核对原发布页 SHA-256。

需要 Python、Playwright、Pillow、NumPy 及支持 WebGL 2 的 Chromium，生成中文 PDF 的环境还需支持中文的字体。可以使用自包含或按需页面。按需页面应与导出的模型、目录和 HDR 保持同一发布包的相对位置。

```sh
python capture.py /path/to/R11/Flex_Lab_R11.html output/R11 --door-ms 460 --chromium /path/to/chromium
python capture.py /path/to/R12/Flex_Lab_R12.html output/R12 --door-ms 1000 --poster --chromium /path/to/chromium
python report.py output/R11 output/R12 output/review --preview preview.jpg --chromium /path/to/chromium
```

`--views room brand handle` 可限定本次拍摄。在相同目录内继续相同发布页会保留已经拍过的其他画面。若某个部件在第二轮集成后才定版，使用另一输出目录拍受影响机位，并通过 `report.py --add-after DIRECTORY` 优先采用这些帧。报告记录每组 PNG 与对应发布页面的 SHA-256。

房间灯光比较保留各自的发布曝光。银色托架与温控块在单件检视中切换到实物比色光；相机与方向光、曝光、环境强度和色调映射均经两版对照检查。门序列调用页面自身的开门控制，在行程用时的 0%、50%、100% 读取门的真实世界矩阵及像素。每次完整起动还会记录默认槽位中的装配件和八个支脚底面的世界坐标。

软件光栅器显存有限时可加 `--tile-poster`，使用摄像机的四个分区视锥合成原生 1280 × 720 像素。对于只含资产 ID 的机位可用 `--studio-only`，仍运行发布页的单件加载器、材质处理、摄影棚和按钮，推迟加载独立的房间场景。房间、整机装配、开门序列和海报使用完整初始化。

用 `report.py --covers DIRECTORY` 可附加同机位侧盖装拆实拍；该目录包含侧盖控制测试的 `controls.json` 和两张校验通过的 PNG。输出目录同时包含打印 PDF、自包含 HTML 和带完整摄像机及图像摘要的 `visual-metrics.json`。
