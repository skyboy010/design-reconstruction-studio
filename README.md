# Design Reconstruction Studio

**一套 Skill，从 CAD 和参考照片到可编辑工程，再到逐件验收。** Windows 本地工作站 · v1.1.0 · MIT

[直接打开 SKILL.md](SKILL.md) · [发行版本](https://github.com/skyboy010/design-reconstruction-studio/releases) · [安装与保护策略](references/setup.md) · [Max 常驻可视建模](references/interactive.md) · [实时看板](references/watch.md) · [建模规范](references/modeling-playbook.md)

这里就是完整技能的根目录。它整合了 [Design Studio Setup](https://github.com/skyboy010/design-studio-setup) 的软件连接和 [Spatial Reconstruction Studio](https://github.com/skyboy010/spatial-reconstruction-studio) 的实物还原工作流。**不用先下载两个旧项目，也不用先有模型资产库。** 可与已部署的旧版共存；同一工程只用一个调度入口。

## 先判断你属于哪种情况

| 情况 | 推荐路线 |
|---|---|
| 新电脑、已有 Blender 或 Max | 直接使用下面的 plan → test → install，核对宿主后添加缺失的本地服务。 |
| 已装初代或部分应用 | 识别原 design_studio。复用现有连接，有把握才补缺少的路径，不重装原服务。 |
| 已打开 3ds Max 2024，要当场看修改 | 使用 [interactive](references/interactive.md)。连接一次，后续编辑复用同一个窗口，不需要更换已有的批处理服务。 |
| 已有自定义 MCP、禁用部分软件 | 把其他客户端配置或明确策略传给 plan 和 install；不能识别的别名先标为已有或屏蔽。 |
| 没有软件，只想整理参考与验收 | 使用 install --skill-only；无需启动应用。后续可以再补工作站。 |

## Windows 快速开始

64 位 Python 3.12+、PowerShell。以下命令获取主分支；如需固定版本，也可从[发行页](https://github.com/skyboy010/design-reconstruction-studio/releases)选取对应版本的独立技能 ZIP，按同版 SHA-256 核验后解压。使用 ZIP 时从包含 SKILL.md 的目录开始，跳过前两行。常驻模式需要技能 v1.1.0 或更新版本。

```powershell
git clone --branch main --depth 1 https://github.com/skyboy010/design-reconstruction-studio.git
Set-Location .\design-reconstruction-studio
py -3.12 -I -B -X utf8 scripts/setup.py plan
py -3.12 -I -B -X utf8 scripts/setup.py test
# 确认目录、软件版本、既有连接和禁止项后，再执行：
py -3.12 -I -B -X utf8 scripts/setup.py install
```

如果习惯用支持 GitHub 的技能安装器，请直接提供本仓库 URL，技能名为 `design-reconstruction-studio`。根目录 [SKILL.md 原文](https://raw.githubusercontent.com/skyboy010/design-reconstruction-studio/main/SKILL.md) 只适合阅读，**不要单独下载这一个文件**。第三方技能安装器仅负责放入文件；工作站配置仍从 plan 开始。已有 v1.0.0 时见[保留本机修改的升级方法](references/setup.md)，不要覆盖安装。

若客户项目不在当前目录，传 `--project 'D:\我的项目'` 读取对应项目层规则。其他客户端传 `--client-config 'D:\配置\client.json'`。全局与项目规则、禁用、工具白名单始终优先；配置不可读或用户有额外限制时不猜测。参见 [旧版补齐、禁用策略、媒体依赖与卸载](references/setup.md)。需要图片、全景或 DXF 辅助且同意下载依赖时另运行 `scripts/setup.py media`。安装器不代装建模软件或授权。

## 安装后的第一条指令

```text
使用 $design-reconstruction-studio。只检查环境、屏蔽项及缺失连接，不打开我的工程。
用内置样例验证还原检查。告诉我哪些是已登记、哪些已实际运行、还缺什么。
```

模拟沙发故意有四处偏差：宽度少约 100 mm、坐垫多一个、材质名不同、仍是代理体。自测能识别这些偏差才报告 PASS。验证安装不等于验证软件许可证。

## 我想怎么看制作过程？

| 选择 | 用途 | 边界 |
|---|---|---|
| batch 后台交付 | 独立工程、批量建模、渲染与回读 | Blender 等可无窗口；Max 桌面实例、AE 等可能出现窗口。要求严格无界面时先检查，不偷偷换软件。 |
| [watch 观看进度](references/watch.md) | 本地 HTML 自刷新，看阶段、灰模、材质图与回执 | 不开放端口、不接管桌面。没有上报的旧脚本显示有限日志和状态，不猜百分比。 |
| [interactive 常驻可视建模](references/interactive.md) | 在同一个 Max 视口里创建几何、改尺寸、整体位移、赋材质并测量 | 仅 Windows + 3ds Max 2024，默认只读。用户在专用副本授权，支持暂停和断开。不接受任意脚本。 |
| [live 手动微调](references/live.md) | 用户主动在专用副本开启 Blender/Max 单选检查与确认位移 | 实验功能，单次不超过 100 mm。不是任意实时编辑或远程桌面，不自动保存。 |
| hybrid 混合 | 批处理小样后由用户打开副本，局部微调并记录新版本 | 不会自动写回原件。 |

### 在已经打开的 Max 里试一次

1. 先在 Max 中将工程**另存为新的工作副本**，例如 `demo.sr-edit.max`。在该窗口通过 **Scripting → Run Script** 手动运行技能目录里的 [live/interactive_max.py](live/interactive_max.py)，默认只读。
2. 选择需要一起移动的独立静态部件，在面板核对 PID、完整路径和单位，再授权这些对象。只移动现有对象不需要新建权限。
3. 在对话中明确选定该会话，例如：

   > 使用 $design-reconstruction-studio 的 interactive 模式。连接我指定的 Max 工作副本，先报选中对象和净距。把英文整行（含字面、背板和灯片）沿世界 Z 轴上移 108 mm，中文不动。回读前后位置，停在当前视口，不保存、不再开 Max。

4. 继续对话即可分轮修改。手改前先暂停，恢复后让助手重读。完成后按需另存版本并断开，Max 保持打开。参见[命令示例、支持的几何和故障恢复](references/interactive.md)。

复用窗口可以避免逐次启动和退出 Max；它仍会占用内存，不代表渲染、Token 或电费按同一比例下降。

## 实际案例：不采购模型，怎样做出可以判错的成果？

```text
使用 $design-reconstruction-studio，选择 watch。没有资产库，不下载替代品。
按我的 CAD 固定墙线、洞口与尺度，照片只提供家具外观。
沙发 strict，必须保留分座数、侧面轮廓、扶手和脚型；电器按型号与开门净空核对。
灯具 adapt，其他饰品 style。先给我证据缺口和单件灰模，确认后再批量复制。
用 Blender 后台制作、另存重开。比较指定视角，并列出数值差异和没有证据的部分。
```

1. [对象卡](templates/object-card.md) 分开锁尺寸、身份、表面与摆位；不把未知背面写成实测。
2. [建模手册](references/modeling-playbook.md) 先定位来源冲突，校准底图，匹配镜头、核轮廓、构造、材质和光照，最后局部返修。
3. [可运行的 Blender 小样](references/pilot.md) 由明确的部件配方生成独立任务，可输出两座展台、两阶段预览、原生文件及重开回读。支持箱体、圆柱、倒角和材质。复杂软包、异形曲面要按对象单独建模，并非自动从照片恢复任意三维模型。
4. [增强验收](references/review-scene.md) 检查标尺、部件、尺寸、位置、净空与版本绑定的同机位记录。样例两展台间距 800 mm，即使数值通过，缺真实视觉证据仍为 INCOMPLETE。几何包围盒只是筛查，不能代替实际碰撞检查、门扇扫掠或人工验收。

## 工作站与维护

内置 [AutoCAD](references/hosts/autocad.md)、[SketchUp](references/hosts/sketchup.md)、[Blender](references/hosts/blender.md)、[3ds Max / V-Ray / Corona](references/hosts/max.md)、[After Effects](references/hosts/ae.md)、[多软件交付](references/hosts/handoff.md) 指南。部署前检查本机已授权软件和路径，按需核验，不要求全部安装。脚本使用当前用户权限，只运行已审核的代码；本包不提供工程隔离沙箱。使用在线客户端时按其隐私设置处理资料。

开发验证：从源仓库运行 `py -3.12 -I -B -X utf8 -m unittest discover -s tests -v`。修改源码后审阅差异，再运行 `py -3.12 -I -B -X utf8 tools/release.py --refresh` 并重测；空 dist 下加 `--build` 创建发行包。ZIP 不含开发测试、工具目录或本机数据，清单用于检测意外变化，不是数字签名。

Copyright (c) 2026 skyboy010 · [MIT License](LICENSE) · [原项目与第三方声明](NOTICE.md)。
