# Flex 主机外壳

R10 在裸机、独立整机和房间里的同一个 `FLEX_BODY_MESH` 上复用了这组外壳细节。每台主机净增 2290 个三角面和约 337 KiB 的独立 GLB 数据。黑色外壳后方有两个真正切开的接线腔。前、后各两颗搬运孔盖处于装机状态。

![R09 和 R10 同机位对照](enclosure-comparison.webp)

## 实物依据

| 部位 | 观察与还原范围 | 官方来源 |
|---|---|---|
| 正面字标 | 实验室照片显示白色品牌字样、蓝色斜体 FLEX 和下方状态灯条。正视图显示字标左缘与灯条左端对齐。白色字标取自官方标志的文字部分。 | [实验室实拍，第 2 页](https://insights.opentrons.com/hubfs/Products/Flex/Opentrons%20Flex%20Brochure.pdf#page=2) · [官方正视产品图](https://cdn11.bigcommerce.com/s-zmwgbev7rb/products/424/images/946/Flex-5__02767.1729268555.1280.1280__57993.1756994502.1280.1280.png?c=1) · [官方标志](https://opentrons.com/wp-content/uploads/2024/06/LOGO2024.svg) |
| 搬运孔 | 四只可旋入搬运柄的安装孔位于前、后下方四角。搬运柄卸下后装入孔盖，开箱图可核对安装位置。R10 采用直径约 22.6 mm 的低轮廓黑盖。盖头槽形和直径是照片比例近似值。 | [开箱与安装](https://docs.opentrons.com/flex/installation/unboxing/) · [Quickstart 前、后视图](https://insights.opentrons.com/hubfs/Products/Flex/Opentrons%20Flex%20Quickstart%20Guide.pdf#page=4) |
| 后部 | 背向设备观察，左侧是 AUX-1、AUX-2、USB-B、Ethernet，右侧是 IEC C14 和电源开关。产品图和接口示意共同定位了两个内凹接线区与可拆盖板的折线。两处接线腔深度各取 15 mm。 | [后部产品图](https://cdn11.bigcommerce.com/s-zmwgbev7rb/products/424/images/944/Flex-4__92221.1729268554.1280.1280__97372.1756994502.1280.1280.png?c=1) · [带标注的后视图](https://docs.opentrons.com/flex/images/flex-connections.png) · [接口定义](https://docs.opentrons.com/flex/system-description/connections/) |
| 后盖通风区域 | Quickstart 的后正视线图可见三处上方横槽及两组圆形格栅。官网另有简化版产品渲染，表面细节较少。格栅孔和周边紧固件采用小面积纹理，没有贯通风道。 | [Quickstart 后正视图，第 5 页](https://insights.opentrons.com/hubfs/Products/Flex/Opentrons%20Flex%20Quickstart%20Guide.pdf#page=5) |
| 侧面与前部 USB | 两侧后缘各有四只横向 USB-A。侧面的两块黑色底盖直接沿用原有几何。正面屏下的 USB-9 按正视图采用竖向插孔。 | [右侧产品图](https://cdn11.bigcommerce.com/s-zmwgbev7rb/products/424/images/943/Flex-7__04176.1729268554.1280.1280__51579.1756994502.1280.1280.png?c=1) · [端口分组](https://docs.opentrons.com/flex/system-description/connections/) |
| 主机铭牌 | 规格页确认贴纸位于后侧电源开关附近。示例牌显示浅灰底、设备名及序列号区域。模型采用简化版布局，保留空白序列号位置。贴纸的精确尺寸和距开关的位置仍需实物测量。 | [规格与位置说明](https://docs.opentrons.com/flex/system-description/specs/) · [官方铭牌示意](https://docs.opentrons.com/flex/images/regulatory-specs-sticker.png) |

官方全机商品图和带标注的后视图属于厂商展示素材。实拍依据来自上述实验室照片。各接口、接线腔、铭牌与孔盖采用比例近似，适用于视觉资产。

## 构建与验证

`enclosure.surface.apply(doc, binary, asset_id)` 接收 R09 GLB 解包结果，只匹配 `room`、`R05/device/flex` 和 `R03/robot/flex_robot_base_deck_rim_r02`。同一网格再次调用时直接返回。插孔、金属屏蔽壳、绝缘芯、触片、旋盖、开关都写入 GLB。盖板线、窄槽和印刷标识共用一张内嵌 PNG。可复用的端口中心列在 `FLEX_BODY_MESH` 对应 mesh 的 `extras.enclosureR10.portFaces` 中，单位为米。

`geometry.punch` 只裁去两处接线腔范围内的外侧 CAD 薄板。被裁三角的几何与各套原 UV 均插值保留，新增碎面带逐顶点切线。机腔折板及 R09 灯具保留原几何。

在 `workbenches/flex-lab` 下可执行以下命令。相机坐标取自主机局部坐标系，R09 和 R10 复用同一盏环境光、两盏方向光及曝光。图中为独立 GLB 检查视图。

```sh
python lab10/enclosure/verify.py lab09/out/models lab10/out/models --report /tmp/flex-enclosure-check.json
python lab10/enclosure/capture.py lab09/out/models/R05/device/flex.glb \
  lab10/out/models/R05/device/flex.glb /tmp/flex-enclosure-shots
```

截图脚本使用 Pillow、Playwright Chromium 和本项目 lab08 安装的 Three.js。可通过 `--chromium` 和 `--three` 指定其他安装路径。固定相机涵盖全机、前字标、搬运盖、整块背板、接线腔及侧面 USB。程序验证三台主机的两处凹腔深度、孔盖轮廓、端口数量、三组几何载荷和内嵌贴图摘要，结果见 [measurements.json](measurements.json)。

更新印刷内容时，`python lab10/enclosure/artwork.py --fonts /path/to/dejavu` 可从保留的字标蒙版重新生成图集。发布构建直接复用已烘焙的图集，不依赖机器安装的字体。
