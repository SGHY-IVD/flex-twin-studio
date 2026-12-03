# Flex 底架与 A1 扩展盖

移除托板后，原机壳的底面与甲板相距约 138 mm。此次补入顶部承力薄板、纵梁、横梁和托板安装块，原位保留机壳以及 12 个甲板定位点。A1 后方独立盖板随热循环模块装拆。普通甲板和右侧延伸板共用同一固定底架。

## 尺寸与实物依据

用户提供的 SolidWorks AP203 装配文件为 2025-01-16 版本。按装配关系提取下列平面轮廓与实例位置，以毫米记录在 `measured-profiles.json`。三维构建需要的剖面、厚度和实例变换均已包含，重建无需完整 STEP。

| 部件号 | 用途 | 数量 | CAD 尺寸 mm |
| --- | --- | ---: | --- |
| 415-00388 | 开孔顶部承力板 | 1 | 厚 3 |
| 415-00390、415-00734 | 纵梁 | 4 | 长 630、厚 6、高 26 |
| 415-00391、415-00392、415-00733 | 横梁 | 6 | 长 480 或 810、厚 6、最大高 52 |
| 415-00395 | 托板安装块 | 26 | 厚 6 |

机身坐标采用 glTF 的 Y 向上，X 向右，Z 向前。将 CAD 装配坐标逐轴加上 `[-198.055, 301.200, -257.855]` mm 即得到 `FLEX_BODY_MESH` 局部坐标。没有缩放。左右内纵梁中心线落在 X=145、309 mm，行距 107 mm。顶部承力面 Y=−6.2 mm，托板下表面 Y=−6.0 mm，两者相距 0.2 mm。CAD 与原外壳横向总宽同为 870 mm，以甲板为基准时，原模型左右侧板与 CAD 基准仍有约 8 mm 位置差。此次保持原外壳、窗体、脚垫和各动作的定位。

CAD 曲线转换为较少顶点的多边形。主要轮廓简化容差为 0.45 mm，小孔轮廓为 0.22 mm；局部微小工艺孔略去。顶部承力板只补到原有外壳开口边界。另根据现有模块的柱位在薄板、局部安装块和纵梁侧沿设置小范围避让。为让热循环模块的后排风管通过 CAD 后横梁下方，现有导管末端降低 23 mm，进风口、安装锚点与模块活动件位置保留。上述间隙与导管修形属于渲染装配适配值。

## A1 后部扩展盖

Flex 官方机器人说明将 A1 后方标为热循环专用扩展槽。安装指南要求同时拆下 A1、B1 托板及其后部扩展盖。当前交付使用 cover.py 按后部缺口和实拍更新的独立盖板。板身与长甲板共用 247 mm 外长，以 237.5 mm 两孔中心的中点为中心。宽度按实估 78–79 mm 的中值 78.5 mm，厚 1.0 mm，顶面 Y=−5.0 mm，与黑框同高。顶面为细纹黑漆和白色 A1 EXPANSION SLOT 印字。在 CAD 的两处安装孔中心 X/Z = (−98, −457.25) 与 (139.5, −457.25) mm 放置与普通甲板相同的银色内六角螺丝，螺丝头底面坐在盖板上表面。盖板轮廓及厚度为按现有机壳配合重建的展示尺寸。

- [Flex robot / Deck](https://docs.opentrons.com/flex/system-description/robot/)
- [Thermocycler installation on Flex](https://docs.opentrons.com/thermocycler/installation-flex/)

## 运行与核对

`R124_DECK_UNDERFRAME` 是固定底架，12,448 个三角面。盖板和两颗螺钉通过 `R124_A1_EXPANSION_COVER` 共同显隐。历史缓存保留旧形状供迁移，R12.5 构建阶段替换为当前造型。模型以米为单位。两个节点分别嵌入裸机、整机和实验室场景的机身子树。插入热循环模块时关闭盖板，拆除或重载保存配置时由装配状态恢复。

- 去除托板后，从上向下穿过 X/Z=(145, −150) 或 (309, −340) mm 的射线首先命中 Y=−6.2 mm 的支撑。穿过 (0, −140) 的射线仍能看见原壳底 Y=−138 mm。穿过 (0, −455) 的射线在盖板装回时命中 Y=−5.0 mm，拆去后可见扩展空间。
- `verify_fit.py` 读取构建后的整机和可换装 GLB，在实际安装矩阵下检查三角面是否交叉。本次验证覆盖 51 种换板安装组合。左、右温控 caddy 的螺钉头在共 8 个位置与承力面贴合，接触高度为 0.000 mm。其它检测面无异常相交。结果记录在 `verified-fit.json`。
- `verify_live.py` 通过实际场景界面选择 B1、安装热循环、重载、拆除，依次检查盖板显／隐／隐／显。四个状态的固定底架持续可见。

在源码工作台目录运行以下命令，OUT 为包含 models 和 stage 的 R12.4 构建输出：

```sh
python lab12/frame_alignment/verify_fit.py OUT --report fit.json
python lab12/frame_alignment/verify_live.py OUT/Flex_Lab_R12_Stream.html --report live.json
```

几何校验依赖 NumPy、SciPy、VTK；浏览器校验依赖 Playwright 与 Chromium，可用 `--chromium` 指定路径。常规构建直接读取缓存 `deck-frame.npz`。需要改动轮廓时，用 CadQuery 2.7.0 运行 `python lab12/frame_alignment/bake.py` 重建缓存。

A1 盖板的 Blender 原件、双档 GLB 与构建记录见 [deck_assets](../deck_assets/README.md)。原命令 python lab12/frame_alignment/cover.py 转入统一构建，并发布用于试装的同名 LOD0。将资产挂到空主机 FLEX_BODY_MESH 的局部坐标系。当前板身与螺丝分别为 A1_COVER_SHEET 和 A1_COVER_SCREWS。普通配置装回，热循环配置整组移除。
