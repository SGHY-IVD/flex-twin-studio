# 第一人称开场与装配验收

在已打包的工作台上运行以下示例。按需入口由脚本提供本地 HTTP 服务，单文件从磁盘打开并关闭网络。需要 Python、Playwright、Pillow 和兼容 WebGL 的 Chromium。可用 `--chromium` 指定浏览器。

```sh
python verify.py /path/to/Flex_Lab_R12_Stream.html /tmp/flex-desktop --profile desktop --width 816 --height 510 --dpr .66 --gallery-width 1800 --gallery-height 1070 --clip
python verify.py /path/to/Flex_Lab_R12.html /tmp/flex-offline --profile offline --width 640 --height 420 --dpr .5
python verify.py /path/to/Flex_Lab_R12_Stream.html /tmp/flex-touch --profile touch --width 390 --height 730 --dpr .65
python clip.py /tmp/flex-desktop/frames /tmp/flex-opening.mp4
```

桌面流程通过原生键鼠输入获取指针锁、移动观察位置、开启配置、撤销一次替换，再确认更换 B1 模块并在兼容位置装入耗材。刷新后按对象、槽位和父件 ID 核对保存结果。触屏流程开启系统减少动态效果偏好，用浏览器触摸事件转向、移动和操作面板。

`observe.js` 从 Three.js 的 devtools 事件取得真实渲染器，在工作台提交画面后读取相机、两片前门的铰链、本机状态灯材质、左右漫射罩及光源强度。启动遮罩是否可见与每一帧同时记录。装配反馈和操作区线框分别在实际场景节点和线框绘制回调处观测。

`verified.json` 保存发布页摘要、控制台错误、时间样本、操作结果与截图校验值。`Open_Door.jpg` 与 `Deck_Configuration.jpg` 为浏览器截图。启用 `--clip` 时，时间戳和画布原帧保存在 `frames/`；`clip.py` 按实测间隔编码，帧率受运行环境影响。

如需重拍交付用的开门侧前景，可执行 `python photograph.py /path/to/Flex_Lab_R12_Stream.html /tmp/oblique.jpg`。该机位将已进入第一人称的观察者固定在机身右前方，曝光、折门、真实装配和界面均由发布页驱动。图旁的 JSON 保留相机和铰链坐标。可用 `clip.py --presentation` 按演出时间重放实际录下的关键帧。
