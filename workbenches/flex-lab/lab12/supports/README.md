# Flex 支脚、台面和 Stacker 安装高度

主机增加四只带短金属颈的深灰橡胶脚，壳底抬高 14 mm。Stacker 的塔体和轨道随甲板升高，原有四个脚垫向下延伸到台面。台面真空泵和废液瓶底座保持原有承托高度。

## 比例与证据

| 参考 | 可辨认的细节 | 采用方式 |
| --- | --- | --- |
| [Opentrons 正面产品图](https://cdn11.bigcommerce.com/s-zmwgbev7rb/products/424/images/946/Flex-5__02767.1729268555.1280.1280__57993.1756994502.1280.1280.png?c=1) 与 [设备尺寸图](https://docs.opentrons.com/flex/images/flex-dimensions.png) | 正视图的暗色机身宽约 904 px。两脚位于圆角内侧，各约 31 px 宽。壳下缘近 y=1053 px，脚底在 y=1068 px 附近。 | 以标示的 87 cm 机宽估算，脚宽约 30 mm；壳底离台面的设计值取 14 mm。图像不提供装配公差。 |
| [厂家前侧视图](https://cdn11.bigcommerce.com/s-zmwgbev7rb/products/424/images/945/Flex-6__84033.1731508304.1280.1280__37710.1756994502.1280.1280.png?c=1) 与 [厂家后侧视图](https://cdn11.bigcommerce.com/s-zmwgbev7rb/products/424/images/944/Flex-4__92221.1729268554.1280.1280__97372.1756994502.1280.1280.png?c=1) | 两个视角合起来能看到前后端矮黑脚与其上窄颈。 | 脚垫外径 30.3 mm、高约 10.5 mm，底面实心、外缘略收。短颈和前后方向退距按视图估计。 |
| [UTEP 实验室现场照片](https://www.utep.edu/engineering/destination/_Files/images/opentrons-flex.jpg) | 黑色台面上的壳底保留一条窄缝；壳底与脚的对比受灯光和机位影响，脚体被阴影遮挡。 | 复核整体离台面的视觉比例。正面脚体尺寸来自上方厂家多视图。 |
| [Stacker 部件图](https://docs.opentrons.com/stacker-manual/images/parts-map4.png)、[产品视图](https://docs.opentrons.com/flex/images/stacker-module.png) 及 [安装图](https://docs.opentrons.com/stacker/installation/) | 厂家标出了塔底深色支脚。轨道从侧窗穿过，落到专用甲板板件的定位销上。 | 保留 R11 的四处脚垫布置，加短调平段并统一为深灰脚垫；数量和具体调平段尺寸沿用项目设计。轨道、塔、滑台和安装板维持原相对位置。 |

## 坐标与复用

glTF 以米为单位，竖直轴为 +Y。以下数字换算为毫米。GLB 原点沿用甲板坐标系。

| 对象 | R11 | R12 |
| --- | ---: | ---: |
| 房间树脂台面顶面，世界 Y | 900 | 900 |
| 房间甲板原点，世界 Y | 1039 | 1053 |
| 主机壳底，世界 Y | 900 | 914 |
| 主机和 Stacker 脚底，装配局部 Y | Stacker −139 | −153 |
| 主机和 Stacker 脚底，房间世界 Y | Stacker 900 | 900 |

主机四脚中心在局部 X 的 −127、+594 mm 和局部 Z 的 +35、−550 mm 交点。对四个位置向上求壳体三角面的交点，底面均为 −139.00003 mm，短颈和底板有约 0.6 mm 的相交余量。四脚共用同一 GLB mesh。前方为本地 +Z。

房间仅在 `FLEX_BENCH_INSTALLATION` 施加一次 +14 mm。内置工具、灯座、活动门、所有甲板槽位，以及经装配 API 动态装上的部件和辅助件都从 `FLEX_LAB_DEVICE` 继承。独立机身和原始机架保留其甲板原点，通过加在局部负 Y 的脚建立支撑面。真空模块的泵及废液瓶底座位于实验台上，其两个机型版本的四个挂接端口改为 −153 mm。瓶体仍由瓶座承托。既有工程中的房间前向检修偏移 85 mm 继续沿用。

`contact.png` 为依据实际 R12 机壳、四块侧盖和四脚重新投射的 240 × 206 台面间接遮蔽图。每个纹素采样 96 条半球光线；着色器随装配根更新局部变换，接收面高度由 `contact.json` 指定。可用下列命令复算贴图。

```sh
blender -b --python-exit-code 1 -P workbenches/flex-lab/lab12/supports/bake_contact.py -- \
  /path/to/R12/models/R03/robot/flex_robot_base_deck_rim_r02.glb /path/to/bake-output
```

## 验收

`verify.mjs` 使用发布工作台同一版 Three.js、GLTFLoader 和装配 API，分别检验独立机身、机架与房间四脚。对 D3、C3、B3、A3 各执行一次直接挂 Stacker、一次先挂板再挂 Stacker，检查板与轨道的甲板基准重合、脚底与树脂台面同高且完全落在台面投影内。脚本亦覆盖四处 staging 板、两版真空泵和瓶座。断言容差为 3 µm，反映场景计算精度。

```sh
node workbenches/flex-lab/lab12/supports/verify.mjs /path/to/R12/stage/lab08 /path/to/R12/models
```
