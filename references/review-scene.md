# 校准、净距与同机位复核

在技能根目录运行，Python 3.12 标准库即可，不启动宿主。只读输入；默认向终端输出 JSON。可用 `--out 新文件.json` 独占新建报告，父目录须已存在，禁止覆盖。先做结构检查，再用本工具；旧项目没有增强字段时按缺口逐项补，不从样例移植“实测值”。

## 三步使用

```powershell
# 合成案例：两个展台，非设计成果
py -3.12 -I -B -X utf8 scripts/review_scene.py templates/review-target.example.json
py -3.12 -I -B -X utf8 scripts/review_scene.py templates/review-target.example.json templates/review-readback.example.json
py -3.12 -I -B -X utf8 tests/test_review.py -v
```

第一条返回 0 / PREFLIGHT_CLEAR，仅表示已填资料通过规则检查；第二条返回 3 / INCOMPLETE：两台包围盒水平间距 800 mm，回读数值无差异，但尚未提交视觉证据。第三条独立运行离线回归，测试数据不是实际宿主回读或人工签收。

```powershell
# 真实项目：先锁目标，保存另版 → 真正重开 → 由宿主回读；按本次报告填复核表
py -3.12 -I -B -X utf8 scripts/review_scene.py P/project/project.json P/job/readback.json --out P/job/numeric-r01.json
py -3.12 -I -B -X utf8 scripts/review_scene.py P/project/project.json P/job/readback.json --visual P/job/visual-r01.json --evidence-dir P/job/proofs --out P/job/review-r01.json
```

- 0 / CHECKS_CLEAR：记录范围内未发现异常，**不是最终验收**。1 / REVISE：有实差或已记录的视觉不符。3 / INCOMPLETE：缺证、未核或包围盒疑点。2：用法、输入、宿主/项目/回读版本不匹配，或输出文件已存在。实差优先，仍要处理所有 REVIEW。
- 查 `actions` 中的对象 ID、字段、实差/待核、依据、邻件和机位；只改责任件，保留底图、已确认物件及原文件。下一版新建报告，重查原机位、侧视及相邻件。不要为清零问题而反改目标。

## 建模前：扩展原项目，不另立真相

对照 [合成目标](../templates/review-target.example.json)。`project.calibration.source` 指向已登记的 BASE_GEOMETRY；`controls` 至少两条不同名称的可靠控制段，记录 `reference_mm` 与导入换算后复测的 `observed_mm`。优先分布在两个方向，按底图精度填写 `tolerance_mm`。逐段核差，不替代人工检查独立性、轴向、原点、楼层与局部形变。脚本只核对来源索引，不证明底图或标注真实。

没有素材库也能按可见特征定制：为单件登记 `visible_features`、`required_parts`、`material_ids`；参照 `views[].source/locator` 记录图号、裁片或时码，物件用 `source_view_refs` 精确绑定。局部宽 X、深 Y、高 Z 各在 `provenance` 写 `size.width/depth/height` 对应的 class、source、note；MEASURED 写尺寸标注位置，DERIVED 写依据和推导。推断或未知仍待核；遮挡面填 `unknown_features`，不得清空未知项伪装完成。型号只作索引。先做一件灰模和材质小样，再考虑实例化。

## 重开后：区分漂移和疑似穿插

复用 [数值对照脚本](../scripts/compare_readback.py) 检查单位、项目/制作版、宿主、代理、尺寸、世界枢轴、分轴欧拉角、部件和材质等。仍须人工核对重开回执；检查范围只含登记对象。

在 `project.clearances` 列出需复测的无序件对 `{ "a":"A", "b":"B", "min_mm":800 }`，阈值来自实际要求，示例非规范数值。每对仅列一次。目标和[回读](../templates/review-readback.example.json)中两件均须明确 `pivot:"bottom_center"`。本版回读器按几何包围盒核对底面中心，旧版回读器不自动输出此字段：在经审阅的宿主任务中先核实实际枢轴确为局部包围盒底面中心再输出；不明时保留缺口，不可手工照抄。

只筛查直立、绕世界 Z 旋转 90° 整数倍且高度区间重叠的盒体。逐轴用较大下界减较小上界（负为重叠长度），把 XY 正间隔合成水平最短距离；三轴均重叠提示 POSSIBLE_INTERSECTION，低于阈值提示 POSSIBLE_SHORTFALL，均须复测网格。贴边不算穿插。任意斜放、倾斜、枢轴不明或不同高度区间标记 UNVERIFIED。盒体筛查不能证明实际相交、可走通道宽度、开门扫掠或结构安全；未列件对不检查。

## 同机位与返修

复制 [空白复核记录](../templates/review-visual.example.json) 到作业目录，填项目 ID、制作版、实际复核人和上一步报告 `input_sha256.target/readback`。哈希按文件原始字节计算，改格式亦须重新核对。每一“物件 ID × 指定视图”一行，允许同一对图片覆盖同一机位的多件对象。

将参考裁片和本版预览放至显式指定的独立证据目录，记录各自 PNG/JPEG 单层文件名和小写 SHA256（PowerShell：`(Get-FileHash -Algorithm SHA256 -LiteralPath 'P/job/proofs/ref.png').Hash.ToLowerInvariant()`）。只核文件标识、哈希及两图不完全相同，不识别像素、不检查原照片出处、不证明机位或评语准确。缺图、旧签收、同图冒充对照均待核。

实际打开两图，逐项填 `result`（MATCH、DIFFERENT 或 UNKNOWN）和具体 `note`：camera 对齐视高、焦距、消失线和裁切，shape 比轮廓、接缝与分件，surface 核中性光下纹理比例和反射，placement 看接地、遮挡和位置。不同户型只对齐该件对应视角，摆位另对目标底图；必要时新增邻景或局部机位。记录本身不代表自动识图或最终签收。
