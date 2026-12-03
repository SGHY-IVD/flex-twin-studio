# Flex 网格与材质制作标准

本约定用于 Blender 源资产、可交换 GLB 和实时工作台。原有的设备坐标、锚点、动作契约与九类资产模板继续生效。R12.5 在它们上面增加了表面绑定和涂装变体。已有单件可以逐件迁移。新制资产可直接使用同一套约定。[坐标约定](COORDINATE_AND_ASSET_CONVENTIONS.md) · [锚点契约](ASSET_ANCHOR_CONTRACT.md) · [源资产与导出](ASSET_AUTHORING_AND_VALIDATION.md) · [材质契约](MATERIAL_SYSTEM_CONTRACT.md)

## 四个接口

| 数据 | 存放方式 | 用甲板或模块举例 |
| --- | --- | --- |
| 安装与工作坐标 | 原有锚点节点、来源及相对变换 | 安装面与孔中心沿用机械定义。设备侧用毫米核对，GLB 几何以米写入 |
| 机械动作 | 原有运动根、枢轴、动画轨道与前置状态 | 热盖、把手和随盖移动的铭牌在同一运动分支。固定散热罩挂在壳体 |
| 这块面属于哪个部件 | glTF 图元的 `extras.fdt_material_slot`，取既有资产模板中的 `MAT_*` 槽 | 普通甲板用 `MAT_FIXTURE_DECK_TILE`，caddy 上框用 `MAT_MODULE_DECK_INTERFACE` |
| 这块面用什么表面 | glTF 材质的 `extras.fdt_material_token`，在材质目录中查找 | 甲板和 caddy 的槽不同，均可绑定 `flex.paint.silver`。触点、密封、灯窗和印刷有独立标识 |

网格节点、可拾取的功能区域和表面绑定可以分别演进。一个外壳网格可有多个表面图元。新建开孔或增加丝印后，原有锚点、动作标识和枢轴仍可供旧项目调用。[资产模板与语义槽](../assets/material-archetypes/flex-material-archetypes.json)

## 网格与批次

- 从机身装配原点和一个已知尺寸注册参考资料，分别记录外轮廓、可视边界、安装面和接触面。带搭边的门窗须分开记板料外形与可见尺寸。来源附零件号、照片序号或官方文档，并标明实测、工程值或照片估计。
- 零件以能否独立运动或更换来分组。底座、滑台、锁爪、热盖和固定罩分开建。新增螺钉或印字跟随其承载零件。图集中相同的零件可以复用几何和纹理，运动实例保有各自的节点与状态。
- 会露出背景、改变侧影或产生遮挡的通孔、接缝、沉孔、插口和倒角使用网格。微细喷砂纹、平面丝印和表面图文使用纹理。每个实体孔检查口沿、内壁和孔底或穿透出口，正面和掠射角都应读得清。装机大视图以外，再用零件近景决定细节密度。
- 图面相交、纸片重叠与透明排序在操作状态下检查。打开热盖、移出托盘、拆掉可换甲板后的可见面和间隙都属于验收范围。照片中缺少某个角度时，记录待拍面及其影响。

## 实物材料与创意换色

R12.5 的两种漆面共用一张平铺尺度为 16 mm 的细纹粗糙度纹理。色值用 sRGB 编录，导出时转线性；粗糙度和金属度贴图按数据读取。目录值为照片和工作台同光比较后的外观估计，随附纹理会轻微调制粗糙度。显示窗、铭牌、灯环、裸铝导热面及金属触点保留原有光学或状态参数。[表面目录](../assets/material-archetypes/flex-surface-catalog.json)

| 默认涂层 | sRGB | 金属度因子 | 粗糙度因子 | 共用表层 |
| --- | --- | --- | --- | --- |
| 银色细纹喷漆 | `#C0C2C2` | 0.32 | 0.49 | clearcoat 0.075，表层粗糙度 0.50 |
| 黑色细纹喷漆 | `#343638` | 0.12 | 0.52 | 同上 |

在外壳的铭牌上换字，应编辑铭牌的图集。在设备上更换涂装，应编辑配色表中两个漆面标识的颜色。需要调整实物漆面本身时，在表面目录改一次并重新构建，甲板、主机和已绑定的模块一起更新。铭牌或显示内容不可烘进可换色的漆面底色。COAT 的局部 AO、环境反射和相邻零件颜色会自然造成明暗差异。[配色表](../assets/material-archetypes/flex-paint-palettes.json)

GLB 原生默认材质为实物银黑。另两套预设通过 `KHR_materials_variants` 在同一图元上绑定替代材质，共享顶点、索引和纹理。工作台使用相同的配色表，仅对标记为设备喷漆的材质应用颜色；新载入的模块与已打开的整机使用相同预设。“实物银黑”恢复默认参数。源 GLB 的安装、动作、灯态和导出均可独立使用。[glTF 材质变体规范](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_materials_variants/README.md)

## 后续接入耗材

以枪头盒为例，沿用 `tiprack` 模板的盒体、上板、标签、枪头、滤芯和孔位槽。为透明或半透明聚合物另建表面标识，记录壁厚、透光、粗糙度和实物依据，使用单件与满盒两种视图校准。透明 PP、蓝色容量标识、液面和滤芯均在设备涂装的作用范围之外。需要耗材主题时可在同一目录增加明确的目标标识。此次发布没有重写这些耗材。

## 制作与验收

1. 在对应模板中选槽，把固定件、动作件和锚点放回各自原点。给可着色面绑定已登记的表面标识，并给功能表面单独分材质。
2. 导出实物默认 GLB，再从同一网格生成颜色变体。比较所有旧锚点的世界矩阵、动作的完整父链和关键帧数值。核对变体共用 UV、图像、索引、金属度、粗糙度和清漆。
3. 用同相机、同曝光、同 HDR 的前后图比较色阶与表面，再进真实工作台测试整机、单件、安装后和恢复配色。Khronos 校验、回归脚本与物理安装检查随版本记录。[材质与变体回归](../workbenches/flex-lab/lab12/refine125/qa/verify_surfaces.py) · [工作台换色回归](../workbenches/flex-lab/lab12/refine125/qa/verify_picker.py)

## 借鉴的制作实践

Epic 的椅子实例示例用同一父材质派生多种外观，并由作者明确哪些参数可覆盖。这里把涂装颜色开放给预设，把漆面粗糙度、颗粒尺度和铭牌留在制作数据中。[Unreal Engine 材质实例](https://dev.epicgames.com/documentation/en-us/unreal-engine/instanced-materials-in-unreal-engine)

OpenUSD 的 UsdShade 支持在单个 prim 或集合上绑定材质。这里用已有的部件槽识别面，再让不同资产的槽共享同一个表面标识。Khronos 的 glTF 变体负责把预设带进可交付模型。这条路径直接使用现有 GLB 工作台。[OpenUSD 材质绑定](https://openusd.org/release/api/class_usd_shade_material_binding_a_p_i.html) · [Khronos glTF](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_materials_variants/README.md)
