当前发布的托架使用 2.15 mm 深的内六角和 12 mm 头下长度，验收见 [阶段入口](../acceptance/README.md)。下文记录 R11 到 R12 的迁移过程。

# 两系模块托架固定座与开关

R12 打磨 Heater-Shaker GEN1、Temperature Module GEN2 各自的左、右托架。四个资产都展示装好固定螺钉的状态。两颗托架水平固定螺钉与四角立柱头、模块本体的夹紧锚各自独立。Heater-Shaker 本体使用 T10 锚，与模型中新增的托架六角槽分属不同零件。

| 部位 | R11 检查 | R12 模型 |
| --- | --- | --- |
| Heater-Shaker 两侧横梁 | 一端为整片实心表面，另一端有浅半槽 | 从原网格切孔，插入有底壁/侧壁的沉座。圆耳支承较窄的内侧横梁。 |
| Temperature Module 两侧横梁 | 两端原有 5 mm 深沉台、中央通孔和具名固定轴 | 将两颗螺钉装入原孔。原沉台、裙边、导风罩和双手柄保留。 |
| 螺钉 | 两系均有四个立柱头，其余两安装位缺少螺钉 | 六角内腔有六个平面、槽底、倒角及轴段，驱动面实测深度 1.07 mm。 |
| Heater-Shaker 开关 | 旧杠杆下端与机身按钮相距约 2.65 mm | 外部接触足与原杠杆下端接合，末端正对按钮，两手型静止间隙均为 0.12 mm。 |
| Temperature Module 开关 | 已有拨片、连杆及接触足 | 两手型原足至按钮均为 0.085 mm，保留原件。 |

[官方托架单件图](https://docs.opentrons.com/flex/modules/caddy/) 显示银色上框、裸托架、立柱以及 Heater-Shaker 黑色接触足。[Heater-Shaker 安装图册，第 18 页](https://insights.opentrons.com/hubfs/Products/Modules/Heater-Shaker%20Manual.pdf#page=18) 和 [温控模块安装说明](https://docs.opentrons.com/temperature-module/installation-flex/) 要求将托架开关和模块按钮对正。

源片从未装入模块的角度展示托架。通孔中心来自 Temperature Module 源资产的两处具名轴，外形按照片和临近 CAD 骨架确定。凹槽深度、螺头轮廓、支承耳及按钮接触面的尺寸属于渲染用估计值。外部拨片和接触足展示静止关系，内部传动与实测按压行程未建模。原资产动作和锚点保持可复用。

[实物参考与局部对照](comparison.jpg) 使用相同 GLB 相机／照明，展示两种托架的内侧固定位置，以及 Heater-Shaker 杠杆、按钮关系。[几何射线记录](checks.json) 覆盖四件、八处轴心、六角顶点和平边、槽底深度、原锚点和两种按钮接触间隙。复测命令从 `workbenches/flex-lab` 执行。

```sh
python -m lab12.caddies.check R11/models R12/models
```
