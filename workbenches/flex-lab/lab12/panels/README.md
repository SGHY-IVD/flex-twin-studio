# Flex 后板与底侧检修孔

## 后板两块黑色涂层的照明差异

默认装配的 R11 真实工作台从后方观察，能看到横跨风扇及维修口的矩形和大三角。普通 GLB 查看器的统一环境光下，大块花面消失。完整工作台的 draw 记录显示，主体复合网格的包围盒中心在机舱内，渲染器对它使用了局部机舱反射和 0.33 的环境强度，并衰减大面积室灯。用于裁出电源与通信口的余面拥有靠后的包围盒，渲染器对其使用外部环境。二者共用同一份 GLB 黑色涂层。

下表取自 600 × 375 的独立回放。裸机沿用实际工作台的机身坐标、反射探针代码及烘焙 HDR，两个固定方向光用于重拍。每格取相同 9 × 9 像素窗口的灰度中位数，范围 0–255。

| 固定机位测试 | (235, 90) | (340, 90) | (435, 95) | (500, 95) |
|---|---:|---:|---:|---:|
| R11 | 68 | 12 | 69 | 13 |
| R11 隐藏铭牌与栅孔印刷层 | 68 | 12 | 69 | 13 |
| R11 强制主后板沿用裁切余面的外部环境 | 68 | 67 | 69 | 71 |
| R12 按几何范围自动匹配环境 | 68 | 67 | 69 | 71 |

R12 把覆盖后侧 2.55 mm 范围的 454 个原有黑壳三角重组为独立绘制组，并收紧这一组的 POSITION accessor。184 个最外平面三角中，165 个来自主壳体，19 个来自输入输出接口裁切。油漆、接口边缘、印刷层及内腔反射设置沿用原有数据。局部平行光斜视时，原有黑板与白色壳边相邻处仍可辨认亚像素浅线。本轮确认的广域花面由反射探针错配造成。

## 左右底侧盖

官方侧视产品图中的两组黑色盖板，每组有两枚带圆角的盖面、纵向接缝和中部短凹口。以图上壳体前后缘校准比例，图中两组盖板横向范围约为 373–585 和 600–812 像素。对应机身局部中心约 Z = −100 和 −318 mm，Y = −80 mm，外形约 204 × 49 mm。这些数值是由正侧视图估算的外观尺寸。[Opentrons Flex 单机侧视](https://cdn11.bigcommerce.com/s-zmwgbev7rb/products/424/images/943/Flex-7__04176.1729268554.1280.1280__51579.1756994502.1280.1280.png?c=1) · [机身后视](https://cdn11.bigcommerce.com/s-zmwgbev7rb/products/424/images/944/Flex-4__92221.1729268554.1280.1280__97372.1756994502.1280.1280.png?c=1)

四块独立可操作的下侧盖复用一个网格及一份哑光聚合物材质，左右各有前、后两块。盖下面的钢板双面均有贯通开口和收边。拆下后能看到原机身内侧的支撑构件。走线及排风盖的位置依据 Flex 术语表和热循环仪走线安装图。[Flex 术语表](https://docs.opentrons.com/flex/glossary/) · [热循环仪电源及 USB 走线](https://docs.opentrons.com/thermocycler/installation-flex/)

Stacker 的适配件是右侧下窗及对应甲板行的小检修盖。安装图显示，替换后的窗下方仍有两组深色走线盖。工作台保留 Stacker 独立窗资产的 A–D 接口和紧固件。新盖的拆装仅切换该块走线盖的可见性。[Stacker 安装说明](https://docs.opentrons.com/stacker-manual/installation/) · [右侧替换窗与底侧盖对照](https://docs.opentrons.com/stacker-manual/images/access-panel.png)

在主机或裸机的单件检视动作菜单选择“拆下左前侧盖”等命令，按“执行”。同一命令随装配状态变为“装回左前侧盖”。在漫游中可通过现有主机动作切换入口操作。GLB 使用四个命名节点保存拆卸单元，节点 extras 的 flexSideCover 字段记录所在侧、前后位及沿机身局部轴的取出方向。

## 复验

在仓库根目录执行。将路径换成实际解压位置。几何检查会在三个宿主上分别发出 40 条探针，验证两个壳面已裁开，并检查所有后板外平面三角所属绘制组的边界。

```sh
python workbenches/flex-lab/lab12/panels/verify.py /path/to/R12/models
python workbenches/flex-lab/lab12/panels/study.py \
  /path/to/R11/models/R03/robot/flex_robot_base_deck_rim_r02.glb \
  /path/to/R12/models/R03/robot/flex_robot_base_deck_rim_r02.glb \
  /path/to/probe-study --three /path/to/node_modules/three --chromium /path/to/chromium
```

回放使用与工作台一致的 Three.js、Python Playwright、Pillow 和 NumPy。probe-study 目录中包含逐帧 PNG、相机、亮度采样及逐绘制组的反射条件。

工作台动作验证可直接使用解包后的 R12 发布目录。检查从正常的资产列表进入裸机单件检视，逐一拆下并装回四个侧盖。每步断言其余三个可见状态，保存装配、仅拆下一块的截图以及命令记录。

```sh
python workbenches/flex-lab/lab12/panels/verify_workbench.py \
  /path/to/R12 /path/to/side-cover-actions --chromium /path/to/chromium
```

[后板探针消融与左侧盖的相同机位对照](chassis-study.jpg)

[正式发布页面的同机位整装及拆盖图](published-chassis.jpg) · [八次实际菜单操作与可见状态](published-controls.json)

动作复验在最终流式页装入实际 GLB，使用原有动作菜单。采样程序按需调用同一渲染器绘制装回及拆下两帧，以减少软件 GPU 的连续绘制负载。软件渲染环境中的首次完整房间绘制曾与多路验证任务竞争内存；逐帧回放及正式房间视图分别复核。
