# Stacker 右下侧板

Stacker 通过机器人右侧 A4–D4 的通道进出。官方安装手册要求换掉原右下窗，按安装行拆下对应的小盖。手册给出了四个可拆开口、每盖两个紧固点，以及外侧沉头孔的位置。安装图用黄色标示正在操作的零件。[安装手册](https://docs.opentrons.com/stacker-manual/installation/) · [安装位置图](https://docs.opentrons.com/stacker-manual/images/window-attach-detail.png) · [单盖拆卸图](https://docs.opentrons.com/stacker-manual/images/access-panel.png)

成品搭配使用浅银灰载板和深色检修盖。银色外壳和黑盖共用本版设备的喷漆材质。盖板外表的感知粗糙度为 0.30，使灯具在倾斜角度形成较清晰的反射。颜色与光泽综合产品图和用户实物反馈估定，厂家公布的模组总体材料为铝和聚碳酸酯，未给出专用侧板逐件涂层型号和反射率。[单件照片](https://opentrons.com/wp-content/uploads/2025/01/DVT-Plate-Stacker-Module.png) · [装机照片](https://opentrons.com/wp-content/uploads/2025/01/NGS-Workstation-with-Plate-Stackers-HERO.png) · [产品规格](https://opentrons.com/products/opentrons-flex-stacker-1?sku=991-00363)

外板和插盖均使用不透明 glTF 金属度/粗糙度材质。朝机外的面复用工作台既有房间反射探针，朝机内的面继续随面朝向和机腔照明着色。三个 CAD 薄层保留原有轮廓和四条真实通道，两个螺钉单独保留。导出到其他 glTF 查看器时，表面响应查看器自身的环境照明。模型原有的零件名和安装锚点继续用于装配。

`python verify.py 原版模型目录 新版模型目录` 对比两件 GLB 的有向三角形和装配节点，在 A–D 各通道采样穿透射线，检查通路、载板与可拆挡盖。

R12.4 工作台内复核了 D 行黑盖的四个视角。每次固定相机、材质和灯光，比较外表使用全局环境照明和局部房间探针两次渲染。表中数值为面上相同 30 个位置、每处 5 × 5 像素的平均显示亮度（0–255），用于判断画面里的反射变化。

| 视线与盖面法线夹角 | 全局环境 | 局部房间探针 |
| ---: | ---: | ---: |
| 21.4° | 16.5 | 41.2 |
| 45.4° | 16.7 | 39.5 |
| 64.0° | 20.4 | 44.2 |
| 74.7° | 33.7 | 67.0 |
