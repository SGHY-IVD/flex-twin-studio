# Flex Thermocycler GEN2 + Caddy · R17 定版

R17 是本轮接受的**数字资产基线**。GLB 文件夹内 LOD0 用于近景，LOD1 用于场景；两档共享 B1/A1 安装接口、可操作区、节点语义和五个动作。不替换公开 Flex Lab 的运行路径，不部署。

## 接口和验收

- 使用已固定的 shared-data/deck/definitions/5/ot3_standard.json：B1 为前端安装原点，A1 为后端占位。坐标以设备毫米记录，入 glTF 时排列为 (X,Z,-Y)，并转换为米。
- B1 两个紧固轴按项目定版长甲板和主机接收位核对，不当作 Opentrons 公开孔位尺寸；工作区、参考孔板及 B1/A1 的定义来自固定版数据。
- 两档共用相同锚点标识。开合、升板和两条独立夹紧动作保留；修正旧的项目定义铰链、压垫及灯/键静态参考点，不移动安装根、可操作区或可见机构。螺纹行程及装配余量为模型量，不代表实机公差、压力或校准。
- 银色柱端螺丝用定版温控的紧固件配方；B1 和夹具螺丝用热振荡/温控共用的内六角钢材；黑色螺丝用热振荡发黑钢配方。仅替换明确的螺丝零件，不把把手、风扇或喷漆涂层替换成紧固件材质。风道下沿一体黑色固定法兰保留原作法。
- 两处防拆贴使用定版磁力架相同的图样和面/边参数；序列号贴使用温控纸面和切边配方，保留本模块专用 SAMPLE 图样。铭牌标识仍为热循环仪。
- 主机银/黑漆使用公共配方；两档保留已经验收的温控 LOD1 贴图规格。Khronos glTF Validator 无格式错误；法线图由渲染器生成切线空间的兼容性提示保留，没有为消掉提示重烘表面。

QA/release.json 记录校验、坐标、材料、三角数和两档哈希。QA/anchor-catalog.json 使用项目锚点目录格式；其中的 URI 是规范名称，不等于已部署路径。QA/native.json 记录 Blender 可编辑恢复件的复核。

## 再现

在本目录运行：

    python Sources/finalize.py --accepted-inputs /path/to/accepted-r17-glb
    blender -b -t 2 --python-exit-code 2 -P Sources/verify.py -- --accepted-inputs /path/to/accepted-r17-glb
    python Sources/catalog.py
    blender -b -t 2 --python-exit-code 2 -P Sources/native.py -- build
    blender -b -t 2 --python-exit-code 2 -P Sources/native.py -- verify

定版生成器要求两档已验收输入的固定 SHA-256，原始输入在本轮资产存档中，不在仓库重复上传。Blender 母版从定版 LOD0 恢复，含内嵌贴图、语义节点和动画，是可编辑工作件，不声称还原原始 CAD 历史，也不以 Blender 往返重导替换定版 GLB。复核 HTML 是临时验收件，不入仓。
