# 工具外观的固定机位验收

`capture.py` 通过 Three.js 原生 GLTFLoader 载入独立 GLB 和 R10 摄影棚 HDR。全身、正面局部和安装面照片共用固定环境、光照和曝光。每个镜头的目标点和正交可视高度以米为单位，保存在 `cameras.json`。全身照片展示模型的零状态。

在 Python 3 环境安装 Pillow 和 Playwright，并安装可运行的 Chromium。Three.js 使用与 R10 相同的 0.187.0 版。下例从本目录执行，`R10`、`R11` 和 `PROOF` 分别指向独立的旧版发布目录、新版发布目录和验收输出目录。

```sh
npm install --prefix /tmp/flex-photo-tools --ignore-scripts three@0.187.0
python -m pip install Pillow playwright
python -m playwright install chromium
THREE=/tmp/flex-photo-tools/node_modules/three
python capture.py "$R10/models" "$PROOF/R10" --three "$THREE" --hdr "$R10/studio.hdr"
python capture.py "$R11/models" "$PROOF/R11" --three "$THREE" --hdr "$R10/studio.hdr"
python compare.py "$PROOF/R10" "$PROOF/R11" "$PROOF/plates"
python report.py "$PROOF/R10" "$PROOF/R11" "$PROOF/plates" "$PROOF/Flex_Lab_R11_Visual_Review.pdf"
```

可用 `CHROMIUM` 环境变量或 `--chromium` 指向已有的 Chromium。图册版式使用系统 Noto Sans CJK SC 字体，JPEG 拼图使用 Linux 的 `/usr/share/fonts/opentype/noto`。捕获时可用 `--assets eight head1000` 或 `--views face port` 复测局部。新增截图前会校验 GLB 摘要。模型发生改动时，请使用新输出目录。

`photos.json` 记录每件 GLB 及照片的 SHA-256、实际相机、输出尺寸和模型覆盖的像素范围。比对脚本核对两批照片的相机、HDR 和曝光，保存逐视图超过 8/255 的像素变化数量。照片下方的毫米尺来自正交投影的每米像素数。五件工具并排总览会按该数值重新缩放至共同物理比例。截图是软件环境中的标准材质预览，打印比例取决于纸张及打印设置。PDF 中标明厂家资料和不同容量工具的实物参考。
