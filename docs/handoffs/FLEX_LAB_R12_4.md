# Flex Lab R12.4 开发交接 · 2026-12-03

**接手位置**为 `handoff/flex-lab-r12-4`。本分支从 R12.3 的 `f32044cd5364302ce4384c6cde2037ffb336bf14` 创建。本轮资产已完成离线交付和装配验证，当前阶段是视觉验收。GitHub Pages 的构建入口仍使用 R12.3。R08 文档可用于了解历史结构。

[11 组同机位对比及官方参考图（6 页 PDF）](media/r12-4/visual-review.pdf) · [侧窗、底架和 A1 对照图](media/r12-4/comparison.jpg)

## 拉取并复现

以下命令在 Bash 中从新目录运行。环境使用 Python 3.12、Node.js 22 和 npm。首次构建需联网下载锁定依赖，最终单文件可断网打开。

```sh
git clone --branch handoff/flex-lab-r12-4 --single-branch https://github.com/SGHY-IVD/flex-twin-studio.git
cd flex-twin-studio
python -m venv .tmp/venv
source .tmp/venv/bin/activate
python -m pip install -r workbenches/flex-lab/lab12/pages/requirements.txt
python workbenches/flex-lab/lab12/preview124/from_checkout.py --out .tmp/r124
```

直接用浏览器打开 `.tmp/r124/Flex_Lab_R12.html`。初始为第一人称，F 打开配置，Esc 退出。完整输出包括 129 个独立 GLB、清单、摄影棚 HDR、打包校验结果和按需加载入口。若需调试按需版，在仓库根目录运行 `python -m http.server 8000 --directory .tmp/r124`，访问 `http://localhost:8000/Flex_Lab_R12_Stream.html`。

`from_checkout.py` 使用仓库内 R08–R12 构建链生成 R12.3 基线，再执行 R12.4 的三个修订步骤。有完整 R12.3 基线时可直接运行 `python workbenches/flex-lab/lab12/preview124/build.py --base /path/to/r123 --out .tmp/r124`。日常重建使用已提交的轮廓、底架网格缓存和封面，无需原始 STEP 或 CAD 软件。

## 已交付

| 工作项 | 实现与检查入口 |
| --- | --- |
| 全资产表面审查 | [材质说明](../../workbenches/flex-lab/lab12/hardware_finishes/README.md)及[逐件清单](../../workbenches/flex-lab/lab12/hardware_finishes/qa/hardware-audit.csv)。审查 129 个 GLB，三层改动合计影响 30 个。银漆、黑漆用于硬件壳体，甲板与 caddy 上缘采用机加工铝。移液器和抓手保留丝印、触点、喷嘴和夹持面的独立材质。 |
| Stacker 专用下侧板 | [实现与实物依据](../../workbenches/flex-lab/lab12/stack_finish/README.md)。银色不透明板体、四块独立黑盖及真实通道，外表随观察角度反射室内光。默认 B 行开放，其余三行有盖；上部透明观察窗仍能看到已装配甲板。 |
| STEP 配准与 A1 | [结构尺寸、验证与孔位](../../workbenches/flex-lab/lab12/frame_alignment/README.md)。补入承力板、4 根纵梁、6 根横梁和 26 个安装块。固定底架和 A1 可拆盖分别为节点，热循环模块占位、卸下或恢复配置时由装配状态控制盖板。 |
| 复用和既有交互 | 三个构建层按材质、Stacker、底架的顺序修改资产。渲染端复用局部反射与装配刷新。模型保留安装锚点和原动画，可独立导出。历史交互及移动端操作见 [R12.3 工作台说明](../../workbenches/flex-lab/lab12/README.md)。 |

## 验证记录

- 打包后逐字节解回 129 个独立 GLB，目录可选 128 项，另有实验室场景。保留 48 个动画片段实例。构建时校验原有安装锚点矩阵与动画轨道。
- [断网浏览器记录](media/r12-4/offline-check.json)涵盖第一人称、甲板配置及热循环装入、重载、拆除。盖板依次为显示、隐藏、隐藏、显示，固定底架全程可见。外部请求及页面报错均为零。
- [51 种装配组合](../../workbenches/flex-lab/lab12/frame_alignment/verified-fit.json)无异常网格相交。温控 caddy 螺头与安装面有正常贴合。对照图的镜头与曝光记录见[机位表](media/r12-4/camera-checks.json)。
- 本次在新的源码检出目录执行了以上构建，与上轮离线交付得到逐字节相同的 HTML，其 SHA-256 为 `cba28325fd493a2b57ba1598ea223c78f5cfffe77ad9d521e0b0a4a0e38050a2`。

## 下一位开发者从这里继续

1. 先复现本版并对照 PDF 第 1–3 页，绕到主机右侧观察黑盖高光，再在裸机单件视图查看卸下托板的底架。第 4–5 页用于核对 caddy 和移液器表面。照片推定的颜色、粗糙度和 A1 盖片厚度仍待用户视觉确认。
2. 甲板定位优先，现有外侧板与 CAD 基准约有 8 mm 横向位置差。为避开后梁，热循环 caddy 排风管末端局部下移 23 mm。这两项是当前装配取舍。继续改动前先复核外窗、脚垫、模块接口和门动作。
3. 修改对应资产层后重跑构建与该层的验证脚本。涉及 A1 时使用 `frame_alignment/verify_live.py` 做装拆和重载回归。移动端触控沿用上版，此次专项验收为桌面浏览器。
4. 如后续决定更新公网演示，需要把 R12.4 接入 `lab12/pages/build.py` 的发布入口，并检查线上首帧及按需 GLB 的路径和清单，再合并到 main。
