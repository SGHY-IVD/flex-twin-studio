# 机窗可见度的固定机位检验

使用完整发布的工作台、正常装配入口和 WebGL 帧缓冲区。调试代码仅加入临时 HTML 副本，以便固定相机、逐帧回读像素和临时切换模型可见性。每帧结束会恢复显示状态。

默认装配含 D1 枪头盒、D2 深孔板、C2 平底板与 B1 热振模块和适配器。`mounted` 通过工作台实际装配菜单，在 B1 适配器上安装另一块深孔板，在 B2 装入空枪头盒并向 H1 孔安装一支独立透明枪头。原 D1 满盒中的枪头用模块自带的不透明批量材质，两种枪头会分别记录。独立主机 GLB 的单件检视只读取自身嵌入的原装部件。

```sh
python check.py path/to/R12/Flex_Lab_R12_Stream.html out/before --stage mounted
python check.py path/to/revised/Flex_Lab_R12_Stream.html out/after --stage mounted --poster out/scene.jpg
python check.py path/to/R12/Flex_Lab_R12_Stream.html out/default --stage default
python check.py path/to/revised/Flex_Lab_R12_Stream.html out/single --stage inspect --views front
python analyze.py out/before
python analyze.py out/after
python contact.py out/before out/after out/closed-windows.jpg
```

每个视角有四个主要状态，分别组合窗板正常或临时隐藏、受检耗材显示或隐藏。比较有耗材与无耗材两张图片的 RGB 通道绝对差，最大通道差至少 12/255 的像素计为可辨。为分离多件耗材，`exclusive` 只统计目标包围盒内、所有其他受检物投影包围盒外的像素。像素差能量是选区最大通道差之和。`--per-asset` 可逐件单独隐藏。各组 PNG、GLB 实例数、装配关系、材质、相机与图像 SHA-256 存在对应输出目录。

`contact.py` 只使用两版的关窗实拍，图中两侧均不使用临时隐藏窗板的参照帧。`--poster` 先从初始工作台拍摄与 R12 相同的默认海报，随后才加装用于测试的耗材。

随附的 `window-comparison.jpg` 是两个机位的实际关窗对照。对应像素统计和两版来源在 `verified.json` 中。修订版捕获使用海报更新前的同批工作台，其模型、实时材质和装配与最终页相同；最终页的静态海报采用本次实拍。
