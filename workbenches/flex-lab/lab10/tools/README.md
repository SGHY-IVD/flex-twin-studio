# R10 移液器、夹持器与持有附件

此包直接生成标准 glTF 动画。独立工具把可用动作写在活动 scene 的 `extras.fdt_module_motion`，组合设备和房间分别写在 `GRIPPER_FLEX`、`FLEX_96CHANNEL_1000_ROOT` 的 extras 中。所有工具的动作 ID、唯一 clip 名、状态和资料 URL 见 [catalog.json](catalog.json)。

| 独立 GLB | 拾取演示 | 已安装枪头重叠 | 退出或开合 |
|---|---|---|---|
| R03 单通道 | 1000 µL，单喷嘴压入。该配置的压合距离 13 mm | 9.65 mm，SingleA1 / v0 | 原黑色退枪套与固定钢喷嘴分件，套筒下行再复位 |
| R03 八通道 | 1000 µL，整列八头压入。该配置的压合距离 13 mm | 9.67 mm，Full / v3 | 同一块八孔退枪板下行，钢喷嘴保持原位 |
| R04 96 × 200 µL | 96 头整架，机头已对准托架插销，盒内吸头向上就座 | 9.58 mm，Full / v1 | 原 TIP_EJECTOR_SLIDE 带动外露面板 |
| R04 96 × 1000 µL | 同上，1000 µL 枪头长度与资产库单件一致 | 10.21 mm，Full / v1 | 同上；设备和室景内的同型号也可播放 |
| R03 Flex 夹持器 | 宽位两接触锚相距 90 mm。两侧各移动约 15.5 mm | 原场景窄位实测 59 mm | 两指沿 glTF 局部 ±Z 对称开合，接触锚随各自原指移动 |

[独立 GLB 摄影棚截图与官方产品图](review/instrument-review.jpg)

### 实物、软件定义和外露运动的依据

原 R03 通用单通道和八通道模型没有体积 SKU。此处使用官方 1000 µL 作为这两件的展示配置。八通道外观按官方两页产品说明的第 2 页正面视图调校。上部环状水滴复用包中 96 通道工具已有轮廓，前面板下部具有青色斜体 FLEX、1000 µL 与 8-Channel 三行印字。位置和色值从产品图估计；二维观察不能提供工厂丝印的精确尺寸。[官方部件视图，第 2 页](https://insights.opentrons.com/hubfs/Products/Flex/Opentrons%20Flex%201%268-Channel%20Pipette_One%20Sheeter.pdf#page=2) · [八通道安装说明与另一个角度](https://insights.opentrons.com/hubfs/Products/Flex/Flex%208-Channel%20Pipette%20Quickstart%20Guide.pdf)

压入式机头的动作会先下降，插入阶段保持预览枪头相对工作面静止，提起后枪头随喷嘴运动。96 通道满配使用托架。设备先落在定位销上，再用凸轮拉起托架与枪头盒，使枪头套上喷嘴。此工具局部演示从对准定位销后开始，仅显示持有附件与工具。官方定义规定的 10 mm 拾取、10.8 mm 退出属于凸轮驱动参数。外露退枪套或退枪面板采用 3 mm 局部演示行程，释放后的约 3 cm 下落和时间均用于数字展示。[Flex 移液器与托架说明](https://docs.opentrons.com/flex/system-description/pipettes/#pipette-tip-rack-adapter) · [移液器 API 的吸头操作](https://docs.opentrons.com/python-api/building-block-commands/pipette-tips/)

重叠量取固定版本的工具定义、选定喷嘴布局和具体无滤芯吸头 SKU 的覆盖值。GLB 中偏移以米保存。夹持器采用 gripperV1 的 58–90 mm 配置，窄位保留原 GLB 的 59 mm 接触锚间距。另一个官方配置 gripperV1.3 的范围为 60–92 mm。两份定义对应不同硬件版本。[夹持器部件与双指运动](https://docs.opentrons.com/flex/system-description/gripper/#gripper-specifications) · [gripperV1](https://github.com/Opentrons/opentrons/blob/cb3227a0901b52ef7c737ffb530ec492110332c5/shared-data/gripper/definitions/1/gripperV1.json) · [gripperV1.3](https://github.com/Opentrons/opentrons/blob/cb3227a0901b52ef7c737ffb530ec492110332c5/shared-data/gripper/definitions/1/gripperV1.3.json)

### 集成

`surface.apply(doc, binary, asset_id)` 可重复调用。每个吸头预览是已有中空枪头单件 GLB 的 mesh 实例，直接挂在自己的原始喷嘴锚下。同一工具只存一份网格、纹理和材质，动作共用相同的采样器。零比例与阶梯插值控制装卸边界；退出时先作短程脱离再消失。包含实物枪头道具的宿主可按 `fdt_role="visual_tip_attachment"` 隐藏相同喷嘴的预览件。独立 GLB 具备完整的普通 glTF 动画；第一方宿主按 requires / sets 保持状态。移液器支持整组拾取，部分装填属于不同的布局配置。[官方部分吸头配置](https://docs.opentrons.com/flex/system-description/pipettes/#partial-tip-pickup)

铭牌纹理已内嵌于独立输出，可用 `python tools/label.py` 在 lab10 目录重新生成源 PNG。7 件 GLB 的原有节点、父链与静止变换已核对，新增附件直接挂接自身锚点。Khronos glTF Validator 2.0.0-dev.3.10 对 7 件生成件均报告 0 个错误。
