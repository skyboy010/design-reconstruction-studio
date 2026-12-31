# 适配与增量安装（Windows x64）

不论命令行还是通过智能体安装，**先 plan，再核对，再 install**。参数保持一致。诊断不启动软件、不执行从用户配置中读到的命令。检查所有实际客户端、项目规则、提供者与禁用项；未知别名或管理员限制请用策略明确表示。安装脚本只适用于 64 位 Python 3.12 及以上。

## 第一次使用

从本 Skill 根（看到 SKILL.md）运行。`py` 不可用时换成 Python 3.12+ 的完整路径。确认新目录、版本与允许项后再执行最后一条：

```powershell
py -3.12 -I -B -X utf8 scripts/setup.py plan
py -3.12 -I -B -X utf8 scripts/setup.py test
py -3.12 -I -B -X utf8 scripts/setup.py install
```

- 默认安装一个 `%USERPROFILE%\.agents\skills\design-reconstruction-studio`，包含六份内置专业指南、离线批处理适配器、实时脚本、媒体与质检脚本。无需先安装前代技能。重复运行同一版本只复核，不覆盖自定义文件。用其他安装器先把技能放入扫描目录后，**仍需**在本目录执行 plan/install 才能处理软件连接。
- 第一次发现至少一个未占用、未禁用、路径明确的宿主时，在 `%LOCALAPPDATA%\DesignReconstructionStudio\station` 新建独立运行目录，先做隔离的 stdio MCP 握手，再备份并向 Codex 追加 design_studio。不会自动运行应用、下载商业软件、处理许可证或改变脚本安全设置。没装任何宿主也可先添加 Skill，安装软件后重跑 plan。连接和软件版本由实际运行回执确认。
- `--skill-only` 只装技能不动连接；`--standalone` 为其他客户端生成独立运行目录和 deploy/mcp-config.json、deploy/config.toml，不修改 Codex 的配置，也不自动更新已有工作站。按客户端规则手工合并缺项。其他客户端不使用默认用户技能目录时，可直接将仓库副本作为该客户端的技能，并在使用前核查重复项。
- `--root 'D:\MyStudio'` 为新运行目录，后续保持一致。`--set 'blender=D:\Apps\Blender\blender.exe'` 指定可信本机版本，可重复。键为 blender、max、sketchup、ae、autocad、autocad_template；后两者需要配套 accoreconsole.exe 和毫米制 DWT。多版本请明确核对路径，未能确定不会安装。V-Ray/Corona 依赖被选中的 Max 和已授权插件，不能当作独立程序装入。
- 可选媒体处理：检查既有环境，确需 DXF、全景、图片工具且允许从 PyPI 下载时用 `py -3.12 -I -B -X utf8 scripts/setup.py media`。仅新建隔离虚拟环境，复用前代默认的 `%LOCALAPPDATA%\SpatialReconstructionStudio\env-0.3.0` 命名。已有目录保持不动，需手动检查依赖状态。版本快照针对 Python 3.12，其他解释器可另建环境。抽帧另需 FFmpeg。无网络或用户屏蔽媒体时跳过。用户授权完整安装且需要媒体时，若无现成环境再执行此步。

## 从 v1.0.0 升级技能

安装器发现已有不同版本或本机改动会停止，不会原地覆盖。先在技能搜索目录之外获取完整新版，运行新版 `scripts/setup.py test` 和带项目路径的 `plan --skill-only`。确认配置和技能来源，停止旧会话，备份旧版整个技能目录到搜索目录之外，单独比较自定义内容。只在用户明确要升级时移出旧目录，重新检查 plan，然后以相同参数 `install --skill-only`。不删除或重装已配置的 MCP、工作站、媒体环境和用户工程。失败时保留新版供排查并恢复旧目录，不让两个版本同时被发现。新对话重新确认技能版本；已有 Max 窗口须由用户手动启用新脚本。

## 已有连接、部分安装、明确屏蔽

支持读取用户级 Codex 配置和 `--project` 指定目录及其上层的 .codex/config.toml（默认从当前目录开始）。实际客户项目不在下载目录时必须指明。另用 `--client-config 'D:\配置\client.json'` 标明其他客户端已有的 mcpServers、servers 或 mcp_servers 配置，可重复；只读，不自动修改这些客户端。无需发送完整配置。优先使用实际工具发现，不从“命令存在”推断连接已可用。

- `keep`：保持已有服务器、工具禁用列表、客户端审批方式和现有路径。仅在服务名称及入口符合预期、服务程序匹配已知版本、apps.json 可读且未限制工具时考虑补缺。已知程序版本包括基线 1.1.0、1.2.0 及本包 1.3.0；其他版本也可复用，但不自动改它。不要拿不匹配的旧安装器检查或覆盖已在工作的服务。
- `supplement`：仅对已确认的本机 design_studio 在 apps.json 新增缺少的键。保留已有非空路径和额外字段，同时在同目录生成 apps.*.bak。不替换已登记旧版本、不修复失效路径、不启动其他服务器。需要调整旧路径时先单独确认。显式空值可能是人为禁用，默认保留。
- `blocked / preserve / needs review`：禁用或冲突优先；不使用其他入口替代。若旧服务目录还在但配置找不到、多个定义、禁用前代技能、文件链接或其他歧义，先审查原因。无法识别的服务别名、自研桥、操作系统策略、仅在客户端 UI 中设置的限制不保证自动发现。
- 本包支持自定义策略：放在 `%CODEX_HOME%\design-reconstruction-studio.json`（未设 CODEX_HOME 时用 `%USERPROFILE%\.codex`），或每次传 `--policy 绝对路径`；文件选项可重复，按并集判定。临时参数不会写成全局偏好。先按[示例](../templates/policy.example.json)编辑，不要原样套用：

```json
{"blocked":["ae","live"],"provided":["sketchup"],"confirmed_missing":[]}
```

`blocked` 指明确禁止，`provided` 指已有自定义连接、无需再配置；支持 blender、max、sketchup、autocad、ae、vray、corona、design_studio、batch、watch、live、interactive、media、skill。禁止 max 同时禁止两种渲染器。禁止 skill、max、design_studio 或 live 时也禁止 interactive；仅禁止 interactive 不改变旧的 live 范围。`confirmed_missing` 只在用户明确确认旧 apps.json 的空值表示未安装而非禁用时列相应宿主；不能推翻 blocked。对未知连接先询问，不提权、不复制第二套连接绕行。

**安装政策不是系统沙箱。** 本包不修改第三方服务权限。已存在的第三方连接、手动脚本和任意宿主脚本无法由安装工具强制管控；执行前必须重新看当前约束和可用工具。不要用 shell、别名或其他连接绕开禁用项。实际禁用请保留在客户端和原软件中。watch、live 与 [interactive](interactive.md) 不自动启动。plan 的 interactive 字段只报告策略和待检查项，不探测正在运行的窗口，也不授予写权限。

## 验证与撤回

新对话中用 $design-reconstruction-studio 做只读检查。先核对 studio_status 的 scripts、work 与 hosts。确认后只测试指定宿主 run_example 或已审阅脚本，并核对 job_result、原生文件和回读。Chaos 单帧用 render_check。不要把握手、文件存在或样例成功当作真实客户工程已验收。已在运行的 AE 请由用户先保存退出。

停止可选观察器、实时会话，再将统一技能移出技能根。此操作本身不卸载 MCP。只对本包新建的运行目录，在确认配置仍匹配时，可用该目录 deploy/setup.py Remove 删除这一个服务登记；不要对原有、被禁用或被其他客户端使用的服务执行。补缺时只恢复经比对的 apps.*.bak，先保留此后的新增项。原工程、日志、用户配置、独立依赖与其他技能都应单独保留。
