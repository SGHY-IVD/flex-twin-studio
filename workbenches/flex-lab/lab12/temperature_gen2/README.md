# 温控 GEN2 工程来源

| 文件 | 用途 |
|---|---|
| History/temperature_module_v2.blend、temperature_module_v2_right.blend | 从 Flex_Module_Assets_V1.zip 找回的左右安装版原件，各 104 个节点，保留早期制作历史。 |
| Blender/Temperature_GEN2_Registered.blend | 从当前已装配 LOD0 恢复的可编辑高模。保留发布网格、层级和已烘焙贴图；历史精修期的修改器、程序材质制作过程无法从 GLB 还原。 |
| Inputs/Flex_Temperature_GEN2_LOD{0,1}.glb | 当前两档的配准前输入。build.py 应用正式孔系、框面修复与公共螺丝生成装配产物。 |
| ../deck_fit/GLB | 当前正式使用的两档温控装配。 |

修改安装接口使用共用的 deck_fit/interface.py、caddies/deck_mount.py；在临时目录运行 python build.py 输出目录。当前两档可按字节复现。编辑恢复工程可以制作下一版外观候选；当前装配重建读取 Inputs，编辑 .blend 不会自动生成下一版 LOD1。历史 V1 原件和恢复的当前工程分别管理。

验收会用 Blender 重新打开当前高模，对照 122 个节点的父子关系和变换、每对象的三角面数、局部顶点位置和全部内嵌图片。核对结果见 QA/native.json。收敛后从仓库根目录运行 npm run assets:verify:stage。
