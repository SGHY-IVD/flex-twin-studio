# Flex 普通甲板与 A1 扩展盖板

本次登记第 1 列长甲板、第 2 列短甲板、第 3 列长甲板和可拆 A1 扩展盖板。四件均已从可编辑原件生成两档 GLB 并通过装配校验。本次交付的八个 GLB 已按用户确认登记为 R1 阶段基线。后续阶段状态以 stage-assets.json 为准。主机作为装配参照，整体打磨待定。阶段清单在上一级的 stage-assets.json。

| 原件 | 使用范围与坐标基准 | 装配尺寸（mm） |
|---|---|---|
| Flex_Wide_Tile_Col1 | 第 1 列四行，左侧外翼，所在 cutout 局部原点 | 长 247，安装孔距 237.5，板厚 6 |
| Flex_Short_Tile_Col2 | 第 2 列四行，所在 cutout 局部原点 | 长 162，安装孔距 153，板厚 6 |
| Flex_Wide_Tile_Col3 | 第 3 列四行，右侧外翼，所在 cutout 局部原点 | 长 247，安装孔距 237.5，板厚 6 |
| Flex_A1_Expansion_Cover | 主机 FLEX_BODY_MESH 局部坐标，热循环配置可整组取下 | 长 247，宽 78.5，厚 1，孔距 237.5 |

长板长度与名义板厚采用实测反馈。短板长沿用已装配模型。盖板宽度取实物估计 78–79 mm 的中值。甲板安装孔位取已配准的 STEP 接收孔。耗材操作区与槽位放置取项目内 Opentrons Flex deck v5 定义。普通板蓝色限位件均朝耗材区域的左后角。6 mm 指板料厚度，底面局部凸台另计。

## 编辑和导出

每件有一份 Blender 原件，位于 Blender 目录。三列普通板都链接同目录下的 Flex_Deck_Finishes.blend，公共喷漆、拉丝嵌件和限位塑料可在此修改。A1 的黑漆颗粒与文字随其原件打包。甲板和盖板每次导出时都重新引用 caddies/Flex_Deck_Socket_Head.glb。标准螺丝的尺寸源是 caddies/deck_mount.py。三列可选漆色来自项目材质目录中的 flex-paint-palettes.json。

在本目录运行，使用 Blender 4.3、Python 3、NumPy、SciPy 和 Pillow。

```bash
python Sources/release.py
python Sources/review.py Flex_Deck_Assets_Compare.html
```

GLB 目录包含独立、内嵌贴图的八个产物。LOD0 保留现有近景细节。LOD1 对安装螺丝和限位组件减面，并缩小普通甲板的细颗粒与拉丝贴图。两个档位共享板身、U 形槽、嵌件、外轮廓和操作锚点。A1 两颗螺丝使用同一份网格实例。

旧装配检视路径由统一构建发布 LOD0。应用中的三个既有模型 URI 由同一入口从 LOD1 生成，历史原点补偿随子树整体应用。场景可按需引用所选档位。

## 校验记录

QA/release.json 按资产列出原件、产物路径、SHA-256、三角面、绘制图元实例数和实际字节数。placements 比较两档在 12 个槽位的五个操作区锚点与官方定义。mounts 测量两端孔心、横梁截面搭接、承托间隙和板面高度。构建还检查左右螺丝的杆端与六角孔底、蓝色限位朝向、两档固定轮廓及 A1 孔轴。QA/migration.json 记录了旧版与新 LOD0 的迁移比较。

主机 0.8 mm 外缘和接收孔的阶段复核分别见 bare_host/QA/deck-perimeter.json 与 receiver-pattern.json。主机是否完成外观打磨单独登记。

当前甲板、A1 盖板与两款模块的装配验收从仓库根目录运行 `npm run assets:verify:stage`。该命令同时检查正式输出、应用入口和已登记的坐标。见 [阶段验收](../acceptance/README.md)。
