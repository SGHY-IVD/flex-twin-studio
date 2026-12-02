# 银漆、拉丝金属与机加工面

在两个 caddy 上先辨认反光行为。厂家同一页的对照图中，托盘与框梁有连续的浅银反射，折边和孔口较亮，温控手柄与侧部导风件则明显分色。[Opentrons 托架对照图](https://docs.opentrons.com/flex/modules/caddy/) · [热振托架图，第 6 页](https://insights.opentrons.com/hubfs/Products/Modules/Heater-Shaker%20Quickstart%20Guide.pdf#page=6) · [温控模块与适配器](https://opentrons.com/products/temperature-module-gen2)

逐个读取 129 个 GLB 的可用材质和网格绑定。温控 caddy 的上框和底托采用 `flex_deck`，热振 caddy 上框在 R09 同时绑定了 `flex_deck` 与外壳银漆。R12 统一热振上框的基材，并保留两个模块实际的外壳与把手差异。旧甲板的粗糙度变化幅度大于铝材颜色图本身，且拉丝铝和甲板共用机加工法线，因而室内灯和环境图会放大这种差异。

| 已交付 GLB 中的表面 | R11 粗糙度 5%–95% | R12 粗糙度 5%–95% | 近看表现 |
| --- | --- | --- | --- |
| 机加工甲板、温控 caddy 框 | 0.224–0.369 | 0.477–0.493 | 较宽的高光跨越平面，折边保持明暗变化 |
| 拉丝铝 | 0.216–0.326 | 0.457–0.472 | 沿原 UV 的轻微单向纹理 |
| 拉丝不锈钢 | 0.228–0.333 | 0.418–0.432 | 比托盘稍集中的金属高光 |
| 主机浅灰涂层 | 0.314–0.388 | 0.525–0.536 | 细小且无主方向的漆粒 |
| 单道与八道工具银漆 | 0.420 | 0.510 | 保留丝印与插口轮廓，漆面颗粒对高光的扰动减小 |

数值为 glTF 线性粗糙度通道乘以材质因子后的像素分布，属于实物参考下的渲染拟合。颜色以原有色板为准，旧的灰银噪点色板转换为等效均色。含丝印和功能图案的纹理、热块压印法线、各部件自遮挡仍沿原有 UV 绑定。新增纹理采用两种周期性表面，小尺度扰动进入法线和粗糙度通道，相同纹理在每件 GLB 内共享。无 UV 的小螺头、插销和包边使用常量粗糙度。

拉丝表现参考了 Three.js 的各向异性产品渲染示例；在此沿原有 UV 方向组织微纹理，并在已支持各向异性反射的表面保留较弱的方向性。[Three.js Barn Lamp](https://threejs.org/examples/webgl_loader_gltf_anisotropy.html) · [Khronos 示例说明](https://github.com/KhronosGroup/glTF-Sample-Assets/blob/main/Models/AnisotropyBarnLamp/README.md)

本次含相关材质的资产共 80 件。可下载[全库审查结果](coverage.json)，或查看[同光同角近景及测量](compare/README.md)。

可用下列命令检查全库材质覆盖、粗糙度分位数、受影响的资产 ID、原有遮挡贴图及二次应用的一致性。

```sh
python workbenches/flex-lab/lab12/silver/audit.py /path/to/R11 /path/to/R12 silver-report.json
```
