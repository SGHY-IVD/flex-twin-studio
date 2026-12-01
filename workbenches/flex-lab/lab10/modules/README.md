# R10 模块机构

`apply.py` 将 R09 独立 GLB 转为带标准 glTF 动画及模块动作定义的模型。读取入口为 `gltf.scene.userData.fdt_module_motion`。运行时按实例维护动作前置条件与完成状态；门、夹轨、密封面、滤芯等可停留在动作末端，振荡和升板演示会自行回位。状态、动画和载物对象的对应关系见 [契约](contract.json)。目录内的 Python 只处理本地模型。

### 振荡、温控与被动磁力床

| 部件 | 可动网格与范围 | 来源和判断 |
|---|---|---|
| 加热振荡器左右托架版 | `LATCH_INBOARD_JAW` 和 `LATCH_OUTBOARD_JAW` 各带轨和连杆。以本地 X 向相反方向各开 3 mm，0.60 秒单程。闭合后，`SHAKER_PLATFORM` 以俯视顺时针、直径 2 mm、200 rpm 水平公转；一周渐入，四周稳态，一周回中。孔板、适配器和锁扣随平台平移，托架、外壳和螺钉保持原位。 | 厂家规格明确给出直径、方向和范围 200–3000 rpm。3 mm 夹轨位移是在既有壳、轨和上缘几何及共享数据包络内择取的展示值，官方资料没有给出轨道线行程或加减速曲线。API 区分打开／闭合，并要求闭锁后摇动。[实物与原始节点外观](../../lab09/modules/review/B1-official-and-glb.jpg) · [规格](https://docs.opentrons.com/heater-shaker/specifications/) · [API 状态](https://docs.opentrons.com/python-api/reference/heater-shaker/) · [数据定义](https://github.com/Opentrons/opentrons/blob/v10.1.0/shared-data/module/definitions/3/heaterShakerModuleV1.json) |
| 热循环仪 GEN2 | `HEATED_LID_HINGE` 以本地 X 从 0 转到 −90°。打开时密封面、框、销与中心标记先抬入盖中 1.4 mm，然后随盖转动；关闭按反序。仅盖开时可单独演示升板，拨指和承载组上升 3.5 mm 后回位，同时盖适度后仰并回到竖直。 | 厂家固件的盖开端姿为 90°，120° 是寻找限位的指令上限。手册写明，升板由操作者在开盖时长按按钮 3 秒触发。固件有多次松板脉冲；本段显示一次松板、抬升与回位。1.4 / 3.5 mm、−110° 展示峰值与动画时序未作实物标定。[开合图与硬件标注](https://docs.opentrons.com/thermocycler-manual/specifications/) · [官方白皮书第 2 页](https://insights.opentrons.com/hubfs/Products/Modules/Thermocycler%20GEN2%20White%20Paper.pdf#page=2) · [API 与升板功能](https://docs.opentrons.com/python-api/modules/thermocycler/) · [固件限位及升板状态机](https://github.com/Opentrons/opentrons-modules/blob/a7ce71d74b6d6c19e79ecd82bf3fad7231b736ee/stm32-modules/include/thermocycler-gen2/thermocycler-gen2/motor_task.hpp) · [数据定义](https://github.com/Opentrons/opentrons/blob/v10.1.0/shared-data/module/definitions/3/thermocyclerModuleV2.json) |
| 磁力块 | `SPRING_MOUNTED_BED` 的 R09 压缩轨迹保留，并增加反向释放。行程 0.5 mm、局部 −Y，表示外部载荷下的弹簧让位。 | 厂家确认该 Flex 模块无电，由静态环形磁体和弹簧床构成。0.5 mm 来自原项目展示值，无厂家弹簧行程数据。[实物与工作原理](https://docs.opentrons.com/flex/modules/magnetic-block/) · [API 模块分类](https://docs.opentrons.com/python-api/modules/) · [数据定义](https://github.com/Opentrons/opentrons/blob/v10.1.0/shared-data/module/definitions/3/magneticBlockV1.json) |
| 温控模块左右版 | `thermal=heating/cooling/idle` 驱动状态显示。上表面、可拆热块及外壳固定。 | 厂家介绍和性能白皮书描述固定热电热块的升／降温。适配器整件坐入模块；本体没有需要随这些状态移动的外部执行器。[技术说明](https://docs.opentrons.com/flex/modules/temperature/) · [性能白皮书](https://insights.opentrons.com/hubfs/Products/Modules/Temperature%20Module%20White%20Paper.pdf#page=2) · [数据定义](https://github.com/Opentrons/opentrons/blob/v10.1.0/shared-data/module/definitions/3/temperatureModuleV2.json) |

### 外部组件与装配

堆栈、读板器、HEPA/UV、真空件的逐项来源记录在 [附件动作定义](accessories.py) 对应的 `mechanisms[].evidence`。堆栈的循环作用于滑车、升降台与仓底机构；它不会产生虚构的库存变化。读板器的可卸光源盖与真空围框由外部夹爪搬运，单件模块暴露实例内源点和目的点，宿主搬动真实的已装载对象。HEPA 服务盖和滤芯保留原轨迹，灯管的安装或取下按照单件是否可见相应呈现。泵和通气阀的状态独立，甲板表面没有压力动作造成的结构位移。

堆栈可卸托盘、真空围框/垫片/网板、温控及振荡器适配器，以及固定安装板等可保留独立 GLB。移动时由承载节点或外部夹爪带动。R09 房间及主机内没有这些模块的竣工内嵌副本，现有动态装入机制直接复用模块的 clip 与动作元数据。振荡承载点为 `SHAKER_PLATFORM`，磁力床为 `SPRING_MOUNTED_BED`，热循环仪升板承载点为 `PLATE_LIFT_MECHANISM`。装载时保留世界姿态，再挂到相应的运动组。

每个原有节点、锚点、三角面、材质与旧动画均可追溯。右侧振荡器平台原以等价的刚性偏航矩阵存储；为满足 glTF 动画目标的 TRS 要求，写入动画前仅将该节点矩阵等价拆成平移和单位四元数，允许误差低于 10⁻⁹。外部模型无需依赖工作台页面即可播放原生 clips。

### 验证

在项目根运行：

```sh
python workbenches/flex-lab/lab10/modules/verify.py --report /tmp/flex-r10-module-check.json
python workbenches/flex-lab/lab10/modules/verify.py --released workbenches/flex-lab/lab10/out/models
```

第一条使用本机已生成的 R09 GLB，逐项检查非目标资源保持、原始二进制和旧动画、二次转换一致、状态可达、夹轨对称、圆轨道与升盖时序。第二条对实际集成后的 GLB 检查相同契约、目标位姿和端点。结果见 [模型审查记录](check-report.json)。
