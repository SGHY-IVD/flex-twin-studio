# Flex 空主机

本阶段已核对甲板装配接口。主机整体外观打磨待定。当前阶段入口见 [甲板资产记录](../deck_assets/README.md)。

这套主机供独立查看与模块试装。机架保留固定横梁、承托板、接收螺钉的底块、门窗、屏幕、龙门和空挂座。可拆甲板、扩展盖、caddy、模块、移液器、抓手和耗材由上层装配引用。12 个 CUTOUT 锚点与已注册整机共用坐标。

## 修改与构建

Blender/Flex_Bare_Host_Master.blend 是日常编辑的原件，内含贴图、材质与上下两片前门的动作。native.py 的 export 在内存中从同一工程生成两档，finish.py 压紧实际使用的 UV 通道、恢复表面槽，LOD1 额外缩小部分微表面纹理。运行以下命令需要 Blender 4.3、Python、NumPy、SciPy 和 Pillow。在当前目录执行。

```sh
blender -b --python-exit-code 1 -P native.py -- export Blender/Flex_Bare_Host_Master.blend GLB
python finish.py GLB
python verify.py > QA/validation.json
python review.py Flex_Bare_Host_Compare.html
```

review.py 复用温控与热振荡对照工作流中的离线引擎模板。两个 GLB 可分别被应用按需加载，对照 HTML 为便于转交嵌入了两档。

## 来源与尺寸

原始迁移使用已配准的 R12.5 整机 GLB、实拍图参考.zip 和 1 - OT3 ROBOT TOP LEVEL ASSEMBLY.STEP。实拍 1、3、4、5 对应整机、后部与空挂座。extract.py 与 receivers.py 记录首次迁移；新一轮美术修改直接进入 Blender 原件。415-00388 提供承托板的安装孔轴线，415-00395 提供底部固定块。QA/receiver-pattern.json 中坐标为机身局部 X/Z，单位毫米。底架沿用前一版的外缘适配与立柱避让；会切入 STEP 安装孔的旧避让已移除。

D1 在主机世界坐标中的孔轴 X 约为 −97 与 140.5 mm，轴距 237.5 mm。普通宽甲板和两款 caddy 的装配复核见 ../deck_fit/QA/fit.json。

每次导出用 verify.py 检查 12 个安装基准、两档的节点变换、前门开合关键帧及 26 处上板/底块孔的贯通性。对照页提供整机、固定底架、孔口、龙门及后盖的同步视角。两档的三角面按可见层级内的几何实例计数，文件大小为未压缩传输的 GLB 字节数。

415-00388 的顶侧承托面按 CAD 面高与面朝向选取，复用普通甲板金属嵌件的拉丝材质及贴图。brush_seat.py 在 Blender 原件上更新面分配和板面 UV，LOD0 和 LOD1 从同一原件导出。

普通甲板外圈与 A1 后盖板共用一条连续内沿。单边装配缝为 0.8 mm，按 12 块普通板与 247 × 78.5 mm 可拆盖板的实际装配外轮廓生成。deck_outline.py 输出轮廓，finish_deck_rim.py 将收边应用到机身 Blender 原件，LOD1 导出时保留该处轮廓。black_powder.py 将常规黑漆绑定到材质库的细纹色图。热循环装在 B1 时，局部收边和模块最小间隙为 1.4 mm。
