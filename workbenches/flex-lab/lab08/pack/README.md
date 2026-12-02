# 离线 glTF 资产页

`runtime.js` 按模型 ID 在浏览器里解压当前资产需要的数据页。`catalog.json` 和 `families.json` 保留原项目面向工作台的资产目录。运行时的过场动作和装配关系继续由 `assembly/` 管理。

从修订前的模型重新生成时，将 128 个 GLB 和房间按原始 ID 放到 `lab08/base/models/`，在项目根目录运行

```bash
python lab08/pack/build.py
```

缺少独立 GLB 时，可从匹配版本的离线页面或数据页重新提取。第一步校验原始 SHA-256，第二步执行几何和材质补丁。需要 Python 3.10+、NumPy 和 SciPy。

```bash
python lab08/pack/verify.py --fragment lab07/pack/cache/assets.fragment --report lab07/pack/pack-verification.json --extract lab08/base/models
python lab08/pack/build.py
```

输出含修订的独立 GLB 位于 `lab08/patched/models/`。单独重新检查 R08 页面、GLB 和三维装配规则时运行

```bash
python lab08/pack/verify.py
lab08/node_modules/.bin/esbuild lab08/pack/verify_assembly.mjs --platform=node --bundle --format=esm --outfile=/tmp/flex-assembly-check.mjs
node /tmp/flex-assembly-check.mjs lab08/patched/models lab08/pack/assembly-verification.json
```

编译器校验节点名称、层级、变换、既有节点元数据、蒙皮和动画关键帧。独立读取器再从写出的 HTML 数据页重建每一个 GLB，与磁盘原文件逐字节比对。装配测试通过 r187 的 GLTFLoader 载入相同的几何与节点，在测试进程中省略材质图像解码。
