# Flex 单通道与八通道 1000 µL 移液器

surface.apply(doc, binary, asset_id) 处理 R03/robot/flex_pipette_single、R03/robot/flex_pipette_8ch。固定外壳、上盖通风狭缝、两枚前方沉入式紧固件、正面铭牌、银色后安装面和接触区随工具移动。枪嘴、退枪套、枪头和安装锚沿用 R10 的原始节点及坐标。两款工具均使用既定的 1000 µL 展示 SKU。

[官方产品图、两件实物与 R11 近景对照](reference-comparison.jpg) · [照片测量、取样位置及拟合边界](evidence.json)

| 部位 | 证据与建模取值 |
|---|---|
| 外形及朝向 | 官方两页表的高度为 374.5 mm。与原裸喷嘴基准 −259.15 mm 组合，外壳顶面为 +115.35 mm。宽度和深度使用型号 geometry 中相对 mount 的边界。单通道 X 为 −38…+11.5 mm、Z 为 0…64 mm；八通道 X 为 −38.5…+11.5 mm、Z 为 0…95 mm。glTF 的 +Y 向上，+Z 朝有字的正面。 |
| 正面 | 两张原厂 1280 × 1280 正视产品图的螺钉中心均约为 (587,424) 与 (587,673)。图像比例及原始坐标换算得到 glTF X ≈−32 mm、Y ≈+1.5/−85.4 mm。头部有实建环形凹面与六角内孔。银色侧板、暗色脊板及上方开缝依同品牌斜视产品图拟合。 |
| 印字 | 两款均为青色斜体 FLEX、1000 µL、对应的 1-Channel 或 8-Channel。按原图字块宽高重新栅格化，印字周围是近同色方形标签。环状水滴复用本项目 R10 矢量轮廓，当前为表面图形。 |
| 安装面 | 厂商 Quickstart 的后导向孔与龙门定位销对应。官方 App 安装动画在第 0 帧显示龙门侧的接收位、定位销与接触块。八通道 50 µL 的独立实拍进一步确认连续浅银背板、上下不对称的黑色导向孔、第二列紧固端、黑色长条插座和浅色背标。用此同系列外形给两款 1000 µL 建模。 |
| 接口细节 | 两个导向孔有真实侧壁和孔底。插座包含凹壁和金属触条。触条数量与凹深按参考图估计，连接器内部规格和电气定义未知。背标采用项目自制的占位印刷图案。 |
| 表面 | 银色细纹及前壳使用独立生成的平铺法线，螺钉、套圈、插座绝缘体和触片各有材质。几何按材质合并并使用索引，PBR 及图片内嵌于独立 GLB。 |

产品照片与棚拍样图的光线及曝光各异，取色属于视觉估计。官方单通道 1000 µL 正面黑壳、标签无字区的通道中位数约为 37、42。八通道分别约为 40、42。R11 中性检视同区域约为 42、44。手持实拍可见标签对侧光的响应与正面不同。目前没有同规格 1000 µL 工厂背面 CAD、实测深度或配合公差；官方 geometry 文件所指向的两份 placeholder.gltf 在固定提交中均为 0 字节。

### 参考资料

- 官方[单通道产品页](https://opentrons.com/products/opentrons-flex-1-channel-pipette) · [八通道产品页](https://opentrons.com/products/opentrons-flex-8-channel-pipette) · [1/8 通道规格与部件视图，第 2 页](https://insights.opentrons.com/hubfs/Products/Flex/Opentrons%20Flex%201%268-Channel%20Pipette_One%20Sheeter.pdf#page=2)。
- 官方[单通道 Quickstart，第 2 页](https://insights.opentrons.com/hubfs/Products/Flex/Flex%201-Channel%20Pipette%20Quickstart%20Guide.pdf#page=2) · [八通道 Quickstart，第 2 页](https://insights.opentrons.com/hubfs/Products/Flex/Flex%208-Channel%20Pipette%20Quickstart%20Guide.pdf#page=2) · [安装向导动画](https://github.com/Opentrons/opentrons/blob/cb3227a0901b52ef7c737ffb530ec492110332c5/app/src/assets/videos/pipette-wizard-flows/Pipette_Attach_1_8_L.webm)。
- 官方固定版本的[单通道几何与喷嘴](https://github.com/Opentrons/opentrons/blob/cb3227a0901b52ef7c737ffb530ec492110332c5/shared-data/pipette/definitions/2/geometry/single_channel/p1000/3_7.json) · [八通道几何与喷嘴](https://github.com/Opentrons/opentrons/blob/cb3227a0901b52ef7c737ffb530ec492110332c5/shared-data/pipette/definitions/2/geometry/eight_channel/p1000/3_6.json)。
- 独立卖家实拍[单通道 1000 µL 手持正面](https://www.ebay.com/itm/227526648487) · [八通道 50 µL 背面，包装 SKU 999-00188](https://www.ebay.com/itm/236774194027)。

运行 python bake.py 可重绘两个铭牌、背标与细纹法线，需要 NumPy、Pillow 和 DejaVu Sans。第三方照片与厂商向导帧仅用于审阅图；模型贴图均由脚本生成。
