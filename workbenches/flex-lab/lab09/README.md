# Flex Lab R09 · 材质与现场交互

本阶段从 `handoff/flex-lab-r08` 的 `9602641b354c4634766c5544b91238dc9e6afbb2` 构建。工作台和可导入的资产包分别交付。目录含 128 项独立资产，另有 1 项整室装配快照。相同产品的左右配置、不同年代导出件和布景各占一个资产 ID。

## 打开和操作

解压离线工作台，直接用开启 WebGL 2 的桌面浏览器打开 `Flex_Lab_R09.html`。在环视页面可以装卸模块、检查材质、播放动作和导出选中资产。单件检视的「实物比色光」提供中性白光，便于核对分色。房间视图保留实际场景的灯光。

点击「第一人称」，移动鼠标转头，WASD 行走。左键选中准星所指零件，绿色角框确认选中；E 开门或操作带有动作的模块；L 开关机舱顶部两侧的白灯；Esc 回到环视。漫游时右侧资产目录自动收起。触屏使用画面中的方向与动作控件。

## 外观及复用

| 内容 | 编辑与装配约定 |
| --- | --- |
| 每件可复用资产 | 在 `models/<原资产 ID>.glb` 内保存低模、局部材质、纹理及已有的可动层级。独立导入无需另找纹理文件。资产包根部的 `assets-r09.json` 记录大小、三角面数和 SHA-256；`catalog.json` 记录逐件判断与依据。 |
| 微表面与分件 | `finishes/` 保存可重复生成的高分辨率高度场与低分辨率法线、粗糙度烘焙。枪头盒的窄缝和局部接触感使用贴图；近看会影响轮廓的凸唇、孔缘、灯罩和端缘使用实体几何。枪头盒源标签及模块专用烘焙输入分别保存在 `tipracks/`、`modules/`。 |
| 可动模块与照明 | 孔内凹陷、自身表面微遮蔽和接缝属于各零件自己的 UV。开门、部件播放、装卸及灯光状态变化时，工作台更新相应实时阴影。固定房间面保留原来的间接光；地板旧贴图中转凳的脚轮印已局部清除。主机灯的发光材质可随 GLB 导出，Three.js 工作台按灯体描述创建和控制面光。 |
| 参考与认定 | `catalog/` 区分具体产品、产品家族、线图、无同版资料以及通用布景。`tipracks/review`、`modules`、`chamber`、`reference` 下保存专项取样、相机或对照。商品图片是视觉参考，未经标准照明或色卡校准。 |
| 与主项目的边界 | 构建先验证 R08 源文件哈希，再将工作台代码复制到临时输出目录。构建逐件比较节点变换、语义信息、锚点及动画结构。上层应用继续按原有注册、装配与状态接口工作。 |

## 从仓库重建

建议 Python 3.11+、NumPy、Pillow、Node.js 与 npm。以下命令从仓库根目录执行。输出默认在 `workbenches/flex-lab/lab09/out/`。

```sh
python -m pip install numpy pillow
python workbenches/flex-lab/lab09/build.py --archives
```

仅生成独立资产和两份清单可传 `--models-only`。完整构建使用工作台原有 npm 锁文件。首次构建需要能获取锁定的依赖。交付的网页解压后离线运行。打包校验从页面反解全部 129 个 GLB，与同次构建的独立导出逐字节比较，同时核验 128 项目录及环境贴图。

```sh
cd workbenches/flex-lab
python lab09/chamber/verify.py lab09/out/models
python lab09/out/stage/lab08/pack/verify.py --fragment lab09/out/Flex_Lab_R09.html --report lab09/out/pack-verification.json --models lab09/out/models
python lab09/out/stage/lab08/qa/browser.py lab09/out/Flex_Lab_R09.html
```

浏览器回归另需 Python Playwright 和可运行 WebGL 2 的 Chromium，可通过 `CHROMIUM` 选择浏览器。逐资产图册的生成命令见 `catalog/README.md`，现场操作回归见 `immersive/README.md`。孔板官方机位拟合另需 SciPy。相同光照、镜头及资产哈希是复用截图的条件。

## 当前精度边界

两件历史短/长负压垫片缺少同版官方外观资料。部分移液器主体沿用原工程近似外壳；资料不足的遮挡面只记录可见依据。裸机灯带的槽宽、罩厚和光强均为视觉拟合。透明件依赖查看器的透射渲染，比较时应同时看白底产品照和装入机舱后的结果。
