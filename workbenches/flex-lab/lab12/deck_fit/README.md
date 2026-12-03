# Flex 普通甲板与 caddy 的横梁安装接口

GLB 目录包含普通宽甲板的左、右列件，以及温控和热振荡装配的两档模型。热振荡装配链接到自身构建产物。固定件服从主机 CAD 的接收孔位。可操作区、动作轴和槽位坐标沿用原有定义。

用户量得三种上板金属外缘长 247 mm，提耳不计入。两端定位来自 bare_host/QA/receiver-pattern.json 中的 STEP 孔系。当前建模将两端剩余边距对称分配，实物两端边距尚未分别测量。所有类型甲板的名义板厚采用 caddies/deck_mount.py 的 PLATE_THICKNESS（6.0 mm）。适用范围为完整的甲板承载板料，U 槽、通孔及加高的附件分别建模。齐平装配时顶面高度为 0，底面为 −6.0 mm。已配准的主机托面为 −6.2 mm，保留 0.2 mm 模型间隙。

普通板和温控旧资产用 `python interface.py 原件.glb 产物.glb` 迁移。普通第三列原件需加 `--right`。应用入口 assets/models/deck 中的两个历史甲板另有 X/Z 原点差，迁移时传 `--native-offset 4.212 -5.212`。热振荡构建过程已经调用同一接口。

从本目录运行 `python verify.py QA/fit.json`。检查读入已导出的网格与两档主机，分列逐行拟合上下孔心，探测顶面、U 槽底、底面和横梁。搭接宽度取同一高度上两者平面三角形剖线的交集，剖线位于孔心沿短轴偏移 6.01 mm。报告中的宽度只描述该截面。静态装配结果与实物厚度和加工公差的测量分开记录。

`python review.py Flex_Deck_Fit_Review.html` 生成离线装配页。D1 放普通板、C1 放温控、B1 放热振荡。按钮可切换两端孔位、隐藏安装螺钉或查看整机。

上框的原始三角面在孔位变形的分界面处分割，两个 UV 通道沿原三角面插值。用 `python verify_surface.py 迁移前GLB目录 GLB QA/surface.json` 比对工作区、动作和网格投影，在主要平面内部按 0.4 mm 间距从正、反两侧检查覆盖。两款上框的安装尺寸注释随几何从同一接口参数生成。

官方工作区域核对通过 verify_official.py 执行。输入 Opentrons Flex v5 的 ot3_standard.json 和输出报告路径。坐标、装配和动作引用功能锚点。外壳允许留缝。照片拟合尺寸单独记录。

普通甲板的日常编辑原件已迁入 [deck_assets](../deck_assets/README.md)。原命令 `python tile_finish.py` 转入统一双档构建，兼容旧检视页的 GLB 从 LOD0 发布，应用原点下的资产从 LOD1 发布。masters 目录保存首次迁移的输入。中板外缘沿用 162 mm，孔距取横梁 153 mm。三列蓝色限位件均位于耗材区域的左后角，一号和三号板的外翼分别指向 −X 和 +X。背面口袋和凸台的外形按照片拟合。两端安装螺丝引用公共几何；可独立显隐。甲板板厚量至横梁搭接面，背面局部凸台单独计算。口字形嵌件使用 flex.metal.brushed_insert，内凹底面沿用 flex.paint.silver。

`python ordinary.py Flex_Standard_Deck_Tiles.html` 生成离线装配页。当前成品台账与双档实测记录见 `../deck_assets/QA/release.json`，全阶段复核见 `../acceptance/check.py`。GEOS 3.10 及以上为普通板口袋和槽口平面的构建依赖。

共用安装螺丝的尺寸维护在 caddies/deck_mount.py。更新后先执行 standard_screw.py，再构建普通板或配准 caddy。头下长 12.00 mm，内六角深 2.15 mm，下段以光杆表达螺纹芯部。相对甲板顶面，杆端为 −16.98 mm，底部固定块出口为 −15.20 mm。长度为本项目装配值。
