# Flex R12.4 实体表面核对

[逐资产核对表](qa/hardware-audit.csv) 按发布清单收录 129 个 GLB，列出部件、实际使用的材质和参考链接。硬件表面层改动其中 28 件资产的 221 个绘制图元。堆栈侧窗挡板和主机底架由同版其他构建步骤处理，其改动不计入本表。

## 实物与模型的对应

| 实体位置 | 本次分配 | 核对用的官网资料 |
| --- | --- | --- |
| 普通甲板托板、拓展位托板、caddy 上缘和沉头孔 | 机械加工铝外观。普通托板与 caddy 顶面共享金属度、粗糙度与低强度细纹。 | [机器人结构说明](https://docs.opentrons.com/flex/system-description/robot/) · [拓展位照片](https://docs.opentrons.com/flex/images/staging-slot.png) |
| 热振荡、温控、热循环 caddy | 下托架为柔和的浅银色；圆杆把手保留更集中、随视角移动的金属高光。温控两侧原先是黑色的提手恢复成银色。 | [热振荡](https://docs.opentrons.com/flex/images/caddy-heater-shaker.png) · [温控](https://docs.opentrons.com/flex/images/caddy-temperature-module.png) · [热循环](https://docs.opentrons.com/flex/images/caddy-thermocycler.png) |
| 单、八、96 通道移液器、抓手 | 壳体的银色面和石墨黑面共用两组涂层参数。标识、吸头接口、夹持垫和紧固件保留各自的材质。 | [移液器部件图](https://docs.opentrons.com/flex/images/pipette-components.png) · [产品手册第 5 页](https://insights.opentrons.com/hubfs/Products/Flex/Opentrons%20Flex%20Brochure.pdf#page=5) · [抓手部件图](https://docs.opentrons.com/flex/images/gripper-components.png) |
| HEPA/UV 和吸光度读板器 | HEPA/UV 前围板和上盖为银色，窄侧面为石墨黑。读板器盖顶为银色，下壳保留黑色。两者的灯、窗口和标识单独保留。 | [HEPA/UV](https://docs.opentrons.com/flex/images/hepa-uv-hero.png) · [读板器开盖](https://docs.opentrons.com/flex/images/plate-reader-hero-lid-off.png) |
| 主机、甲板、电动部件和耗材 | 在有独立分区的壳体和框架上应用涂层。透明观察窗、丝印、接触面、实验耗材和环境家具沿用各自的表面。 | [整机照片](https://docs.opentrons.com/flex/images/flex-hero.png) · [耗材产品目录](https://labware.opentrons.com/) |

## 着色参数

| 表面 | sRGB 基色 | 金属度 | 粗糙度 |
| --- | --- | --- | --- |
| 银色涂层 | `#C3C5C5` | 0.27 | 0.40 |
| 黑色涂层 | `#343638` | 0.17 | 0.34 |
| 甲板、caddy 上缘 | `#C7C8C7` | 0.93 | 0.35 |
| caddy 圆杆把手 | `#C9CACA` | 0.92 | 0.29 |

以上参数为按官网图比较亮面、暗面和高光宽度所得的渲染近似值。实物涂层配方、光源和相机标定数据未公开。两类涂层的清漆强度为 0.09。有对应 UV 的表面复用随部件移动的细纹法线，强度为 0.24。无需新贴图；材质中不添加环境投影。

## 构建与复核

发布构建以 `surface.apply(doc, binary, asset_id)` 处理解包的 GLB。新建零件可用 `surface.coating(doc, "silver")` 或 `surface.coating(doc, "black")` 共享涂层。HEPA/UV 原围板的一个绘制图元按现有三角面分成两组，便于单独着色，渲染增加一次绘制。其余表面改动只更换现有图元引用的材质。

在仓库的 `workbenches/flex-lab` 下运行以下命令。第一个参数是含发布清单 `assets-r12.json` 和模型的基准包目录，第二个参数用于写出 CSV 和检查结果。

```sh
python lab12/hardware_finishes/audit.py /path/to/baseline lab12/hardware_finishes/qa
```

检查会核对源 GLB 的 SHA-256、每个原有节点和动画片段、三角面组成、纹理坐标以及重复运行结果。[本版检查记录](qa/checks.json)
