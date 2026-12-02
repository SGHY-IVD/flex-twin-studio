# Flex 实验室 R08 开发交接

R08 是可独立运行和重建的实验室装配工作台。起点是本仓库 2026-06-20 的提交 `eaeae71487f77102c982d40a27897bceb48ecbdc`。接手后，先从本页复现 R08，再按主框架的资产合约选择要迁入的部件。

## 从干净检出开始

在仓库根目录运行。文件校验只需 Python 3.10 或更高。构建还需 Node.js 和 npm，首次安装锁定的依赖时需要联网，生成的网页支持离线打开。

```sh
python workbenches/flex-lab/build.py --verify-only
python workbenches/flex-lab/build.py
```

在桌面 Chrome 或 Edge 打开 `workbenches/flex-lab/lab08/output/Flex_Lab_R08.html`。默认在实验台前，可切换「第一人称」，点击「操作区」显示工程轮廓。当前干净构建的 HTML 为 51,295,359 字节，SHA-256 为 `867b1251c983359e6bc591a3ca63b4c2695ba4cc661096700c2f39c57ae8a5f5`。

| 要找的内容 | 入口 |
| --- | --- |
| 128 项编号资产及装配房间，各自可独立导入 | [129 个 GLB](../../workbenches/flex-lab/models/) |
| 逐项新旧路径、哈希、几何与材质变化、六月同名候选 | [资产索引](../../workbenches/flex-lab/assets-r08.json) |
| 最新可编辑的初始装配与灯光 | [R08 Blender 场景](../../workbenches/flex-lab/blender/Flex_Lab_Studio_R08.blend) |
| 烘焙输入、源材质、灯具和反射探针 | [materials](../../workbenches/flex-lab/lab08/materials/) · [lighting](../../workbenches/flex-lab/lab08/lighting/) |
| 装配、可动部件、工程轮廓和第一人称 | [assembly](../../workbenches/flex-lab/lab08/assembly/) · [ui](../../workbenches/flex-lab/lab08/ui/) |
| 几何、锚点、浏览器验证和镜头测量 | [几何审计](../../workbenches/flex-lab/lab08/geometry/audit.json) · [装配验证](../../workbenches/flex-lab/lab08/pack/assembly-verification.json) · [浏览器验证](../../workbenches/flex-lab/lab08/qa/browser.json) · [镜头测量](../../workbenches/flex-lab/lab08/review/plane-metrics.json) |
| R07/R08 同机位参考及验收视频 | [对照原图](media/Flex_R07_R08_Comparison.jpg) · [6 秒移动镜头](media/Flex_R08_Orbit.mp4) |

## 哪些资产改过

- 和 R07 逐文件比对，101 个 GLB 发生变化，28 个字节相同。41 个有几何修补，90 个有材质变化，二者重叠 30 个。目录覆盖模块/caddy、堆栈和侧板、HEPA/UV、真空、废弃物滑槽、甲板与扩展板、移液器、耗材、适配器、主机和独立房间部件。资产 ID 里的 R03/R04/R05 是原始身份，当前视觉版本是 R08。
- 资产清单中 24 项在六月的 `assets/models/` 下能找到同名 GLB，17 项能找到同名耗材 Blender 源文件。清单同时列出对应的旧路径和旧 Git blob。其余 105 项按名称没有直接对应，包含新增部件、拆件和组合场景；这 105 项不能直接当成 105 种新增硬件。
- 所有 129 个修订版文件都在这个 Git 分支中。独立 R08 工作台加载其中 128 项目录资产及整间实验室，六月主应用仍使用它自己的注册表。R08 的 Blender 场景包含当前装配的部件。目录中未装入的其他资产可单独打开 GLB；这个检查点没有 129 份独立手工 Blender 源文件。
- 如需编辑或重烘，运行 `python workbenches/flex-lab/build.py --authoring-inputs` 展开经哈希校验的 R07 输入、准备作者脚本使用的场景副本；可编辑的主场景保存在 `blender/`。单件几何和外观修订分别由 `lab08/geometry/fix.py`、`lab08/materials/surface.py` 负责。详细脚本见 [R08 原始说明](../../workbenches/flex-lab/lab08/README.md)。编辑后同时刷新导出的 GLB、索引、渲染和测量证据。

## 实现与验收基线

R08 使用 Three.js 0.187.0、WebGL 2 和 Blender 4.3.2 Cycles。4 盏顶灯和侧窗对应房间内实际位置。98 个固定表面接入间接光图，设备下使用独立接触遮蔽。房间、空机腔和机窗外各有一张 HDR。前窗使用透射和盒投影，密集枪头用有深度写入的塑料材质，枪头和部分孔板使用按真实内壁计算的局部遮蔽。

- 129 个 GLB 的 19,549 个节点和 10 个已有动画片段通过一致性校验。全库相同绕向的重复三角面为 528→0 对，扫描范围内的重合顶面为 147→0 组。13 个工程辅助面保留节点及原点，正常观察时隐藏，工程模式用轮廓显示。
- 920 个子装配位置和 186 个主机安装位置做过几何检查。13 组装配回归覆盖热循环仪占位、堆栈舱门/托盘、枪头架、负压附件、快照恢复等。浏览器断网实测了走动、装卸、重开配置、动作和导出。公开交付的 HTML 可逐字节还原 129 个 GLB。
- D1 闭门视图中，R08 枪头唇边与孔心亮度差中位数约 13/255，R07 约 15/255。B1 低角度经过 30 帧，973 个全程无遮挡的台面点上，大于 32/255 的亮度跳变由 40.1% 降至 0%。这些数值适用于记录的镜头及姿态。

## 已知问题与接手顺序

1. **先做主框架的单件迁移验证。** 建议从 B1 热振模块和一个适配器开始。在 [资产管线合约](../ASSET_PIPELINE_CONTRACT.md) 和 [锚点合约](../ASSET_ANCHOR_CONTRACT.md) 下核对 visualModelKey、官方定义版本、坐标轴、安装原点、操作面、可动节点和装配方向；再由 FLEX 设备包注册和生成锚点目录。B1 放下后适配器应随平台，移开后实体台面应完整。「同名」仅表示可优先比对。
2. **分清渲染版本与规则所有权。** 主应用用 Three.js 0.181.2；R08 的间接光和反射 shader 对 0.187.0 的分块有依赖。接入灯光前需决定并验证版本，按 [渲染器合约](../RENDERER_CONTRACT.md) 接入 `src/runtime/three/`。正式装配/占位由 `src/devices/flex/` 与 `src/kernel/` 管理，采用现有 `WorldState → RenderSnapshot`。R08 独立装配器、localStorage 快照和直接网格拾取属于审看工具。
3. **视觉问题先看机窗和堆栈。** 正面机窗反光仍偏灰，堆栈大侧板边缘偏硬。先固定对照图的相机和曝光，逐项比较前窗反射、边缘倒角和喷涂粗糙度；复验 D1 孔口仍可辨。环境探针记录空机腔，新装耗材的镜面反射为近似。外观尺寸与材质参数应区分官方锚点、参考图估计和实测值。
4. **保留几何与性能的验证范围。** 全库审计剩余 16 组间距 0.010–0.020 mm 的水平近面；对 8 项重点资产额外抽查了非水平面。两处支座连接面和 4 个 HEPA 销端在测试姿态中被实体遮住。新动作需检查打开、移走及全行程，尤其要看原先被遮挡的区域。现有证据覆盖功能和指定镜头；真实 Windows GPU 的首开时间、帧率和显存仍待测量。
