# R09 固定机位验收

从 R08、R09 的最终单文件 HTML 采图。每次使用新的离线 Chromium 上下文，按网页的实际入口打开第一人称和单件检视。第一人称截图保留完整界面和真实画布尺寸，相机留在默认起点，统一朝向主机前门中心。材质、装配和封面截图取自应用本身的 WebGL 画布。临时副本的 QA 接口只读取既有 Three.js 对象、设置镜头并取得画面，生产 HTML 无需集成 QA 代码。

在仓库根目录运行以下命令，替换实际 HTML 和输出目录。采图需要 Python、Pillow、Playwright 和支持 WebGL 2 的 Chromium，拼图使用支持中文的 Noto Sans CJK。设置 `CHROMIUM` 可指定可执行文件。

```sh
python workbenches/flex-lab/lab09/visualqa/capture.py path/to/Flex_Lab_R08.html /tmp/flex-proof/R08
python workbenches/flex-lab/lab09/visualqa/capture.py path/to/Flex_Lab_R09.html /tmp/flex-proof/R09 --reference /tmp/flex-proof/R08/capture.json --lighting-pair
python workbenches/flex-lab/lab09/visualqa/compare.py /tmp/flex-proof/R08 /tmp/flex-proof/R09 /tmp/flex-proof/comparison
```

`shots.json` 使用世界坐标米和垂直视场角。机内视图使用原始默认装配（B1 上保留适配器）。枪头盒、热振模块壳体、微孔板和废液瓶另用应用的单件检视光照，取各自 R08 可见几何包围盒计算实际相机位置和目标。R09 采图复用记录的具体数值。封面以 1440 × 810 或更高分辨率输出为 `cover.png` 和 `scene.jpg`，其余默认为 1080 × 648。

在 R09 上加 `--lighting-pair`，将在相同机位运行工作灯开关，得到后壁与顶侧灯带的开关对照图。桌面第一人称锁定鼠标时，还会真实点击前门并保存带有选中轮廓和原位提示的 `immersive-selected.png`。

每次采图记录 HTML、PNG 哈希、相机、曝光及离线检查。两份 PNG 对照按相同倍率缩小，不调色，不锐化。`pair-checks.json` 中每通道平均绝对差和像素变化比例用来发现画面是否发生变化，无法衡量材质与实物的吻合度。
