# 热振荡 Caddy 短端与接口折边

从本目录运行以下命令。输入是相邻工程中已验收的 R5 装配和可编辑母版。Python 需要 NumPy、SciPy，原生工程使用 Blender 4.3.2。

```sh
python build_caddy.py --source ../heater_shaker_master/GLB/Flex_Heater_Shaker_GEN1_LOD0.glb --out GLB/Flex_Heater_Shaker_GEN1_LOD0.glb --parts
python build_caddy.py --source ../heater_shaker_master/GLB/Flex_Heater_Shaker_GEN1_LOD1.glb --out GLB/Flex_Heater_Shaker_GEN1_LOD1.glb --parts
python verify_caddy.py ../heater_shaker_master/GLB/Flex_Heater_Shaker_GEN1_LOD0.glb GLB/Flex_Heater_Shaker_GEN1_LOD0.glb --out QA/caddy-LOD0.json
python verify_caddy.py ../heater_shaker_master/GLB/Flex_Heater_Shaker_GEN1_LOD1.glb GLB/Flex_Heater_Shaker_GEN1_LOD1.glb --out QA/caddy-LOD1.json
blender -b ../heater_shaker_master/Blender/Heater_Shaker_GEN1_R5_Master.blend --python-exit-code 2 -P caddy_native.py -- --baseline ../heater_shaker_master/GLB/Flex_Heater_Shaker_GEN1_LOD0.glb --target GLB/Flex_Heater_Shaker_GEN1_LOD0.glb --out Blender/Heater_Shaker_GEN1_Caddy_Master.blend --report QA/native_migration.json
blender -b Blender/Heater_Shaker_GEN1_Caddy_Master.blend --python-exit-code 2 -P ../heater_shaker_master/Sources/restore_native.py -- verify --target GLB/Flex_Heater_Shaker_GEN1_LOD0.glb --report QA/native_verified.json
```

无提耳端两根立柱的轴线按整机模型定在 X=138.90 mm，Z=0.80/−86.80 mm。底部圆耳、柱脚、上方柱孔及紧固件共轴。直径 5.30 mm 的主杆在穿过银色甲板支承的高度过渡为 4.30 mm。中段底板边缘实测 X=138.649 mm，两柱轴处的耳缘 X=142.728 mm。已装配模型包含 +X 可拆螺钉，独立空托省略该件。主机承托板和底部固定块的同轴孔位见 ../bare_host/QA/receiver-pattern.json。

接口灯座折边与黑色接口面板连为一体。灯参考点的 Y 坐标更新到 9.65 mm。工作面、板件放置点、振荡和开合动作沿用 R5。几何尺寸为本项目实拍拟合值。

两端甲板安装螺钉取自共用标准件 `../caddies/Flex_Deck_Socket_Head.glb`，杆长与六角槽深由 caddies/deck_mount.py 驱动，共用导出的标准件网格及分裂法线。两款 Caddy 的名义通孔均为 Ø6 mm，向外开口的 U 形槽宽 10 mm，承压面低于上表面 5 mm。热振荡短边横梁在 U 槽后保留连续内缘。铭牌侧静态外壳在上框高度处内收 2.8 mm，底部定位件保持原位。整圈上框名义厚 6.0 mm。热振荡承载面与适配器螺孔口对齐 18.95 mm 放置锚点。三种标准甲板的安装坐标和对比检查记录在 `QA/deck_mount_reference.json`。
