# R10 状态灯和舱灯

灯效跟随实体。主机前沿的状态条、机舱内侧的工作灯和 HEPA 顶置模块的两路面板环灯可以各自操作。机身、底座以及实验室封装里的状态条使用同一套光学材料。拆开的 GLB 仍包含灯罩表面、闲置发光色和通道标记。材质 extras 内附独立查看器可读的 sRGB / 波形枚举，UV 玻璃及按钮环还携带联锁条件。

| 部件 | 物理位置 | 可见状态与依据 |
| --- | --- | --- |
| Flex | 主机上前沿的连续灯条 | 白色待机、白色呼吸忙碌、绿色双闪表示操作完成、绿色常亮运行、绿色呼吸运行完成、蓝色呼吸暂停、黄色常亮软件错误、黄色呼吸恢复、红色三连闪物理故障。[主机状态表与部件图](https://docs.opentrons.com/flex/system-description/robot/#status-light) |
| Heater-Shaker | 模块上表面的细长指示窗，覆盖左右安装版本 | 白色待机、红色呼吸升温、红色常亮高温、琥珀常亮故障、琥珀与红色交替表示高温故障。单独演示振荡时保留当前温度指示。[规格与实际位置](https://docs.opentrons.com/heater-shaker/specifications/#led-status-light) |
| Temperature Module GEN2 | 显示窗旁边的 RGBW 指示条，覆盖左右安装版本 | 官方固件在没有温控目标时显示白色。设定热/冷目标会显示红/蓝，稳定前呼吸，稳定后常亮。演示动作中的 heat、cool、off 与对应实例联动。[实物图](https://docs.opentrons.com/flex/modules/temperature/) · [固件状态选择](https://github.com/Opentrons/opentrons-modules/blob/a7ce71d74b6d6c19e79ecd82bf3fad7231b736ee/arduino-modules/temp-deck/temp-deck-arduino/temp-deck-arduino.ino#L273-L295) · [RGBW 波形](https://github.com/Opentrons/opentrons-modules/blob/a7ce71d74b6d6c19e79ecd82bf3fad7231b736ee/arduino-modules/temp-deck/temp-deck-arduino/lights.cpp#L51-L70) |
| Thermocycler GEN2 | 机身前方的 LED 扩散条 | 白色待机、升温红色脉冲、降温蓝色脉冲、保持温度亮相应恒色、橙色脉冲表示故障。[部件位置与状态表](https://docs.opentrons.com/thermocycler-manual/specifications/#led-status-light) |
| Stacker | 装载门下方的窄灯窗 | 白色待机、白色忙碌呼吸、绿色运行、蓝色呼吸提示介入、红色呼吸表示故障。实体门打开触发介入提示。[位置与状态表](https://docs.opentrons.com/stacker/product-specs/#led-status-lights) |
| Absorbance Plate Reader | 可移除光学灯盖的专属状态窗 | 白色待机、白色自检呼吸、黄色呼吸表示有板、红色闪烁故障，读取或初始化时显示所选的蓝、绿、橙、红波段。分开的基座保持原有外观。[规格](https://docs.opentrons.com/absorbance-plate-reader/product-specs/#status-light) |
| Vacuum Module | 独立泵控制盒灯窗 | 白色待机、白色忙碌呼吸、绿色运行、蓝色呼吸提示介入、红色呼吸表示故障。两种甲板歧管均无该灯面。[官方规格预发布版本](https://staging.docs.opentrons.com/vacuum/specifications/#led-status-lights) |
| HEPA/UV | 模块前面的风扇、UV 两个按钮环，顶盖下方的前后两个双管灯 | 两个按钮环分别显示白色闲置、绿色运行、结束后绿色脉冲一次，随后恢复白色。UV 条件不满足时其环显示蓝色。玻璃管保留折射和环境反射。[按钮实物图和状态表](https://docs.opentrons.com/hepa-uv/hardware-controls/) · [灯型与联锁](https://docs.opentrons.com/flex/modules/hepa-uv/#safety-features) |

指示窗以 glTF 清漆层表现罩体高光，底层散射面承担颜色和发光。HEPA 管身使用透射玻璃，陶瓷插座和背板沿用自己的材料。RGB 渲染仅示意灯工作时管壁上很弱的可见放电成分，机舱里没有紫色照射光或 UVC 可视光束。这个冷白色与亮度是展示估计。低压汞灯在主紫外谱线之外具有可见谱线，具体灯型的显示色和辐射量需要不同测量。[光谱资料](https://doi.org/10.1111/php.13387)

UV 演示检查顶置安装端口、完全闭合的主机前门、主机运行状态以及维护部件的装回状态。开门会终止当前 UV 演示，保留独立运行的风扇。重新关门后需手动启动。移除顶置模块、断电及单件检视均受相同的联锁约束。两路实体按钮、机舱工作灯、前面板状态条分别有自己的状态。常亮状态沿用工作台的按需渲染，仅当前可见的脉冲需要补充重绘。光效变化无需更新阴影贴图。

## 接入

- 资产处理调用 `surface.apply(doc, binary, asset_id)`，专属材质通过 `extras.flexVisualLamp.kind/channel` 定位，不新增顶点、纹理和渲染通道。
- 工作台构建调用 `prepare.prepare(staged_lab_path)`。面板与第一人称均可使用 `window.flexVisualLights.list(entityId)`，以及返回 `{ok,state,reason?}` 的 `set(entityId,state)`。现场主机 ID 是 `robot`，单件是 `preview`，已装实体使用自己的装配实例 ID。舱灯亦可继续用 L 或 `set('chamber','on'|'off')`。
- `flex:motion-state` 接收机构的 start、finish、cancel 事件。`permitAction(entityId,actionId)` 提供 HEPA 维护条件检查。`flex:visual-light` 接收 `{entityId,state}`。所有入口在离线页面内运行。

## 复验

`python verify.py <R10模型目录> <lab08/node_modules> <输出目录> --chromium <路径>` 在离线 Chromium 中解析独立 GLB，用 Three.js 同一套材质与程序执行联锁和状态测试并渲染近照。若要以 R09 资产独立重跑此补丁，加 `--overlay`。测试程序使用固定相机和本地软件 WebGL，对同一姿态摄取颜色，便于检查每个通道。截图色调受测试灯位、曝光和显示器影响。

[状态灯实际 GLB 近照](qa/hardware-lights.jpg) · [逐项实测与各 GLB 灯面计数](qa/lamps.json)

Chromium 158 软件 WebGL 2 已验证 12 个封装的实际灯面、14 项状态和联锁。两台独立热振实例可同时显示不同状态，UV 断开时四段玻璃管面发光归零，同一时刻的滤风按钮仍可保持绿色。测试期间页面异常和外部请求均为零。

整页另测了顶置装入、双路开机、机构断电、锁鼠后 E 打开主机门及卸下后的实例注销。最终 HTML（SHA-256 前缀 d89bee53）在全新断网会话中通过单件检视的动作下拉拒绝 UV 启动。先前候选页在同一次长会话内切换至单件视图时，下拉选择曾超时。[工作台独立实测](qa/workbench.json)
