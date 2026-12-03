# Flex Heater-Shaker GEN1 · R5

双击根目录的 `HS_GEN1_R5_Review.html` 可离线比较两档装配。默认从俯视观察两侧夹爪槽。点“铭牌侧槽口”放大，拖动“开合进度”可检查槽口在不同姿态的轮廓。“装板夹持”和“夹爪俯视”会按项目锚点显示 PCR 适配器与 NEST 96 孔全裙边板，两款参考件只随演示页显示。

- `GLB/` 含两档完整装配、两档独立本体、两档独立 Caddy。
- `Blender/` 含 R5 可编辑 LOD0 母版及共享材质库，两个文件请放在同一目录。此次以已存原生工程为底，按已交付模型更新网格、UV 和动作。
- `Sources/` 与 `Inputs/` 给出本次从已验收的 R4 双档生成 R5 的完整配方。模式修改以该版本的 R4 输入为基准。逐代维护时，以本轮确认的 R5 作为下一次修改的基线。
- `QA/` 含导出网格、槽口、接触及母版核对记录。几何中的毫米数为项目模型拟合值。

## 重建本轮交付件

在解压目录，使用 Python 3、NumPy、SciPy 执行以下命令。默认输出到 `build/`。

```sh
python Sources/build_release.py
```

可用 Blender 检查 R5 原生文件与装配 LOD0 的一致性。

```sh
blender -b Blender/Heater_Shaker_GEN1_R5_Master.blend --python-exit-code 1 -P Sources/restore_native.py -- verify --target GLB/Flex_Heater_Shaker_GEN1_LOD0.glb
```

以参考板裙首次接触作为铭牌端夹爪的闭合终点。两个内折翼进入接触区，中间直段与板裙之间仍有间隙。与夹爪相邻的两段黑色台边随振荡台一起移动；它们与爪根的间隙单独核对。板件参考模型、机械工位和实际测量须采用同一坐标约定。本轮尺寸适用于包内参考装配，实物加工公差及不同板裙轮廓需另行比对。
