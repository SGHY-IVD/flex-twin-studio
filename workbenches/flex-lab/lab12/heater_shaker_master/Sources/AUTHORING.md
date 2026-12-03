# Heater-Shaker GEN1 R5 原生母版

用 Blender 4.3 或兼容版本打开 `Heater_Shaker_GEN1_R5_Master.blend`。将 `Flex_Temperature_Materials.blend` 放在同一目录，主文件通过相对路径链接项目的共用材质。图像已随母版和材质库打包。

## 修改位置

- 铭牌端夹爪沿用 `LATCH_INBOARD_JAW` 转轴。可在其子对象上编辑两根销、夹条和连接颈；张开与闭合曲线是 `R10_HS_Latch_Open`、`R10_HS_Latch_Close` 中对应内爪的 Blender Action。另一端夹爪与振荡平台各保留原动作。
- 中央让位槽由 `SHAKER_CARRIER_MESH` 和 `SHAKER_MOVING_PLATFORM_RIM` 两个实体共同围成。
- 电源片、立杆、触脚与印刷符号各有一个 `ModuleSupported` 形态键。四处同时置 1 为装机，置 0 为空托。
- 网格可在 Edit Mode 修改。材质槽、原生节点树、两套 UV、贴纸位置和配色变体沿用 R3 的原生绑定。

## 恢复依据

以归档的 R3 原生母版为起点，按发布过的 R4 高档恢复 13 个有变化的网格。再对照 R5 高档更新 6 个网格和内爪两条已有动作曲线。变化网格采用对应版本高档的三角拓扑、分裂法线和 UV，可以直接编辑。既有层级、基准节点、其他工作网格、原材质数据块、动作轨道和相对链接均来自原生工程。

用新的 Blender 进程重新打开 R5 后，逐三角角点、UV、法线、四个形态键和五条动作通道与交付高档逐值相等。核查覆盖 126 节点、92 个网格对象、151,792 个三角形、42 个材质、16 张已内嵌贴图和 68 个材质变体绑定。各节点本地矩阵的最大绝对数值差为 4.1 × 10⁻⁹ 以内。

## 复核

在带有 `restore_native.py` 的目录执行以下命令，将文件路径换为本地相应文件。脚本使用 Blender 自带的 Python 和 NumPy。

```bash
blender -b ../Blender/Heater_Shaker_GEN1_R5_Master.blend --python-exit-code 1 --python restore_native.py -- verify --target ../GLB/Flex_Heater_Shaker_GEN1_LOD0.glb
```

R5 高档参照文件的 SHA-256 为 `7915b6b126de99913e47d7e2d2325aba03665ac93c53398532b9af8b1d09b470`。在候选版本上重复局部回装时，调用 `restore` 并传入该母版对应的旧高档、目标高档和新文件名。附带的 `R5_migration.json` 列出改动，`R5_verified.json` 记录重新打开后的逐项误差。
