# Flex Lab R12.3 · 第一人称实验工作台

当前甲板资产、LOD 与空主机阶段状态见 [甲板资产记录](deck_assets/README.md) 和 [阶段清单](stage-assets.json)。


解压 **Flex_Lab_R12_3_Offline.zip**，在支持 WebGL 2 的桌面浏览器打开 **Flex_Lab_R12.html**。启动页收起后直接出现在主机前。视点略微下落，状态灯呼吸一次，两段式前窗抬起时工作灯渐亮。系统设置了减少动态效果时，开场直接进入稳定状态。

点击场景接管鼠标，移动鼠标转向，WASD 或方向键走动。E 操作准星指向的门或部件，Q 切换动作，L 开关机腔照明。F 打开甲板配置，也可点击「配置甲板」。选甲板位，再选承载位置和兼容部件即可装入。替换装有适配器或耗材的模块时，面板会列出随之卸下的部件。操作区默认显示，可在配置面板中切换。Esc 先关闭配置面板，在第一人称场景中再次按 Esc 回到环视。手机或平板上，左拇指拖动摇杆行走，右拇指拖动场景转头，两指可同时操作。摇杆偏移决定速度，松手停步。要安装模块或耗材，点「配置甲板」。

成功装配后会保存到当前浏览器。已有 R12.1 或 R12.2 按需版可解压 **Flex_Lab_R12_3_Viewer_Update.zip**，覆盖网页入口及清单。

启动画面采用当前实验室的实机渲染，经七个实际阶段进入工作台。读取实验室模型时，按需版显示网络字节进度，离线版显示已解包的页数。首次绘制完成后显示第一人称场景和现场操作入口。

R12.2 的前门和侧窗根据观察角度呈现光泽，正面看甲板，斜看时可见灯具和墙面倒影。实验室使用已有的局部环境贴图，单件检视使用摄影棚环境。

R12.1 修复了透过前窗与侧窗查看孔板、枪头和动态装配时的遮挡。默认甲板的 D2 深孔板与 C2 平底板可用于比较开门和关门时的可见性。Stacker 专用右下窗和废料槽前半窗也包含在修复内。资产目录中的「裸机」专供检视壳体与龙门，需要查看自己当前放置的模块时请进入实验室场景。

| 建议检视的资产 | 可以看到的变化 |
| --- | --- |
| `temperature_module_v2_left` / `right` | 甲板框与托盘使用较宽的金属高光；下沉的两侧紧固螺钉、孔壁和传力按钮可从斜上方与侧面观察。 |
| `flex_heater_shaker_module_v1_left` / `right` | 两侧固定孔、内六角沉孔和横梁支承；从托架侧面可见外侧开关到机身按钮的接触件。 |
| `flex_pipette_single`、`flex_pipette_8ch`、铝制温控适配器 | 检查银漆机壳、拉丝金属与机加工面的不同反光；近距离仍能区分钢件、银漆与铭牌。 |
| Flex 主机与 Stacker | 检查侧挡板、后板、四脚着台、门把手和折叠前窗；在整机或裸机单件检视中也能操作前门。 |
| 实验室 | 固定视角查看后墙、烤漆柜门、树脂台面与机壳之间的亮度层次，或在设备检视中切换到中性光单独看材质。 |

资产仍使用现有 ID、安装接口及按需装配逻辑。每个可复用 GLB 包含材质、纹理、部件树和相应动画。库内包仅去重相同字节，导出的模型可在其他 glTF 查看器独立打开。从离线发布包恢复全部 129 个 GLB、摄影棚环境图并运行按需版：

```sh
python extract_models.py
python -m http.server 8000
```

在浏览器打开 `http://localhost:8000/Flex_Lab_R12_Stream.html`。已有 R12 按需版时，解压 **Flex_Lab_R12_3_Window_Update.zip** 到旧版按需目录，覆盖入口、清单和 5 个更新的 GLB，并刷新页面。补丁包中的 GLB 也可独立导入其他场景。

## GitHub Pages

发布后的实验室入口是 `https://sghy-ivd.github.io/flex-twin-studio/flex-lab/`。项目站点根目录继续提供原有的 Web Demo，可从顶部的「进入虚拟实验室」打开工作台。实验室按需加载场景与模型，后续装配时再读取所选资产，浏览器的甲板配置保存在当前设备上。

1. 准备对外展示后，由仓库管理员在 **Settings → Pages → Build and deployment → Source** 选择 **GitHub Actions**。
2. 将这版工作台和 Pages 工作流合入 `main`。推送到 `main` 会触发 **Deploy Web Demo**，也可从 Actions 手动运行。待 deploy 作业成功后，从项目网址的 `flex-lab/` 进入实验室。

构建流程使用仓库内的 R08 源资产和后续修订脚本生成 129 个 GLB，然后核对模型、环境贴图与网页清单的 SHA-256。已有按需版时，可直接验证本地站点目录：

```sh
python workbenches/flex-lab/lab12/pages/build.py --from-build /path/to/R12 --site /path/to/site/flex-twin-studio
python -m http.server 8000 --directory /path/to/site
```

浏览器打开 `http://localhost:8000/flex-twin-studio/flex-lab/`。网站工作流和离线包分别使用按需入口及完整入口。 [GitHub Pages 发布来源](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)

## 从 R11 复现

以 `develop/flex-lab-r11-tool-interfaces` 的 `9f807ab` 为输入。Python 依赖 NumPy、Pillow、SciPy；网页使用锁文件中的 Three.js 与 esbuild。

```sh
python workbenches/flex-lab/lab12/build.py --base /path/to/unpacked/R11 --out /path/to/R12
```

构建器验证每件输入的 SHA-256，从独立 GLB 建立离线包，并核对离线页重组的 129 个模型。银漆、裸金属和机加工面的微纹理参数、光照对照与工程近似分别见 [银色材质](silver/README.md)、[室内光照](lighting/README.md)、[底脚安装高度](supports/README.md) 和 [前窗](door/README.md)。

当前甲板、A1 盖板与两款模块的装配验收从仓库根目录运行 `npm run assets:verify:stage`。该命令同时检查正式输出、应用入口和已登记的坐标。见 [阶段验收](acceptance/README.md)。
