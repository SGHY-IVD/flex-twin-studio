# R09 模块表面与摄影参考

`surface.apply(doc, binary, asset_id)` 在全库材质处理之后运行，由资产 ID 与网格节点共同决定表面。28 个独立 GLB 使用这里的定向修订。材料、AO、法线和 UV 都在交付的每个 GLB 内；单独导入即可看到。装配、原节点、动画、锚点和所有三角形位置均沿用 R08。房间在装配时实例化这些组件。

[B1 实物、R08 与最终 R09 对照](review/B1-official-and-glb.jpg) · [HEPA、读板器、堆栈及真空泵对照](review/module-covers-and-pump.jpg) · [六组相机与来源哈希](review/capture-sources.json)

## 来源与复核范围

| 组件 | 观察与修订 | 参考 |
|---|---|---|
| 加热振荡器，左／右托架 | 裸机的端面与两根夹轨呈深色，外侧有独立银色连杆，长边壳体与托架的基材较亮。工作面在斜视图中呈深灰。产品图红灯对应有热量提示的状态，默认场景采用未加热时的浅色扩散窗。 | [产品画廊](https://opentrons.com/products/heater-shaker-module) · [安装实拍](https://insights.opentrons.com/hubfs/HeaterShaker-6-22--03.jpg) · [指示灯说明](https://docs.opentrons.com/flex/modules/heater-shaker/) |
| 加热振荡器的五个接触适配器 | 深孔、PCR、平底孔式使用各自的接触 AO。通用平板与 Type B 使用独立 GLB 的银色表面。深孔件另有一个覆盖 12 × 8 孔阵的加工曲面法线，区分凹座、孔缘、中心安装孔和侧爪。 | [适配器说明](https://docs.opentrons.com/heater-shaker/adapters/) · [深孔产品图](https://opentrons.com/products/deep-well-adapter) · [Type B 官方原图](https://github.com/Opentrons/opentrons/blob/c88bdbc483320989df7416ad430713a7cabfa7bc/shared-data/labware/images/opentrons_universal_flat_adapter_type_b.jpg) |
| 温控件及其四种适配器、振荡器校准头 | 区分侧边金属壳、深色散热端面、上端承载面和银色热块。温控适配器的匹配面使用铝加工面，保留原孔数与形态。校准头的边圈由原模型和厂家工具整体外观推定。 | [温控模块](https://opentrons.com/products/temperature-module-gen2) · [四种热块与校准件](https://docs.opentrons.com/temperature-module/product-specs/) |
| 磁力模块与热循环仪 | 磁座为银色下壳、深色上床与镍色磁环。热循环仪区分暗色前板、银侧壳、内部酒红接触面和其细银框。开合时部件和材质随原有热盖一起运动。 | [磁力模块](https://opentrons.com/products/opentrons-flex-magnetic-block-gen1) · [热循环仪开／闭视图](https://opentrons.com/products/thermocycler-module-1) |
| HEPA / UV 与读板器 | HEPA 顶部将服务盖与固定框处理为石墨色，银灰侧围、按钮和密封层分开着色。读板器独立盖的上盖、接缝和肩部具有各自的表面，读数腔的窗口、探测器边圈、下方照明结构都单独绑定。 | [HEPA / UV 多视角](https://opentrons.com/products/opentrons-flex-hepa-uv-module) · [读板器俯视与斜视](https://opentrons.com/products/opentrons-flex-absorbance-plate-reader-module-gen1) |
| 堆栈 | 银浅灰塔体、暗密封边与托盘区有不同的光泽；观察窗使用 glTF transmission 和 IOR。官方图窗内装有耗材，在该观察条件下不能定量测定透过率。 | [堆栈产品图](https://opentrons.com/products/opentrons-flex-stacker-1) |
| 真空模块、控制箱、套环与瓶架 | 照片中控制箱有深色盖、银色机身与金属接头。瓶架上部托板、下座和侧壁分别区分。两种修订各自的高、低套环统一于可见的浅壳与暗色密封圈。裸露管段、四种内部垫高件和取下的支撑网缺少可归属到具体规格的清晰彩色视角，沿用基础材质，具体反射率仍为估计。 | [整机、泵、歧管与瓶架的官方视角](https://opentrons.com/products/opentrons-flex-vacuum-module-gen1) |

`face_samples.json` 登记 13 个视角、31 个局部。每处都有厂家图地址、原图 SHA-256、分辨率、左上原点的像素坐标、9 × 9 RGB 中值、目标 GLB 线性颜色、金属度和粗糙度。厂家画廊多数为产品可视化；加热振荡器的安装参考为实验室实拍。图内反光、布光、曝光和背景没有标定，色值用于确认同一张图里的面间关系。观察窗透过率、材料粗糙度，以及照片中遮挡的下表面，均为目视拟合。

两个实际样例可复查这一点。裸机长壳在产品图中是 (194, 194, 194)，同一面在实验室实拍为 (107, 101, 95)。这两个像素共同支持中性银壳。读板器盖在斜视图为 (123, 124, 124)，在俯视图为 (45, 46, 46)；GLB 对该盖统一使用线性 (0.052861, 0.057805, 0.059511)，反光随视角与照明变化。

## 重建与拍摄

从本目录执行：

```sh
python bake_adapter.py
python audit_faces.py /tmp/flex-official-photos face_samples.json --download
python capture_faces.py ../../lab08/output/Flex_Lab_R08.html /tmp/flex-r08-shots
python capture_faces.py ../out/Flex_Lab_R09.html /tmp/flex-r09-shots --poses /tmp/flex-r08-shots/poses.json
python compare_faces.py /tmp/flex-official-photos /tmp/flex-r08-shots /tmp/flex-r09-shots /tmp/flex-module-review
python compare_faces.py /tmp/flex-official-photos /tmp/flex-r08-catalog /tmp/flex-r09-catalog /tmp/flex-handoff --catalog
```

构建 GLB 使用 Python 标准库。重烘焙 PNG 另需 NumPy、Pillow；照片采样及排版使用 Pillow；页面复拍使用 Playwright 与 Chromium。可用 `--r08-scene` 与 `--r09-scene` 给对照图加入同机位的 B1 在位截图。画廊照片只用于审阅图，运行时和三维包没有依赖；官网下载与重采样也不是正常构建过程的一部分。

三张 AO 来自旧模型的局部高度场，采样 16 个方位的阻挡角；水平空间、未遮挡面与底部使用相应的模型坐标。深孔接触区另使用独立的切线空间法线，按原模型的 9 mm 孔距和中心位置重建参考图可见的圆弧面。轴向和倒角用于展示与视觉匹配，不属于加工尺寸测量。
