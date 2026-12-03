# 读板器、HEPA/UV 与真空系统

本层在 R12.4 的 21 件设备与耐用附件上核对安装面、材质与动作关系，修改 6 件。二十一个资产共有 247 个接口锚点。模型沿用米制坐标。随本轮提供的 19 张照片主要覆盖主机、龙门、温控、热振荡、热循环及堆栈电源，这三组设备的局部颜色、字样与结构以厂家资料为准。上传的主机 STEP 文件用于整机对位。

[同机位渲染对照](comparison.webp) · [逐件检查与三角面数](checks.json)

## 已修正的细节

| 设备和部件 | 本轮处理 | 确认依据 |
| --- | --- | --- |
| HEPA/UV 外壳 | 固定黑顶框与可拆石墨检修盖形成连续顶面。长短竖围板及提手孔盖同属银色。四个防脱固定耳和可拆盖一起移动。正面上缘保留防门碰撞的滚轮条。 | 主图展示壳体配色，快速指南第 5 页另外显示滚轮配置。[产品主图](https://docs.opentrons.com/flex/images/hepa-uv-hero.png) · [快速指南，第 5 页](https://insights.opentrons.com/hubfs/HEPA%20UV%20Module%20Quickstart%20Guide.pdf#page=5) |
| HEPA/UV 开关与检修 | 两个银色金属按钮分别有斜肩、外圈和独立状态灯。黑面板新增实物可读的 FAN、UV LIGHT 丝印。四枚原本平贴的检修螺钉六角形改为真实内壁，从螺头及下面的固定耳同时开孔。六角对边 2.50 mm。0.95 mm 可见深度为渲染估值。可清洁预滤网的金属网丝从标签材质改为金属。 | [按钮近照](https://docs.opentrons.com/hepa-uv/images/uv-buttons.png) · [灯环操作与状态](https://docs.opentrons.com/hepa-uv/hardware-controls/) · [2.5 mm 工具与检修顺序](https://docs.opentrons.com/hepa-uv/maintenance/) |
| 吸光度读板器灯盖 | 独立灯盖顶部为石墨色，腰壳、上肩和两条既有的侧向凹槽为银色。上盖原有 “opentrons” 嵌字孔重新封成连续平面。顶面更换为实物上的水滴标志与 “Plate Reader Module”。| [厂家开盖高清图](https://docs.opentrons.com/flex/images/plate-reader-hero-lid-off.png) · [官方水滴图形](https://docs.opentrons.com/images/opentrons-droplet-white.svg) |
| 吸光度读板器检测座 | 检测座前缘也可读到同一名称。检测座右侧两组各四个触点沿用原位置，材质从标签油墨改为低饱和、具金属反射的浅金色。检测窗、96 个光电二极管位置和各自的光学边圈已核对。 | [开盖图，含检测基座及触点](https://docs.opentrons.com/flex/images/plate-reader-hero-lid-off.png) · [厂家技术手册，第 7 页](https://insights.opentrons.com/hubfs/Absorbance%20Plate%20Reader%20Instruction%20Manual.pdf#page=7) |
| 真空底座 QC、v10.1.0 与台外控制盒 | 原接头口是和实心黄铜端面争抢深度的深色平片。两个版本和控制盒分别在各自的原轴上开口，增加金属内壁、入口倒角和暗色内底。歧管侧可见深度 1.70 mm、控制盒侧 2.00 mm，按既有外壳厚度估计。QC 与旧版入口的纵横比例分别按原模型计算。| 官方预发布手册明确区分两段软管，并给出底座、瓶盖与控制盒的连接图。6 mm、9.5 mm 描述的是软管规格。[安装图文](https://staging.docs.opentrons.com/vacuum/installation/) · [零部件图册](https://staging.docs.opentrons.com/vacuum/specifications/) |

银色和黑色壳体进入整机共用喷漆步骤。按钮、网丝和六角驱动面使用 `R125_AUX_STAINLESS`，电触点使用 `R125_AUX_CONTACT_PLATING`，接头深处和印字分别使用 `R125_AUX_SOCKET_INTERIOR`、`R125_AUX_PANEL_INK`。光学窗、各实例的状态灯、密封垫、原黄铜接头、蓝色瓶盖、透明玻璃与软管维持独立材质。小字通过带透明通道的贴图实现。金属成分、镀层配方与厂家的实际粗糙度尚无实测。

## 资产及动作覆盖

| 资产 | 数量 | 网格与装配核对 |
| --- | ---: | --- |
| HEPA/UV | 1 | 检修盖、H14 滤芯、预滤网各有拆/装两段动画，四个螺钉随检修盖父节点移动。前面板两个按钮的状态光源和上下盖的安装路径分开。厂家快速指南和外观主图的前滚轮版本有差别，模型匹配有滚轮的配置。 |
| 读板底座、独立灯盖 | 2 | 夹爪把照明单元从检测位置搬到相邻停靠位置，盖与状态灯一起移动。两组机械定位端点及拾取、落放锚点保持原位。检测区域固定在底座。[Flex 模块说明](https://docs.opentrons.com/flex/modules/absorbance-plate-reader/) · [动作 API](https://docs.opentrons.com/python-api/modules/absorbance-plate-reader/) |
| 真空 QC | 8 | 双位底座、短/高围框、3.2 / 5.2 / 7.25 / 12.8 mm 增高垫及两路软管示例。围框移动前须恢复环境压力，底座中的增高垫与接收板留在原位。 |
| 真空 v10.1.0 | 5 | 双位底座、短/高围框、两种旧版增高垫。围框只在同版本的歧管与停靠位间搬运。两版抓取高度与围框的实际网格分别核对。 |
| 真空共用耐用附件 | 5 | 96/384 支撑网格、台外控制盒、2 L 玻璃废液瓶及瓶架。核对盒体、电源开关、USB-B、IEC、独立状态灯、蓝色 GL80 盖、溢流浮球及承托面。[附件与材质说明](https://staging.docs.opentrons.com/vacuum/specifications/) |

## 建议补拍

1. **真空围框与底座。** 分别拍短、高围框的正侧面，视线垂直侧壁，一把直尺贴底边至顶沿，同时记录产品或版本标签。QC 短、高外壳的网格高度为 44.48、73.68 mm，v10.1.0 为 42.48、71.68 mm。手册标称 42、72 mm，量取基准及与两版资产的对应还需实物确认。另拍闲置底座的背面接头与底面四个固定点，可据此区分上缘已有圆点和从下方安装的 7/64 英寸螺钉。[安装手册](https://staging.docs.opentrons.com/vacuum/installation/)
2. **读板器。** 各拍一张停靠后的灯盖底面、检测座触点对视和侧凹槽斜光近景。旁放毫米尺，便于比对接点凸高、抓取槽深和盖座阴影。若能在相同曝光下拍一次空闲灯条，可进一步校准其扩散亮度。
3. **HEPA/UV。** 拍前按钮的正面及 30° 侧光、检修盖与固定耳的侧面、后电源口和铭牌。可遮挡序列号。厂家图片已确认按钮文字与检修工具，尚缺实物孔深、漆面颗粒、后铭牌排版的近距离依据。
4. **废液瓶与控制盒。** 拍瓶身刻度正面、瓶盖两端口、控制盒接管和电源数据面；一张安装全景能确认软管弯曲与瓶架方向。官方有刻度示意，但当前瓶壁半径与容量刻度高度尚无实物对应。下一轮可据此刻画磨砂丝印、开关立面和软管接头的锁环。

## 复核

`surface.apply(doc, binary, asset_id)` 在标准构建入口处理资产。下面两个命令从仓库根目录运行，以 R12.4 模型包核对本层。第二个命令需要带 Three.js 的工作站构建和 Chromium，可用 `--chromium /path/to/chromium` 选择浏览器。

```sh
python workbenches/flex-lab/lab12/refine125/auxiliary/verify.py /path/to/r124 --output /tmp/auxiliary-checks.json
python workbenches/flex-lab/lab12/refine125/auxiliary/compare.py /path/to/r124 /tmp/auxiliary-comparison.webp
```

测试覆盖输入 SHA-256、全节点层级与动画、247 个锚点、两版围框转移目标、原始二进制区和重复运行的一致性。截面探针验证 4 个 2.5 mm 六角孔，以及 3 个真空接头在端面后方确有内底；另外在灯盖原文字区域抽查 175 个位置，确认顶面连续。六组对照使用相同相机与中性光照，单独显示本层的几何和材质差异。

印字原稿使用厂家手册的水滴图形及可见设备名称。[图案生成脚本](artwork.py) · [随 GLB 嵌入的贴图](panel-markings.png)
