# Flex 后盖、龙门挂座与工具

实拍 03、04 把主机后部的三处关系定位清楚了。铭牌位于电源开关上方，通信接口伸进接线井顶面，井外的电源开关带有独立摇臂。05 正面近照给出了左右挂座的定位销、触点座、白色对齐线和盖板接缝。工程文件 415-00319 进一步确认了后盖中段是连续的 2 mm 钣金。

![R12.4 与本组 R12.5 局部精修的同机位对照](comparison.webp)

左列为 R12.4，右列为本组修改。六行依次为后盖、供电井、从下方可见的通信井顶面、空挂座、接触区和 200 µL 移液器正面。两列使用同一镜头和照明，全部由 GLB 渲染。上方比例、边缘高光与白字可借助同一行横向比较。

## 逐资产核对

| 资产 | 实拍与官方依据 | 本轮结果 |
| --- | --- | --- |
| 裸机 `R03/robot/flex_robot_base_deck_rim_r02` | 01、03、04、05，后板 STEP，官方接口图与龙门组件图 | 保留两处后盖原开孔，重作井口倒圆、内壁、向下的 AUX 金属套与 USB-B、以太网、IEC 插座。摇臂有斜面和 I/O 白字，图符位于对应部件正上方。深灰双栏铭牌移到开关上方。删除后板中段的两处旧风扇图形。|
| `R05/device/flex` | 03、04、18、19，官方 96 道安装说明 | 复用相同后盖、左/右挂座几何与 96 道正牌材质；核对场景内的桥板、移液器与抓手父件。|
| `room` | 同上 | 房间内设备采用与独立件相同的局部坐标。回归比较三份后盖及四份 96 道正牌。|
| 单通道 1000 µL，`R03/robot/flex_pipette_single` | 01、05、19，官方 1/8 道规格及安装资料 | 正面黑漆、银漆侧板、独立紧固件与后导孔已有对应网格。新增的是龙门侧配合件。用两个现有后导孔实测网格深度，核对吸头拾取和退头两段动作。 |
| 八通道 1000 µL，`R03/robot/flex_pipette_8ch` | 05、19，同系列官方资料 | 核对后导孔、中央接点座、八个吸嘴及公共退头滑件。挂座的导销与单/八道的孔中心共轴。19 能判断整体配色与装机关系，独立背面的细节依据见 [R11 资料](../../../lab11/narrow/README.md)。|
| 96 道 200 µL，`R04/pipette/flex_96channel_200` | 18 的正牌可辨认 200 µL，官方 96 道 Quickstart | 依据黑底浅字调整独立铭牌与字形反射，消除原图层较粗的横向金属纹。正面的两道紧固入口、底下退头件及四个定位套与已有网格一致。 |
| 96 道 1000 µL，`R04/pipette/flex_96channel_1000` | 官方 Quickstart 同时覆盖两个量程，18 用于材质参考 | 采用相同名牌表面，保留本型号的 1000 µL 字形。核对退头预览、拾取与退头动作，现有后接点和导孔仍位于原挂接坐标。|
| 96 道桥板，`R04/pipette/flex_96channel_mounting_plate` | 18、官方装板图与安装说明 | 核对跨双座的固定框架、两个朝工具的上导销及下横梁螺钉通孔。这件桥板在组装图中位于 96 道头后侧。|
| 抓手，`R03/robot/flex_gripper` | 19 装机图，官方抓手组件和动作说明 | 核对侧部延伸座、下方校准针收纳、两夹指和两块深色接触垫。两块垫分别属于自己的夹指，张开与闭合各自保留两条轨道。|

## 配合细节及证据范围

- 03、04 可见通信井上沿悬垂的两只 AUX 银色圆套。模型借用官方公布的 M12、USB-B 和以太网类型，以及原有 IEC 接头截面；将配接方向转向井内下方。井深从 R12.4 的 15 mm 改为 34 mm，为现有插座和顶部走线空间留出可见余量。34 mm 是本模型的拟合深度。
- 铭牌和接口图案由 [artwork.py](artwork.py) 重绘。图上包含产品名称、官网、通用输入额定值、两枚实拍可见的警示图符及空白序列号栏。样机识别码、条码和认证图章均未用于模型。
- 后板旧风扇格栅的两个直径约 112 mm 的图案来自 R10 平面贴图。04 和 STEP 后板对应区域均显示连续板面。修订在两处单独裁切旧图形，边界外继续采样原贴图。
- 05 的带接点黑座、成对银销和开口螺孔均建在各自 Z 挂座的网格中。白线在右侧盖板处中断，右上分板线和两枚盖板螺头均可见。接点按照片重建可见行与明暗，不推定电气定义。透明覆盖标贴是否属于标准出厂状态仍待核实。
- 两个挂座的旧宽平面伸过工具装配零点约 2.06 mm。将原实体向龙门内收 1.95 mm 后，挂座主面止于约 +0.112 mm；两根新增导向销端部为 +4.12 mm，窄头孔底为 +4.37 mm。四个接收螺孔均切穿原上表面，模型孔底在 −1.65 mm。这里记录的是可复验的模型配合量，实物直径、深度及装配公差仍需测量。

## 材质和动作

机身与挂座板件沿用主机银/黑喷漆规则。各功能表面独立赋材。

| 材质 | 使用部位 |
| --- | --- |
| `R125_HOST_RECESS_LINER`、`R125_HOST_SOCKET_POLYMER` | 低反射黑色接线井内壁；电源摇臂、接口绝缘体、接点座与孔底 |
| `R125_HOST_CONNECTOR_STEEL`、`R125_HOST_CONTACT` | AUX 金属套、接口外壳、导向销与紧固件；小型接触片 |
| `R125_HOST_SCREENPRINT`、`R125_HOST_PRINT_ATLAS` | 挂座白色对齐线、摇臂 I/O、后盖丝印及机器铭牌 |
| `R125_96_ID_PLATE`、`R125_96_ID_INK` | 两个量程的固定正牌和包括数字在内的独立浅色字形 |
| 现有显示、退头件和夹持垫材质 | 触摸屏、移液器滑件、抓手夹指各自保留其运动父件 |

## 复验与补拍

在仓库根目录运行以下命令，参数指向完整 R12.4 模型目录。可追加 `--after path/to/models` 检查完整发布目录里的最终网格。

```sh
python workbenches/flex-lab/lab12/refine125/host/verify.py .tmp/r124/models
```

独立回归检查 9 项资产、27 段原始动画的挂接和关键帧数据。三份机身的新增局部网格和着色属性逐字节一致，四处 96 道正牌几何相同。射线核查两处井底、倾斜摇臂、AUX 套口与孔底、四个挂座螺孔，以及单/八道导孔的 0.25 mm 模型余量。对同一份资产重复应用修订得到同一结果。

下一轮建议优先补以下角度。拍摄设备上的识别码可以预先遮挡。

1. 从下方斜向上拍两个接线井，各一张。让开口前缘、后壁和所有插口同时入画；旁边放一把短尺，可校准井深、IEC 高度和摇臂突出量。
2. 单道及八道 1000 µL 各拍一张安装背面和一张 30° 掠射光侧面，比例尺与背板处于同一平面。用于确认导孔口沿、接点长宽和上部银漆微纹。
3. 若桥板或抓手已有离机机会，拍桥板前后面、96 道 1000 µL 的背面，以及抓手张开时两块垫的内侧。可区分孔壁、接触面纹理与装机阴影。

## 厂家资料

- 后盖连接和设备参数。[接口说明及分布图](https://docs.opentrons.com/flex/system-description/connections/) · [额定电源及铭牌位置](https://docs.opentrons.com/flex/system-description/specs/)
- 龙门、挂座与器械。[机构说明](https://docs.opentrons.com/flex/system-description/robot/#gantry) · [安装与校准](https://docs.opentrons.com/flex/installation/instruments/) · [移液器动作](https://docs.opentrons.com/flex/system-description/pipettes/)
- 移液器部件与桥板。[单、八通道规格图](https://insights.opentrons.com/hubfs/Products/Flex/Opentrons%20Flex%201%268-Channel%20Pipette_One%20Sheeter.pdf) · [96 通道 Quickstart](https://insights.opentrons.com/hubfs/Products/Flex/Flex%2096-Channel%20Pipette%20Quickstart%20Guide.pdf) · [原厂装桥板演示](https://github.com/Opentrons/opentrons/blob/072c2cf2c1fea085ff1a67e8a9c205a2602e2282/app/src/assets/videos/pipette-wizard-flows/Pipette_Attach_Plate_96.webm)
- 抓手部件与运动。[夹指与校准针说明](https://docs.opentrons.com/flex/system-description/gripper/) · [原厂安装演示](https://github.com/Opentrons/opentrons/blob/072c2cf2c1fea085ff1a67e8a9c205a2602e2282/app/src/assets/videos/gripper-wizards/MOUNT_GRIPPER.webm)
