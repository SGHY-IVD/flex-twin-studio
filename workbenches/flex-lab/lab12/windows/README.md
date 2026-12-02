# 从 Flex 关着的外窗查看甲板

## R12.2 的窗面反光

标准 GLB 保留 R12.1 的薄板透明材质，以便跨查看器读取。工作台额外处理观察窗大面的镜面光，让房间环境和灯具的倒影能随观察角度变化。正对窗面时，空气与聚碳酸酯单界面的反射率用 0.05 近似，双界面合计约 9.5%。更斜的视线会增加反射和遮盖率。这些是渲染参数，未对真机逐角度测光。

实验室中每扇窗使用既有的局部环境贴图和直接光，摄影棚检视使用已有的摄影棚环境。窗的运动和相机运动会改变环境贴图采样方向。房间环境贴图预先生成，移动模块不会出现在该贴图里。着色器复用正常绘制中已算出的镜面光，运行时无需额外的反射相机或逐帧更新贴图。Stacker 内叠片只贡献原有淡色透光，切边保留较深的颜色。折叠前门、普通左右窗、顶窗、两件替换窗都沿用相同材质标记。

镜面光在混合前按覆盖率换算。这样清淡的片材颜色可以保留，同时镜面光的能量不会再被底色透明度重复衰减。[薄介质双界面模型说明](https://pbr-book.org/4ed/Reflection_Models/Dielectric_BSDF)

## R12.1 的透明耗材可见性

R12 的原始整机与房间 GLB 均内嵌 D1 枪头盒及支架、D2 深孔板、C2 平底板、96 通道头及 12 块甲板板件。R03 裸机只有机架、龙门与折叠门。工作台另外根据已保存配置或默认装配加载模块，独立导出的整机可直接检查内嵌的耗材。

原始普通窗是闭合的透明 PC 实体。平面有朝外的相反绕序，宿主变换的行列式均为正。问题可以用普通的 Three.js r187 GLTFLoader 复现。绘制前窗时，实时透射用的背景包含不透明的枪头架，却缺失同样使用透射的两种孔板。逐一移除这两块板，闭着门的图像完全相同。Khronos 规范允许查看器选择具体的透射和排序算法。[KHR_materials_transmission](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_materials_transmission/README.md)

修复将外窗表示为标准 glTF BLEND 材质。正反外表面的覆盖率为 0.078，切面为 0.23，其余原有三角形、厚度、孔位、绕序和铰链层级均保留。Stacker 的右下替换窗由上下相贴的两套 PC 壳体形成。其内层覆盖率为 0.017，两层共同覆盖的区域总计约 0.094。实体内部接触面的坐标分别为 X = 0 与 0.01 mm，两个面的绕序相反。单面绘制可以避免同时绘制同一接触处的相对表面。底部接口黑框、维护盖和螺钉保留实体外观。

| GLB | 光学处理 |
|---|---|
| R03 裸机 | 上、下前门 |
| R05 整机、room | 上、下前门，左、右两侧上下窗及顶窗 |
| Stacker 主机右下换窗 | 内嵌 PC 与外 PC，保留实体接口框 |
| 废料槽前半门 | PC 叶片及其原有切边 |
| Stacker 独立维护小盖、Stacker 塔身 | 本次均与基线文件逐字节相同 |

[Flex 透明窗说明](https://docs.opentrons.com/flex/system-description/robot/) · [Stacker 替换窗与维护小盖安装图](https://docs.opentrons.com/stacker-manual/installation/)

## 原生 GLB 固定机位结果

520 × 320 的原生 Three.js 查看器不加载工作台、不做运行时材质替换。逐一隐藏对应物件，统计至少一个 RGB 通道变化超过 10/255 的像素数量。无窗对照采用相同场景与同一机位，仅在取样期间隐藏外窗。[固定视角原图对照](native-windows.jpg)

| 机位与隐藏对象 | 原始 R12 | 修复后 |
|---|---:|---:|
| 前门 / D2 深孔板 | 0 | 3265 |
| 前门 / C2 平底板 | 0 | 184 |
| 前门 / D1 枪头盒 | 5858 | 5543 |
| 前门 / 全部四件耗材及支架 | 8148 | 11247 |
| 前门 / 隐藏窗以后，移除四件 | 11456 | 11456 |
| 左窗 / C2 平底板 | 0 | 258 |
| 左窗 / 全部四件耗材及支架 | 5956 | 6145 |
| 左窗 / 隐藏窗以后，移除四件 | 6194 | 6194 |

左侧固定机位下，D2 深孔板在原版和修复版中都被前景遮住；额外隐藏全部窗，再单独移除 D2，逐像素差仍为零。前窗视角可清楚观察 D2。

两条测试命令分别验证五件宿主的三角形、索引、动作、非窗口材质及两项独立部件，以及抽取的整机本身的像素贡献。像素数取决于渲染器和硬件。

```sh
python workbenches/flex-lab/lab12/windows/verify_models.py \
  /path/to/original/models /path/to/revised/models

python workbenches/flex-lab/lab12/windows/verify_native.py \
  /path/to/original/models/R05/device/flex.glb \
  /path/to/revised/models/R05/device/flex.glb \
  /path/to/visibility-output --three /path/to/node_modules/three --chromium /path/to/chromium
```
