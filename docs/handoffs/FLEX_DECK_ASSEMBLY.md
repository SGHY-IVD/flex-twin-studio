# Flex 甲板与双模块装配开发交接 · 2026-12-04

> **远端交接状态 · 部分交付**  
> 此快照包含 R12.5 基线和开发交接记录。本阶段完整、已在干净检出验收的快照为本地提交 `f025c71d21c558948f351b9e880f3f714b839fa1`，文件树为 `cb58bf851a64f533ed49fb08dacf5043b285e999`。公开推送部分甲板模型时受到审批限制。下文的装配预览、运行命令、源码与验收链接对应完整快照。请先取得项目所有者持有的 `Flex_Deck_Assembly_Handoff.bundle`，然后在已有 R12.4 基线的克隆中检出该快照，再继续修改。
>
> 本地检出可运行 `git fetch /path/to/Flex_Deck_Assembly_Handoff.bundle refs/heads/handoff/flex-deck-assembly` 和 `git switch --detach FETCH_HEAD`。可用 `git rev-parse HEAD^{tree}` 核对上述文件树。

本阶段可直接查看一台装配好的 Flex。B1 为热振荡 GEN1，C1 为温控 GEN2，两件均含 caddy。其余 10 个槽位按列安装长、短普通甲板，A1 后方装可拆黑色盖板。该布局用于展示已制作的资产。世界坐标与安装位由同一份 Flex deck 定义驱动。

![整机与两个模块装回甲板后的外观](media/deck-assembly/Flex_Assembly_Preview.jpg)

[下载离线 3D 场景](media/deck-assembly/Flex_Assembly_Preview.html?raw=1) · [阶段状态清单](../../workbenches/flex-lab/lab12/stage-assets.json) · [阶段验收记录](../../workbenches/flex-lab/lab12/acceptance/current.json) · [上一轮 R12.5 交接](FLEX_LAB_R12_5.md)

## 接手后先运行

在仓库根目录执行以下命令。可直接用浏览器打开已提交的 HTML。需要重新构建或验收时，建议使用 Linux，检出时保留 Git 符号链接；Blender 和 Python 依赖以仓库 CI 配置为准。

```sh
lab=workbenches/flex-lab/lab12
python3 "$lab/assembly_preview/build.py" /tmp/Flex_Assembly_Preview.html
npm run assets:verify:stage
python3 "$lab/acceptance/test_drift.py"
```

预览有整机、甲板俯视、双模块及两个单模块视角，可旋转、缩放和开合前门。模型与渲染器均内嵌。构建脚本从当前 LOD1 成品打包；要更新预览，重建 HTML 后同步本页配图。GitHub Pages 上的实验室应用有独立发布流程。

## 哪一份是修改入口

以下目录均相对于 `workbenches/flex-lab/lab12/`。正式阶段状态及各条目的来源见上方清单。安装逻辑、资产外观与预览分别维护。

| 内容 | 应编辑或核对的入口 | 当前成果与边界 |
| --- | --- | --- |
| 普通甲板及 A1 盖板 | [deck_assets](../../workbenches/flex-lab/lab12/deck_assets/README.md) 下的 Blender 原件、共享材质与 Sources/release.py | 三种甲板和盖板共 8 个正式 GLB。两档 R1 已登记。三列应用 URI 从 LOD1 生成，导出时补偿历史原点。 |
| 温控 GEN2 | [temperature_gen2](../../workbenches/flex-lab/lab12/temperature_gen2/README.md) 下的 Inputs、build.py 与当前可编辑工程 | 两档正式装配在 deck_fit/GLB。当前 .blend 从已配准 LOD0 恢复；可编辑外观，修改后仍需生成新的两档输入并重新验收。History 是早期原件。 |
| 热振荡 GEN1 | [heater_shaker_indicator 制作说明](../../workbenches/flex-lab/lab12/heater_shaker_indicator/AUTHORING.md) | 当前成品为两档整件、caddy 和本体，共 6 件；heater_shaker_master 提供 R5 构建输入。检视动作时重点看夹爪绕轴闭合、向内折翼和中段余隙。 |
| 主机 | [bare_host](../../workbenches/flex-lab/lab12/bare_host/README.md) 的 Flex_Bare_Host_Master.blend、门动作、孔系及周边 QA | 空主机提供横梁、底架、门窗、龙门和挂座。装配接口已核对，整机外观仍待打磨。 |
| 安装螺丝、材质 | caddies/deck_mount.py、caddies/Flex_Deck_Socket_Head.glb、deck_assets/Blender/Flex_Deck_Finishes.blend、hardware_finishes/black_powder.py | 甲板和 caddy 复用安装螺丝，承托上面与甲板嵌件用拉丝金属，盖板与主机细纹黑漆共用定义。 |
| 场景 | assembly_preview/build.py、view.js、shell.html | 7 份 LOD1 源模型按位置实例化。改展示布局从 build.py 进入，改视角或灯光从 view.js 进入。 |

## 装配基准

- 槽位原点及操作区取仓库固定的 [Flex deck v5](../../shared-data/deck/definitions/5/ot3_standard.json)。设备坐标毫米转换为 glTF 米时按 (X, Z, −Y) 排列，再除以 1000。普通板及两款 caddy 挂在对应 cutout，A1 盖板挂在主机 FLEX_BODY_MESH 的局部坐标系。
- 长板及 caddy 上框长 247 mm，孔心距 237.5 mm；中板长 162 mm，孔心距 153 mm。普通板与 caddy 上框板料厚 6 mm。A1 盖板厚约 1 mm、宽取实物估计中值 78.5 mm。主机黑色周边名义单边缝隙为 0.8 mm，外观拟合不得挪动操作区域。
- 当前装配中，热振荡工作区原点为设备坐标 (0, 214, 18.95) mm，温控为 (0, 107, 9) mm。模块装入时占据整个槽位，普通板应随之移除。
- 默认蓝色限位件位于耗材区域的左后角。右长板有自己的外翼方向；按列引用正式资产可以保留限位件方向与孔位。

## 已验收和仍待验证

阶段验收从原件或登记输入重建 8 份甲板、2 份温控和 6 份热振荡产物。覆盖 24 个普通板放置案例、32 个模块工作区案例以及每档主机的 26 处接收孔。报告中的安装孔最大误差约 0.000105 mm，模块工作区角点最大误差约 0.0000061 mm。这些值描述数字几何与项目基准的配准精度。实物制造公差另计。

下一位开发者接到新模块后，从 [资产契约](../ASSET_PIPELINE_CONTRACT.md) 及 [阶段验收入口](../../workbenches/flex-lab/lab12/acceptance/README.md) 开始，登记原件、适用安装位、动作与操作锚点，输出并校验两档，再装回主机核对。若正式更换 R1 基线，单独记录批准的版本并更新清单。主机外观、更多模块满配时的首载时间与真机帧率仍待单独评估。当前整机预览已做浏览器功能检查，无满配性能结论。
