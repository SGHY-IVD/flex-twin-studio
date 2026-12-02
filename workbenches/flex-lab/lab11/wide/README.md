# Flex 96 道移液器与双座安装板

两款独立移液器、独立安装板，以及 R05 整机和房间里的 1000 µL 移液器与安装板，共用同一套安装面几何。工具后侧朝局部 −Z，桥板朝工具的一面是 +Z，两根定位销沿 +Z 插入对应盲孔。桥板安装位置保留了原有双座锚点。

![96 道移液器与安装板的 R10 和 R11 对照](comparison.webp)

| 部位 | R11 处理与依据 |
|---|---|
| 双座桥板 | 保留原有的矩形框架、四个锚点和两根定位销。厂家安装演示可见定位销从上横梁向移液器伸出。R10 中这两根销伸向滑架；R11 反转销几何和三角面朝向，并在下横梁补两枚贯穿孔，对准下排固定螺钉。 |
| 工具背面 | 1000 µL 实物背面可见石墨色面板、上下两组接合孔、两枚上部导孔和偏一侧的纵向金触点座。对实拍四角作透视校正后，四个固定位置与前部原有螺钉轴线吻合。每个导孔和接触座均有实际内壁。 |
| 正面紧固 | 沿用已有的上下两道访问槽和对应零件，四个内六角的口沿、钢质头和凹底具有深度。上排间距窄、下排间距宽。 |
| 铭牌与下部 | 后下方按实物保留一张浅色小标签，内容为工具型号和量程。库内通用件未赋予样机的序列号。下缘随原有退头机构运动。底部四个枪头架定位套和 96 个吸嘴保留原数据。 |

## 参考图与适用范围

- 厂家 96 道 Quickstart 同时覆盖 200 和 1000 µL。正面图显示型号牌和两道固定槽，装箱图将竖置的双座桥板与独立的枪头架适配器分别列示。安装说明确认四枚固定螺钉的入口位于正面。[官方 Quickstart](https://insights.opentrons.com/hubfs/Products/Flex/Flex%2096-Channel%20Pipette%20Quickstart%20Guide.pdf) · [官方产品页](https://opentrons.com/products/opentrons-flex-96-channel-pipette)
- 制造商 App 的动画前半段展示操作者把独立桥板放到左右滑架上。固定后的上横梁仍能看到朝观察者伸出的两枚定位销。另一个动画展示工具正面的四处固定位置。[装桥板动画](https://github.com/Opentrons/opentrons/blob/072c2cf2c1fea085ff1a67e8a9c205a2602e2282/app/src/assets/videos/pipette-wizard-flows/Pipette_Attach_Plate_96.webm) · [装移液器动画](https://github.com/Opentrons/opentrons/blob/072c2cf2c1fea085ff1a67e8a9c205a2602e2282/app/src/assets/videos/pipette-wizard-flows/Pipette_Attach_96.webm) · [单独桥板图](https://raw.githubusercontent.com/Opentrons/opentrons/072c2cf2c1fea085ff1a67e8a9c205a2602e2282/app/src/assets/images/change-pip/mounting-plate-96-channel.png)
- 后板和金触点座的近摄来自 Silicon Valley Equipment 在 LabX 刊登的 1000 µL 实物。与公开厂家图共同确定接合面朝向。200 µL 的背面细节沿用两个量程共用的安装界面，尚缺该量程独立的背面实拍。接点的不可见内部连接及实际针位定义未作复原。[1000 µL 整片背面](https://cdn.labx.com/v2/images/catalog/product/5635226/SCP-0891c131-b24f-4182-b042-812b4613d618.webp) · [接口近摄](https://cdn.labx.com/v2/images/catalog/product/5635226/SCP-3bfab64a-f9c6-4256-a2b4-8d78ea986f3d.webp)

## 复验

在 `workbenches/flex-lab` 下运行以下命令。程序核验原节点、动作、动画数据、底部定位套、背面导孔、螺钉凹底和独立/内嵌部件的一致性。独立安装板的导销端面处于 +15.25 mm，装配对齐后距导孔底约 1.25 mm。上述长度是本模型的视觉装配尺寸。背面面片使用共边三角化，索引保存在 `pocket-indices.json`。

```sh
python lab11/wide/verify.py lab10/out/models lab11/out/models --report /tmp/wide-checks.json
python lab11/wide/capture.py lab10/out/models lab11/out/models /tmp/wide-views
```

截图使用相同的相机、曝光和环境。可通过 `--three` 指向 Three.js 软件包，通过 `--chromium` 指定现有 Chromium。程序结果见 [checks.json](checks.json)。
