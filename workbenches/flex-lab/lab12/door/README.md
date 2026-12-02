# Flex 前窗及双轴开合

环视时单击前窗下沿的黑色拉手，在选中卡中选「打开」或「关闭」。第一人称用准星瞄准前门，按 E 操作。整机和裸机的单件检视有「折起前门／合上前门」动作。每个检视实例保持独立状态。房间主机开门时，已顶装 HEPA 的 UV 模拟立即转入联锁状态，风机维持原状态。关门途中仍受联锁约束。

![同一台整机在同一机位的关闭、折起中和打开位置](door-poses.webp)

## 实物和模型

厂商说明确认门板为透明聚碳酸酯。正视产品图能辨认顶框左右两处铰链、中部两处错开的铰链、右侧触屏避让缺口，以及下沿中央长黑拉手。实验室实拍和官方操作演示可看到开口上方的透明件，以及操作者经正面取放的工作区域。[结构说明](https://docs.opentrons.com/flex/system-description/robot/) · [厂家正视图](https://cdn11.bigcommerce.com/s-zmwgbev7rb/products/424/images/946/Flex-5__02767.1729268555.1280.1280__57993.1756994502.1280.1280.png?c=1) · [实拍，第 2 页](https://insights.opentrons.com/hubfs/Products/Flex/Opentrons%20Flex%20Brochure.pdf#page=2) · [厂商操作演示，00:36 起](https://www.youtube.com/watch?v=ChRV0Meh4-4&t=36s)

R11 房间和整机已有两片切角玻璃，下窗底边在主机局部 Y = −3 mm，长拉手的安装背条上缘在 −45 mm，两者之间留了 42 mm。原上下轴也偏离了 CAD 轴销中心。R12 的下窗沿原型延长 52.5 mm，边缘进入拉手区域 10.5 mm，原有 2.6 mm 厚度、倒角和屏幕缺口均保留。裸机复用 [仓库原始整机](../../models/R05/device/flex.glb) 的两片玻璃、原材质和相同的局部基准。

两个新转轴穿过原 CAD 销的中心，相距 210 mm。顶铰链上座留在机框上，下铰链的上叶及轴销跟上窗走，另一片铰链叶和 458 mm 宽的原拉手背条跟下窗走。把手增加了实际下凹截面，手指可接触的下侧有回钩和遮蔽。各表面保持自己的法线贴图 UV，活动件按原三角面积加权补齐切线。

| 同机位采样 | 上轴相对机身 | 中轴相对上窗 | 拉手位置，机身局部 Y / Z |
|---|---:|---:|---|
| 闭合 | 0° | 0° | −55 / +85 mm |
| 半程 | −38° | −71° | +602 / +661 mm |
| 打开 | −84° | −135° | +964 / +9 mm |

两轴绕局部 X 转动。操作者握住下沿拉手向外上提，下扇随上扇外翻继续折起。公开资料没有给出两轴的精确角曲线、止挡角及开门时间，本版采用 1 秒的手动展示行程。顶置 HEPA 的余量纳入末位折角选择。带把手下唇的截面按正面外形拟合。

## 独立资产与验收

每个受影响的 GLB 内含标准旋转动画 `R12_Front_Door_Open` 和 `R12_Front_Door_Close`。工作台直接采样 GLB 原有关键帧，重复点击可从当前位置返程。两轴节点是 `FRONT_UPPER_DOOR_HINGE_X` 与 `FRONT_LOWER_DOOR_HINGE_X`，上轴的 `extras.fdt_front_door` 给出片段和把手名称。实时渲染为不透光的铰链及把手更新投影，透明窗保留透射。关闭状态要等两个门扇回到零位才恢复。

[三宿主原生动画数值](portable-motion.json) 记录了独立加载后的铰链和拉手世界变换。

以发布裸机和顶装模块的完整三角面计算，在整个开合区间每 0.5% 采样一次。两扇活动门（含随动五金）分别与顶装 HEPA、触屏、固定机壳前沿核对，并检查上窗与下窗玻璃及握把之间的相交，共 201 个姿态、7 组配对，测得 0 次相交。固定顶铰链的实际配合面与被捕获的轴销允许接触。进入 HEPA 外罩前沿以后，门件最低位置高出罩顶 86.45 mm。基于两轴角速度、门扇最长转动半径和采样间隔给外罩再留出 7.52 mm 运动余量，连续行程仍可保证至少 69.65 mm 的垂向余量。[发布几何碰撞与连续行程核对](clearance.json)

在 `workbenches/flex-lab` 目录执行以下命令。第一项用标准 Three.js GLTFLoader 独立载入三种主机，检查正反向轨迹、轴距、手柄刚性及宿主一致性，输出同机位图。第二项通过真实鼠标、Pointer Lock 与键盘操作发布页，同时记录 WebGL 阴影绘制调用。报告保留浏览器版本和页面文件摘要。

```sh
python lab12/door/verify.py lab12/out/models /tmp/r12-door-poses --chromium /path/to/chromium
python lab12/door/clearance.py lab12/out/models /tmp/r12-door-clearance.json
python lab12/door/verify_workbench.py lab12/out/Flex_Lab_R12.html /tmp/r12-door-browser.json --chromium /path/to/chromium
```

发布版 Chromium 143 实测通过了点击拉手开合、原生第一人称 E 键开门并触发 HEPA 联锁、裸机单件开合且房间中的门维持原状态。动态阴影随门移动，停稳后的两个检测窗均无新增阴影帧。[工作台实测记录](workbench.json)
