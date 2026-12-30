# 无库参数化小样：从目标到真实原生回读

本包可以直接把**明确拆分好的**箱体/圆柱部件配方编译成一个可审核的 Blender 脚本。不是从照片自动推得复杂曲面。先读 [目标](../templates/review-target.example.json) 和 [配方](../templates/pilot-parts.json)。演示是两个 600 × 400 × 700 mm 展台，中心间隔 1400 mm，要求水平净距 800 mm；仅用于自测。

1. 在本技能根目录执行下列命令，输出路径换为实际已有的任务草稿目录，使用新文件名：
```powershell
py -3.12 -I -B -X utf8 scripts/review_scene.py templates/review-target.example.json
py -3.12 -I -B -X utf8 scripts/prepare_blender.py templates/review-target.example.json templates/pilot-parts.json --out "$env:TEMP\my_pilot_001.py"
```
2. 审阅生成的完整代码。它包含静态 JSON、阶段上报、灰模和材质预览、保存/重开与回读，不会从项目动态加载 Python。只允许在后台新工厂场景中运行。经授权后以新文件名复制到 studio_status 返回的 scripts 目录，按 [执行协议](studio-integration.md) 用 blender 检查摘要、投递及核验。用户选 watch 时先启动[看板](watch.md)。首次投递后不得重复提交来追进度。
3. 工程 pilot.blend、clay.png、preview.png、readback.json、receipt.json 在本次作业目录。用 scripts/review_scene.py 同一目标 本次回读 比较。正常状态应是数值无差异但缺视觉记录，不能虚构客户签收。

## 迁移到实际项目

- 每次计划与配方绑定 project_id 和 revision，按同一个 ID 集合，位置、角度来自锁定计划；每个物件以局部底面中心为锚，毫米制，角度 XYZ，比例 1。输入须为 Blender Cycles 任务；不替换用户指定的其他渲染器。场景内物件在保存重开后重新测量。
- 配方里 palette 是材质名到 [线性 R,G,B,粗糙度,金属度] 的映射，均为 0–1。parts 是从细节图或尺寸链拆解的部件：label 对应 required_parts 的类型名；type 为 box 或 cylinder（圆柱局部 Z 轴，XY 为等直径），size_mm 是局部宽深高，center_mm 是该件中心相对根锚点的偏移，可加 rotation_deg 与 bevel_mm。不要用参考外框大小直接填回读数据。
- 每件默认 proxy=true。演示中两件的目标就是明确的几何展台，因此指定 false。真实项目未经确认的占位件必须保持 true。脚本最多 500 个部件，适合检查局部构造、装配和材质分界。倒角与材质均可编辑，自动相机只用于总览。另做同机位输出后才可判断形态与质感。自定义曲面、布纹、复杂开孔、动画与装配体用专门审阅的建模脚本，不能靠堆箱子报成品。
