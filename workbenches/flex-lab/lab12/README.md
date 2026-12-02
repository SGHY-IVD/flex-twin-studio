# Flex Lab R12 · 银色表面、主机结构与实验室光照

解压发布包 **Flex_Lab_R12_Offline.zip**，使用支持 WebGL 2 的桌面浏览器打开 **Flex_Lab_R12.html**。首次加载完成后，切到「第一人称」并点击场景即可用鼠标转向。Esc 释放鼠标。在「环视」模式可从资产目录进入「单件检视」，切换「实物比色光」并拖动旋转，观察高光掠过孔口、折边与平面的变化。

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

在浏览器打开 `http://localhost:8000/Flex_Lab_R12_Stream.html`。单独的 **Flex_Lab_R12_Updated_Assets.zip** 提供本次有变化的原始 GLB，可直接导入自己的场景。

## 从 R11 复现

以 `develop/flex-lab-r11-tool-interfaces` 的 `9f807ab` 为输入。Python 依赖 NumPy、Pillow、SciPy；网页使用锁文件中的 Three.js 与 esbuild。

```sh
python workbenches/flex-lab/lab12/build.py --base /path/to/unpacked/R11 --out /path/to/R12
```

构建器验证每件输入的 SHA-256，从独立 GLB 建立离线包，并核对离线页重组的 129 个模型。银漆、裸金属和机加工面的微纹理参数、光照对照与工程近似分别见 [银色材质](silver/README.md)、[室内光照](lighting/README.md)、[底脚安装高度](supports/README.md) 和 [前窗](door/README.md)。
