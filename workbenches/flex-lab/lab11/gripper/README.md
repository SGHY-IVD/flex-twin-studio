# Flex Gripper GEN1 外观修订

对应 Opentrons 999-00194。独立抓手、已装配主机和房间快照使用同一份生成规则。原生 glTF 坐标中，带校准针槽的一面朝 +X，安装面朝 −X，两夹指沿 Z 张合。两套独立标准移液器的安装面与本件的 extension mount 各自建模。

| 观察面 | 可见依据 | 模型处理 |
| --- | --- | --- |
| 正面 | 厂家组件图标出两处紧固螺钉。Quickstart 说明为 2.5 mm 内六角扳手操作的防脱螺钉。产品图清楚显示两沉孔及下部罩壳接缝。 | 在原罩壳开两处实体沉孔，加入埋入的头部、六角孔底和局部缝槽。 |
| 安装侧面 | 商品图库 845 的侧投影视图可见薄黑安装条、上下两个外伸金属端、中央一列细金色及深色侧影。 | 按侧面轮廓拟合厚度和外伸量。以当前模型长度换算，两端伸出约 14.7 mm，中心最外端约 5.7 mm。 |
| 安装背面 | Quickstart 明确背面安装孔与龙门侧销配合。安装动画显示窄安装座及中央接触区域。没有完整拆卸背面的正投影或公开 CAD。 | 背条上的孔位、横向排布和端头截面按上述资料拟合。侧视分辨到十道金色细影及一道较宽的深色影；这里只重建可见行，实际连接器列数和电气定义未知。 |
| 校准针与夹持端 | 系统手册确认金属校准针收在下部磁吸凹槽。产品图可见深色夹指、末端浅色夹板和深色横向接触垫。 | 沿用原有针和凹槽几何，分别赋予金属和凹腔饰面。两块接触垫与夹指固定件分别跟随各自活动节点。 |

厂家图库的意见来自产品图可见外观。页面没有给出图像制作方式。安装向导为部件装配图示。文中的拟合尺寸供视觉资产和固定机位回归使用。

## 厂家资料

- [Flex Gripper GEN1 产品页（999-00194）](https://opentrons.com/products/opentrons-flex-gripper-gen1)
- [正斜视产品图](https://cdn11.bigcommerce.com/s-zmwgbev7rb/products/256/images/846/Gripper__36803.1729268555.1280.1280.png?c=1)
- [侧视产品图，包括外伸件与接点行](https://cdn11.bigcommerce.com/s-zmwgbev7rb/products/256/images/845/Gripper2__22203.1729268555.1280.1280.png?c=1)
- [装机夹持孔板的产品情境图](https://cdn11.bigcommerce.com/s-zmwgbev7rb/products/256/images/645/Gripper_CloseUp__29705.1729268555.1280.1280.png?c=1)
- [Flex 系统手册及组件标注图](https://docs.opentrons.com/flex/system-description/gripper/)
- [Flex Gripper Quickstart Guide，第 2 页](https://insights.opentrons.com/hubfs/Products/Flex/Flex%20Gripper%20Quickstart%20Guide.pdf#page=2)
- [官方安装向导动画](https://github.com/Opentrons/opentrons/blob/072c2cf2c1fea085ff1a67e8a9c205a2602e2282/app/src/assets/videos/gripper-wizards/MOUNT_GRIPPER.webm)
- [官方校准针由收纳槽转移至前夹指的图示](https://github.com/Opentrons/opentrons/blob/072c2cf2c1fea085ff1a67e8a9c205a2602e2282/app/src/assets/videos/gripper-wizards/PIN_FROM_STORAGE_TO_FRONT_JAW.webm)

## 回归

运行 `python lab11/gripper/verify.py /path/to/R10/models --release /path/to/R11/models`。测试向两版实体表面发射同位置射线，比较两枚沉头、两只背孔、两个后伸端、中央接点和下盖缝的几何深度，并检查原节点及动画绑定。样图按相同镜头、光照和曝光拍摄。左至右为正面、背面、安装侧面。上行为 R10，下行为 R11。
