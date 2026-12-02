# 主机字标和触摸屏

R08 房间基线将两个独立字母网格挂在 `R06_PRINTS_ON_FRAME`。这两件字在 R09 及 R11 房间中继续绘制，R10 在同一横梁另加了有青色 FLEX 的正确丝印。R12 从房间的 mesh 表中删除 `R06_BROW_FLEX`、`R06_BROW_OPENTRONS`，保留原节点序号作空变换。R03 独立底座与 R05 完整设备原本只有新的图。三个资产都保留 R10 同一张 2048 × 2048 图集及其字标三段曲面、UV 和材质。

屏幕单独的 943 × 584 像素纹理同时驱动漫反射和发光。在正面白色区域，R12 材质的漫反射系数为 0.70、发光系数为 0.30。黑玻璃、倒角及屏幕周边沿用原材质。显示参数依据产品视觉估算，厂家亮度、光谱、自动调光曲线没有用于标定。

[正面产品图](https://cdn11.bigcommerce.com/s-zmwgbev7rb/products/424/images/946/Flex-5__02767.1729268555.1280.1280__57993.1756994502.1280.1280.png?c=1) · [实验室工作场景照片，Flex Brochure 第 2 页](https://insights.opentrons.com/hubfs/Products/Flex/Opentrons%20Flex%20Brochure.pdf#page=2) · [官方触摸屏界面](https://docs.opentrons.com/flex/touchscreen/dashboard/)

[固定照明对照图](screen-comparison.jpg) 包含同一正交机位的两次曝光条件。Chromium Three.js r187 使用 AgX，曝光固定 0.89。灯光使用 R11 QA 的同一 HDR、方向和色温，普通场景环境／主／辅强度为 0.85／1.8／0.90，暗场为 0.045／0.11／0.05。测试图为 640 × 400，镜头从 +Z 朝向世界坐标 (0.5399, 0.345, 0.094) m，垂直跨度 0.141 m。

在两次渲染中，(28,40)–(61,352) 的外玻璃像素最大通道差都是 0。普通照明下显示区域最大通道差为 2。暗场中央显示内容亮度中位数从 61 上升到 139，第 1 到第 99 百分位仍相差 94。数字为 0–255 图像上的 sRGB 亮度加权统计。

从 `workbenches/flex-lab` 执行 `python -m lab12.identity.check R11/models R12/models` 可对比三个最终 GLB。加 `--photos PATH` 可复核有 `r11-face.png`、`r12-face.png`、`r11-port.png`、`r12-port.png` 的原始亮暗照片目录。[模型及像素实测](checks.json)
