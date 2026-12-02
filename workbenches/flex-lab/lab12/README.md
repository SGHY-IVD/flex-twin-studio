# Flex Lab R12.2 · 透明观察窗与加载界面

解压发布包 **Flex_Lab_R12_2_Offline.zip**，使用支持 WebGL 2 的桌面浏览器打开 **Flex_Lab_R12.html**。首次加载完成后，切到「第一人称」并点击场景即可用鼠标转向。Esc 释放鼠标。在「环视」模式可从资产目录进入「单件检视」，切换「实物比色光」并拖动旋转，观察高光掠过孔口、折边与平面的变化。

启动画面采用当前实验室的实机渲染，经七个实际阶段进入工作台。读取实验室模型时，按需版显示网络字节进度，离线版显示已解包的页数。首次绘制完成后才显示组件库、工具栏和甲板操作控件。

R12.2 的前门和侧窗根据观察角度呈现光泽，正面看甲板，斜看时可见灯具和墙面倒影。实验室使用已有的局部环境贴图，单件检视使用摄影棚环境。已解压 R12.1 按需版的用户可覆盖 Flex_Lab_R12_2_Viewer_Update.zip 中的 HTML 和资产清单，已有模型可直接使用。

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

在浏览器打开 `http://localhost:8000/Flex_Lab_R12_Stream.html`。已有 R12 按需版时，解压 **Flex_Lab_R12_2_Window_Update.zip** 到旧版按需目录，覆盖入口、清单和 5 个更新的 GLB，并刷新页面。补丁包中的 GLB 也可独立导入其他场景。

## 从 R11 复现

以 `develop/flex-lab-r11-tool-interfaces` 的 `9f807ab` 为输入。Python 依赖 NumPy、Pillow、SciPy；网页使用锁文件中的 Three.js 与 esbuild。

```sh
python workbenches/flex-lab/lab12/build.py --base /path/to/unpacked/R11 --out /path/to/R12
```

构建器验证每件输入的 SHA-256，从独立 GLB 建立离线包，并核对离线页重组的 129 个模型。银漆、裸金属和机加工面的微纹理参数、光照对照与工程近似分别见 [银色材质](silver/README.md)、[室内光照](lighting/README.md)、[底脚安装高度](supports/README.md) 和 [前窗](door/README.md)。
