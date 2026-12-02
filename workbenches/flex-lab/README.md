# Flex 实验室装配工作台

[从 R08 交接开始](../../docs/handoffs/FLEX_LAB_R08.md)。本目录独立于六月主应用的 Vite 公共资源目录，内含完整资产、烘焙输入和可重建的 Three.js 工作台。

```sh
python workbenches/flex-lab/build.py --verify-only
python workbenches/flex-lab/build.py
```

[模型清单](assets-r08.json) · [编辑主场景](blender/Flex_Lab_Studio_R08.blend) · [单件 GLB](models/) · [材质](lab08/materials/) · [灯光](lab08/lighting/)

重新导出修改过的资产后，更新相应的打包报告和独立 GLB，再运行 `python workbenches/flex-lab/index_assets.py` 重建索引。索引使用 R07 输入和六月提交中的原始路径，需先运行 `build.py --authoring-inputs` 并在含六月历史的 Git 检出目录中执行。
