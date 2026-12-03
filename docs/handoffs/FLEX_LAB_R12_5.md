# Flex Lab R12.5 硬件精修交接

在 `handoff/flex-lab-r12-4` 的 `550f86d2eab1` 上开发，分支为 `develop/flex-lab-r12-5-hardware-detail`。本轮采用用户提供的主机 AP203 工程装配和 19 张实拍，按主机、模块、可复用配件与装机场景逐项核对。发布包内 129 个模型，范围内 67 个条目，其中 50 个更新、17 个核对后沿用。其余 62 个与 R12.4 原文件逐字节一致。照片、可辨认序列号及完整 STEP 未嵌入交付物。

[同机位精修对照 PDF](media/r12-5/visual-review.pdf) · [67 项硬件清单与校验值](media/r12-5/hardware-audit.csv) · [版本验收数据](media/r12-5/verification.json) · [网格与材质制作标准](../FLEX_MESH_AND_FINISH_STANDARD.md)

## 看这一版

打开单文件 `Flex_Lab_R12.html` 可离线使用。初始为第一人称，按 F 配置甲板，按 Esc 回到环视。顶栏“涂装”提供实物银黑、墨蓝与石墨、暖砂与炭黑。选择“实物银黑”可随时还原，每次重新打开均从实物配色开始。选中资产可进入单件检视，或导出含贴图、原动作和适用涂装变体的 GLB。预渲染定帧显示实物配色。

| 部位 | 此次可见的改变 | 专项核对 |
| --- | --- | --- |
| 主机骨架与门窗 | 固定承力板与十根梁复用银色涂装，补后左把手短加强件，四脚依 STEP 重建台阶、锥肩和六角头 | [CAD 配准与分项尺寸](../../workbenches/flex-lab/lab12/refine125/chassis/README.md) |
| 主机后盖、挂座与工具 | 重绘电源摇臂和上方铭牌，去掉与连续钣金不符的双圆格栅。补挂座接点、导向销、对齐线与沉孔，96 道正牌改成黑底浅字 | [网格及工具配合](../../workbenches/flex-lab/lab12/refine125/host/README.md) |
| 温控、热振荡与 caddy | 双位七段显示窗、热表面标、托架型号与电源符号，裸机底部和 caddy 底部单独制作；导热铝块加工面独立 | [实拍与运动回归](../../workbenches/flex-lab/lab12/refine125/thermal/README.md) |
| 热循环仪与磁力块 | 两侧共 240 个真实方孔，盖板、固定护罩、销和风道依运动分件。96 枚磁环区分顶、壁与孔内反光 | [盖行程与环形面](../../workbenches/flex-lab/lab12/refine125/thermocycler/README.md) |
| Stacker、甲板与废料槽 | 修正透明被动角夹、蓝色弹性角夹与紧固件，统一装机和离机托盘；供电 Hub、排废内壁与黑色侧扣重新分材质 | [端口、开口与甲板](../../workbenches/flex-lab/lab12/refine125/stacker/README.md) |
| 读板器、HEPA/UV、真空 | 修正独立读板灯盖配色和标记、HEPA 顶盖与前按钮，给两版真空底座及离台控制盒建立真实接头内腔 | [识别依据、版本差异](../../workbenches/flex-lab/lab12/refine125/auxiliary/README.md) |

## 材质与动作

主机、模块和基础甲板上已确认的漆面从同一表面目录取值。32 个 GLB 含可换色面，两种创意配色共用原网格。额外纹理按 16 mm 尺度取样，纹理、锚点、动作数据和本地光照探针独立。玻璃、橡胶、发光件、印字和接插件保持各自的材质。官方称基础甲板为机加工铝，这里统一的是可见表面的外观，漆面参数为项目的拟合值。[Flex 机器人部件](https://docs.opentrons.com/flex/system-description/robot/)

底架安装复核覆盖 51 种组合，包含 8 处原有螺钉贴合，额外相交为零。范围内 4,916 个原锚点的世界矩阵通过校验。全包通过 Khronos glTF 校验与 Three.js 关键帧采样，共 48 条动画、64 项动作契约。校验器仍提示部分几何需由渲染器生成切线空间。全包离线还原的 129 个 GLB 均与独立文件逐字节相同。

## 仍需实物裁决

| 优先级 | 怎样拍 | 可解决的问题 |
| --- | --- | --- |
| 高 | 拆下相邻两块可换甲板，垂直俯拍及沿梁斜拍，带到 A1 盖、机身侧边和梁背安装块 | 承力架与外壳的位置关系、26 个背面安装块的实际颜色 |
| 高 | 闭门正面与正侧面，平行机身、尺与玻璃边同平面。拍到完整金属门框、玻璃搭边和铰轴 | 壳体与 CAD 同宽 870 mm；按甲板配准后模型侧移约 8.3 mm。前窗 STEP 板料宽 778 mm、模型可见宽 755 mm，需要确认黑框覆盖量 |
| 高 | 固定后侧约 30° 机位，拍热循环仪闭、半开、全开；热振锁爪同机位全开、全闭 | 区分热盖与固定护罩边界，校正驱动件与锁爪的实际行程、间隙 |
| 中 | 温控上部黑色件拆下前后，斜光拍热接触面；空磁力块俯拍后再低角度拍前排磁环 | 确认热接触面的原色与边界，校正磁环侧壁光泽 |
| 中 | 带短尺从下方拍主机后盖两个接线井；Stacker 配套电源拍完整端口面，托盘拍底面；真空短、高框带版本标识侧拍 | 井深 34 mm 是视觉拟合；不同供电件的接口面、真空围框的高度基准仍需核对 |
| 中 | 读板器灯盖底面、检测座触点、HEPA 按钮与固定耳、抓手夹垫内侧；有条件时灰卡与银黑喷漆面同框 | 改进局部反射、贴图与少量凹槽。通用铭牌可补拍版式，序列号可遮挡 |

实拍 18 的 D1 可移动垃圾桶在 R12.4 目录中没有独立网格。若下轮补这个耐用配件，最有价值的是它离机的侧面、底面和装入 D1 后的固定方式。

## 复现

使用 Python、Node 和 R12 的项目依赖。已有 R12.4 完整构建时可直接增量生成，省略 `--base` 则从已跟踪源码重建整个基线。常规构建使用已导出的工程局部数据与通用图集。重新从原 STEP 测量才需要 OpenCascade。

```sh
python -m pip install -r workbenches/flex-lab/lab12/pages/requirements.txt
python workbenches/flex-lab/lab12/refine125/build.py --base .tmp/r124 --out .tmp/r125
python workbenches/flex-lab/lab12/refine125/qa/verify_surfaces.py .tmp/r124 .tmp/r125
python workbenches/flex-lab/lab12/refine125/qa/verify_picker.py .tmp/r125/Flex_Lab_R12.html --chromium /path/to/chromium
```

输出包括单文件工作台、按需加载版、129 个可独立读取的 GLB、HDR、清单及打包校验结果。若本地调试按需版，在 .tmp/r125 目录启动 HTTP 服务，打开 `Flex_Lab_R12_Stream.html`。
