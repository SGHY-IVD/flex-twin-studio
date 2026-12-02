# R10 独立 GLB 动作验收

在本目录安装锁定的 Node 依赖。Python 贴图检查另需 Pillow。完整验收读取发布目录里的独立 GLB，并把报告写入指定目录。最后可以传入一个或多个精确资产 ID 做局部复查。

```sh
npm ci --ignore-scripts
node audit.mjs ../out/models /tmp/flex-motion/report.json
python textures.py ../out/models /tmp/flex-motion/report.json /tmp/flex-motion/textures.json
```

报告包含原文件 SHA-256、Khronos glTF Validator 的错误数、警告数和当前验证器不支持检查的扩展。所有纹理和二进制网格必须嵌入 GLB。审查动画时使用 Three.js 原生 GLTFLoader 和 AnimationMixer。数值阶段不采样贴图像素。独立的 textures.py 逐个解码所有唯一嵌入贴图，复核声明的 MIME 和尺寸。WebGL 实拍另经浏览器解码被拍资产的原始贴图。

- 独立动作声明从活动场景的 `extras.fdt_module_motion` 读取。组合资产还读取实例节点上的声明，按实例子树核对目标和 clip 通道。
- 原生 clip 按一次播放并保持最后一帧。报告给出归一化 0%、25%、50%、75%、100% 姿态、受影响的非零尺寸网格数和米制世界包围盒。另采样所有作者关键帧，用于区分单程运动、运动后归位和静止。矩阵差同时包含旋转和缩放，只表示变化量。
- 成对的开闭、取放动作检查公共通道的双向衔接。收起到零尺寸的枪头允许在两个隐藏端点之间调整待机位置，报告单独计数。四元数的正负写法等价。
- 状态机枚举从初态可达的组合，检查动作前置条件和效果使用的字段。状态开关和零件显隐绑定分别检查，外部搬运验证本体与载物 GLB 间的基准点。现场拾取、装配冲突、灯光联锁及搬运轨迹属于宿主工作台验收。
- 数值报告的 `affectedMeshes` 是受动画影响的几何数量。屏幕遮挡和纹理表现需要实际照片判断。

## 双机位 WebGL 实拍

安装 Python 的 Pillow 和 Playwright 并准备 Chromium。已安装浏览器可以通过环境变量 `CHROMIUM` 指定；否则使用 Playwright 配套浏览器。本地路由提供 Three.js、QA 脚本及原始模型，采图时禁用外网。下面两条命令在同一份报告上分别拍摄单程开盖与往返摇床。

```sh
python -m pip install Pillow playwright
python -m playwright install chromium
python preview.py ../out/models /tmp/flex-motion/report.json /tmp/flex-motion/views \
  --shot R03/modules/flex_thermocycler_module_v2=R10_TC_Lid_Open \
  --shot R03/modules/flex_heater_shaker_module_v1_left=R10_HS_Orbit --strict-visible
```

每条动作输出两机位 PNG、拼图 `poses.jpg` 和记录相机坐标的 `preview.json`。实拍前核对 GLB 摘要。两机位固定照明、色调映射与曝光，同一行所有阶段共用同一相机。单程默认拍 0%、50%、100%，往返额外拍 25%、75% 及数值采样的峰值。默认以整个资产取景；`--focus target` 以活动部件取景。对位于器件下方的透明耗材可配合 `--angle lower --background dark` 露出底部轮廓，环境照明与曝光不变。每个机位均记录相对起点、任一 RGB 通道变化超过 8/255 的像素数。可见性验收要求至少一个阶段在一个机位达到两个变化像素，仍需用拼图确认动作方向和接触位置。

参考 [glTF 2.0 规范](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#animations)、[Khronos glTF Validator](https://github.com/KhronosGroup/glTF-Validator)。

## 离线工作台与按需交付

在 `workbenches/flex-lab` 运行。工作台动作回归使用真实 Chromium 用户操作和已经安装的独立资产。更换封面后可使用相同入口复验。

```sh
python lab10/qa/workbench.py lab10/out/Flex_Lab_R10.html /tmp/flex-motion/offline-workbench.json
python lab10/qa/streaming.py lab10/out --report /tmp/flex-motion/streaming.json
node lab10/qa/verify_mounts.mjs lab10/out/stage/lab08 lab10/out/models
node lab10/qa/interrupted-transfer.mjs lab10/out/stage/lab08
```

最后一项验证在载具中途被移除或目标位被占用时，会回滚原来的坐标和状态。重试在终点只提交一次。

离线操作记录见 `workbench-report.json`。按需加载记录见 `../review/streaming.json`，含初始场景实际请求的模型、目录点选与单件检视的请求差异。两份报告分别记录被测 HTML 的 SHA-256，可以和 `../review/release.json` 中交付文件的摘要核对。
