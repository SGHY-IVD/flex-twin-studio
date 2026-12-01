# Flex 实验室 R08

## 打开工作台

解压离线工作台，用桌面 Chrome 或 Edge 打开 Flex_Lab_R08.html。HTML 已包含 Three.js、GLB、三张 HDR 环境图和光照贴图。环视模式用鼠标左键旋转、滚轮缩放。第一人称模式用 WASD 或方向键移动、拖动转头。单击部件可以检视、装配或播放已有动作。“操作区”显示以工程节点为基准的轮廓。“产品渲染”显示默认装配的 Cycles 摄影图。

## 渲染与装配

Three.js 固定为 0.187.0，使用 WebGL 2、AgX 和 r187 的 PMREM。室内静态表面使用 Cycles 烘焙的间接漫反射。顶灯、侧窗与舱内灯在两端共用实际灯位。房间、前窗外与空机腔分别采集场景线性 HDR。前窗与机腔材质在世界坐标内对反射做盒投影，门动画会更新投影位置。移动部件沿用实时光、局部探针和动态阴影。台面另接入随主机移动的机底近场遮蔽图，枪头与部分孔板的局部遮蔽按内外壁实际几何计算。静态反射探针记录采集时的场景，打开门或新装耗材后的倒影是近似效果。

喷涂、加工铝、树脂台面和枪头的细节分别存储为 glTF 材质及纹理。密集枪头使用近似半透外观，保留深度写入，前窗使用物理透射。材质参数属于视觉估计。模型的既有安装坐标和操作区沿用原项目定义。

## 原生工程与重建

在源文件包中打开 lab08/output/Flex_Lab_Studio_R08.blend 可以直接查看装配、材质、灯位、摄影相机和独立零件。原生产品照额外使用一盏摄影条灯。需要从输入重新构建时，在解压目录运行以下命令。需要 Python 3、NumPy、SciPy、Pillow、Node.js 和 npm。

```sh
python lab08/pack/verify.py --fragment lab07/pack/cache/assets.fragment --report lab07/pack/pack-verification.json --extract lab08/base/models
python lab08/pack/build.py
cd lab08
npm ci
python ui/build.py
```

资产几何与锚点检查在 geometry/，材质和 Cycles 烘焙参数在 materials/，房间光照、HDR 和探针绑定在 lighting/。装配规则在 assembly/，网页交互在 ui/。审查结果在 qa/、geometry/、pack/ 及 native/。可从 lab07/output/Flex_Lab_Studio_R07.blend 重烘光照，步骤见 lighting/ 的脚本。Three.js 升级时需复验间接光、盒投影两个 shader 插入点和屏幕透射。

## 渲染参考

- Three.js Journey 的 Baking and exporting the scene 展示了从 Blender 整理场景与烘焙、再交付网页的流程。https://threejs-journey.com/lessons/baking-and-exporting-the-scene
- Three.js 官方 BPCEM 室内反射示例展示了盒投影环境反射。工作台为 WebGL 2 版本实现了相同的射线与包围盒相交计算。https://threejs.org/examples/webgpu_materials_envmaps_bpcem.html
- Three.js 官方物理灯光示例采用实际尺寸观察材质与灯光衰减。https://threejs.org/examples/webgl_lights_physical.html

从保留的几何修订表构建 GLB 无需编译三角面扫描器。如需重新运行全库几何扫描，在 Linux 上可用 `c++ -O3 -std=c++17 -fPIC -shared lab08/geometry/planes.cpp -o lab08/geometry/planes.so` 编译扫描器。R07 对照镜头的捕获工具读取上一版离线交付件 lab07/output/Flex_Lab_R07.html。
