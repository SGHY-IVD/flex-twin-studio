# 热循环仪、磁力块与热循环仪校准块

[两版本同机位细节对照](comparison.webp)来自 Chromium 对实际发布 GLB 的渲染。上盖喷涂、磁环反光和小字使用同一套工作台环境光。实拍 06–09 用于对照热循环仪离机状态，11、19 用于对照装机开盖状态和磁力块。

| 资产 | 现场或官方证据 | R12.5 模型处理 |
| --- | --- | --- |
| 热循环仪 GEN2 与 Flex caddy | 08 的侧视照片能数出 15 列、8 排方孔，能分辨银色侧壳、黑色进气面及内侧暗腔。07 拍到排气口、黑色后面板和两颗圆头紧固件。 | 依据侧壳照片比例修正两侧开口，同时重排外壳平面上的三角形。黑色格栅有孔壁、倒角和退后 3.62 mm 的遮光底。风道采用哑黑材质。两颗深色螺钉具有独立的帽缘和中心凹陷。caddy 把手、立柱和甲板安装孔采用原有几何。 |
| 活动盖、后护罩、按钮 | 06、09 能辨出银色活动盖两侧的退让边、居中压紧滑块、黑色后护罩的银色窄边和夹点标记。11、19 的开盖照片能看到护罩朝向热块的银色面，以及红色压紧面两侧的银色销头。[厂家结构图](https://docs.opentrons.com/thermocycler-manual/specifications/)和[白皮书第 2 页](https://insights.opentrons.com/hubfs/Products/Modules/Thermocycler%20GEN2%20White%20Paper.pdf#page=2)区分压紧机构、活动热盖、进排风口和控制件。 | 将盖面、两侧裙边、上方压紧滑块接入机身银漆。开出后部 U 形退让槽，黑色带银边的后护罩固定到机身，槽边随盖转动。根据 09 的投影关系把压紧滑块向前移 11 mm。为两个原有活动销补上可见金属头，按键增加窄环形光导。两个警示图形分别位于护罩和前方下沉台面。 |
| 磁力块 GEN1 | [厂家产品图](https://docs.opentrons.com/flex/images/magnetic-block.png)显示暖灰色磁环、黑色台面、银色基座，以及产品名左侧的小标。11、19 给出装机环境中的实际反光。[Flex 手册](https://docs.opentrons.com/flex/modules/magnetic-block/)确认 96 枚 N52 环形磁体固定在无源弹簧床上。 | 原来的 96 个实例继续共享一个环形网格。用三段粗糙度区分磁环外壁、顶面和内孔，沿用原加工法线。在已有 `Magnetic Block` 丝印旁补上图标。基座、限位角、床面接缝与标签各自保持独立，受压时仅活动床和磁环移动。 |
| 热循环仪校准块 | [官方校准件图](https://docs.opentrons.com/flex/images/calibration-adapter-thermocycler.png)可辨双行名称、图标、方形探针落位和两处定位孔。[校准说明](https://docs.opentrons.com/flex/modules/calibration/)给出了校准件在模块上的实际安装方式。 | 以同种铝材填平旧字面，将 `THERMOCYCLER / CAL` 更新为 `Thermocycler Module`、`Calibration Adapter` 两行和厂标。保留原金属探针承接面、两个小孔和六个探针目标。 |

## 尺寸、材质与机构验收

- 热循环仪去除 caddy 后的闭合外包络为长 244.95、宽 172.00、高 170.35 mm，开盖高度为 310.10 mm，与 [Flex 设备规格](https://docs.opentrons.com/flex/modules/thermocycler/#thermocycler-specifications)相符。单独模块安装在 B1，占用 A1，安装时还需移除 A1 扩展盖板。[安装图解](https://docs.opentrons.com/thermocycler/installation-flex/)
- 对两侧每个孔从外侧发射一条穿孔射线和一条格筋射线。240 个孔均能看到暗腔，240 条格筋射线均击中实体。R12.4 为避让主机后横梁设置的风管末段低位保持原始位置及法线字节。
- `HEATED_LID_HINGE` 开到 −90°。开盖前，密封面及两个销先收回 1.4 mm。升板拨指随 `PLATE_LIFT_MECHANISM` 抬升 3.5 mm 后复位。对固定后罩与活动盖网格从 0° 到 −110° 每一度核验一次，同时覆盖红色压紧面和两个销的收回、伸出端点，共 2,664 组网格相交检查，接触数为零。后罩固定、两侧盖翼绕轴运动的分件关系来自闭合与全开照片对照，仍需半开状态侧拍核实。1.4 mm、3.5 mm 及升板时短时后仰角沿用项目展示行程。[动作与固件依据](../../../lab10/modules/README.md)
- 磁力块外包络为 136 × 94 × 45 mm。外部载荷使活动床下压 0.5 mm 后回位，行程沿用项目展示值。校准块六个探针目标、六个孔位锚点，以及三件资产原有的 385 个节点变换均已核对。
- 喷漆零件调用公共黑、银涂装。单列材质涵盖 `R125_TC_INTAKE_GRAPHITE`、`R125_TC_EXHAUST_MATTE`、`R125_TC_BUTTON_LIGHT_GUIDE`、`R125_TC_DARK_FASTENER`、`R125_TC_SEAL_PIN_STEEL` 和 `R125_MAGNET_FINISHED_RING`。红色压紧面、热块、手柄、校准探针承接面和铭文各自使用专用材质。粗糙度、残留暗部和推定的小圆角均为视觉近似。

## 还缺的实物角度

1. **热循环仪后铰链**。固定机位从后侧约 30° 与机身等高拍摄闭合、半开、全开，再从开盖正面近拍银色挡面、两个销及两张警示标。最好同框放毫米尺。可据此复核罩体厚度、盖槽圆角、标贴位置以及固定和随动边界。
2. **磁力块与校准块**。在中性漫射光下俯拍空磁力块，再用一次低角度侧光拍前排磁环。校准块补拍正上方及探针方孔旁的两处小孔，可校准表面粗糙度、印字尺寸和小孔边缘。
3. **热循环仪离机背面**。正对出风口上缘拍两颗紧固件，再拍可见识别铭牌。现有照片足以定位两个螺钉，驱动槽型、风道深处细节和铭牌版式仍待确认。

## 复现

在仓库根目录中运行以下命令。模型加工使用 NumPy、SciPy 和 Pillow。碰撞及射线校验另需 VTK。

```sh
python workbenches/flex-lab/lab12/refine125/thermocycler/verify.py \
  .tmp/r124/models .tmp/r125/models --mounts .tmp/r125/stage/lab08/assembly/mounts.json
```

`surface.py` 从随源码提供的 `prints.png` 读取贴图。若需要修改图形，可使用 Pillow、Inkscape 和 Liberation Sans 运行 `artwork.py` 重烘图集。图标来自 [Opentrons 文档的官方矢量标志](https://docs.opentrons.com/images/opentrons-droplet-white.svg)。热循环仪警示图依 09 的实拍重绘。两处安装面和小图标的实际比例可继续用实测照片校准。
