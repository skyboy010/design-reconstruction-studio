---
name: design-reconstruction-studio
description: cad建模还原参考系统：为 Windows 用户规划、增量安装并使用设计工作站。按 CAD、照片、视频和全景还原场景、家具、家电和装置，控制尺寸与材质，制作效果图、动画和后期。支持在已打开的 3ds Max 2024 窗口实时建模、连续修改工作副本，也支持后台作业、可视进度、手动微调及逐件回读验收。适用于 Blender、3ds Max、V-Ray、Corona、AutoCAD、SketchUp 与 After Effects；兼容已有 design_studio，不接管原工程。
metadata:
  version: "1.1.0"
---

# Design Reconstruction Studio

这是单一入口。旧安装器和旧空间重建技能不是前置依赖。不要同时调用两个安装器或让多个连接写同一工程。一般咨询直接回答；用户只要分析、诊断或计划时不安装、不打开软件。

## 路由与授权

1. 先读用户、项目与客户端约束，查当前实际工具列表、允许范围和参数。新装/迁移/缺少连接时读 [安装与保护](references/setup.md)，从本技能目录运行 `py -3.12 -I -B -X utf8 scripts/setup.py plan --project "项目绝对路径"`；只诊断不写入。核对公开的主机、目录、待补项、禁用和冲突，不发送密钥或整份配置。只在明确要求安装时按相同选项调用 install。媒体依赖单独确认网络和费用。
2. **明确禁止 > 已有可用连接 > 补充缺失 > 待确认**。禁用、工具白名单、拒绝、空值、不同版本、活动工程或来源不明不等于缺失。不借其他适配器、CLI、实时桥或重装绕过限制。用户另有连接时先验证会话、读写、重开、渲染和撤销能力。安装器不能识别所有别名、插件、管理员策略或其他客户端，发现额外提供者或屏蔽时先用策略文件明确，不靠猜测新增。
3. 已有 design_studio 时按需调用 studio_status；这只证明路径与文件存在。用 [工作站映射](references/studio-integration.md) 绑定 scripts、work、host 和作业 ID。不能连接时先整理证据、生成计划或检查已有数据，不谎报建模。

## 选择相互独立的模式

- `batch` 默认：独立进程、另存新版本。要求全程无界面时仅用支持无窗口的已核验路线；Max 桌面宿主和 AE 可能出现窗口，不能做到时明确说明并征求改用其他方案，不擅自更换软件或渲染器。
- `watch`：[离线进度看板](references/watch.md)。先生成固定入口，把链接交给用户再投递。可看阶段图、操作进度与回执，不是屏幕直播，不需打开原工程。没有上报就不编进度。
- `interactive`：[常驻可视建模](references/interactive.md)。只有用户明确要在同一窗口实时建模或连续修改时才选；只看进度用 watch。首期仅 Windows + 3ds Max 2024。查项目限制，再列会话，核对用户指定的会话 ID、PID、完整路径和单位。未连接时提供“连接已打开的工程 / 新开一个可见工作副本 / 改为批处理”，等用户选，不自行启动或降级。
  - 默认只读。写入限已保存的 `.sr-edit.max`，由用户在宿主面板授权选中对象和可选新建。每轮读取目标句柄及指纹，按现场版本号一次提交一组变更，查回执和实际尺寸。暂停、手改、换图、过期或超时先停，查原操作 ID、重读状态，不盲重试。复用进程，不轮询截图、不重开用户工程；仅按需另存，交付重开验证使用独立副本。
- `live` / `hybrid`：[手动实时](references/live.md)。优先用户已有且获准的交互工具。内置桥仅供用户在专用副本手动运行，单选读取、提议和手动确认小幅位移；不自动接管、合并或保存。混合模式先批处理、后手动微调，再登记新版。
- 按对象选择 `strict`（锁定同款与明确特征，不能用近似品替代）、`adapt`（只改指定参数）、`style`（仅风格）。精度与执行模式独立。没有资产库则以图片、尺寸和构造定制，不自动搜索、下载或购买。见 [无库实战](references/no-library.md)。

## 制作与验收

**先对得上，再铺开。** 先读已有目标、决定、上版报告与锁定项。新建可用 scripts/init_project.py；不覆盖原文件。目标唯一，宿主回读、证据和差异为独立记录。按需查 [结构](references/scene-data-model.md)、[证据优先级](references/source-authority-and-evidence.md)、[多媒体与单位](references/coordinate-and-media.md)。

1. **定标与锁定**：读 [建模手册 G0–G5](references/modeling-playbook.md)。区分目标户型与参考空间。用底图、立剖面和详图锁墙线、开口、标高与接口。校准两条独立控制段，登记毫米、原点、轴向、手性及误差。关键物件建[对象卡](templates/object-card.md)：ID、局部尺寸证据、可见/未知面、不得替换的特征、构造、纹理和净空。只问会改变制作的关键缺口。
2. **建模前检查**：先 scripts/validate_project.py，再 [scripts/review_scene.py](references/review-scene.md) 对目标做预检。实差先改，缺证区域只做明确标记的可逆小样；其余区域继续。先壳体、再关键单件、最后复制母件。不能把尺寸估计写成实测。矩形件、圆柱件的独立建模试样见 [参数化试件](references/pilot.md)，复杂软包与异形构造必须专门建模。
3. **按任务读一个或多个内置宿主指南**：[AutoCAD](references/hosts/autocad.md)、[SketchUp](references/hosts/sketchup.md)、[Blender](references/hosts/blender.md)、[Max 与 V-Ray/Corona](references/hosts/max.md)、[AE](references/hosts/ae.md)、[跨软件交付](references/hosts/handoff.md)。不要求另装六个技能。作业脚本与素材分开；不执行客户工程内嵌代码。批处理先审阅完整脚本和授权，inspect_script → run_batch(同一摘要) → job_result，按宿主串行。常驻会话只发受支持的结构化操作，不将每步转成批处理。超时先查原作业，不重投或强退。
4. **核验**：先灰模轮廓和几何，再中性光材质和正式灯光。保存、重开原生工程，按[回读约定](references/fidelity.md)输出实际部件和包围尺寸，不能照抄目标。再跑 review_scene.py，检查控制段、尺寸、净距、材质名、代理与同机位证据。核查复杂曲面和实物穿插、纹向尺度、门扇扫掠、相邻镜头、外链、色彩与动画关键帧。程序不代替视觉判断。
5. **交付**：按[质量标准](references/quality-and-delivery.md)分开报告宿主成功、数值检查、视觉复核及待核项。只改责任件，按同视角复查；两轮无改善先回到证据或镜头。列出工程、预览、脚本、回执和差异报告绝对路径。没有参考或许可时不能承诺一比一、可施工或已经渲染。
