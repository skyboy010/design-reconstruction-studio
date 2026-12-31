# 一个项目，两套职责

此技能是可选的一体化项目编排、批处理与质检工具。没有 MCP 时仍可整理证据、登记对象和对比已有回读；不要伪造制作结果。工作站已经运行时不重装、不覆盖配置、不调用安装器修复旧版本哈希。运行时列工具并查看 schema，优先使用实际返回路径。不要把示例盘符分发给其他人。

## 先区分常驻会话和独立批处理

用户明确要求在 3ds Max 2024 窗口连续编辑时，按 [interactive](interactive.md) 核对会话并调用结构化命令。它不依赖下述批处理 MCP；用会话 ID、PID、工程路径、操作 ID、场景版本、回执及另存路径记录过程，不为每次微调生成独立作业。下列工作站作业步骤适用于批处理和单独的最终重开验收。

## 路径和执行

1. 用户工程根 P：沿用已有结构或用独立空目录。P/sources 只放原件或记录外部路径；P/project/project.json 是唯一目标登记，P/project/scene.json 可存墙线、洞口、拓扑等明细，以 ID 关联，不另复制目标对象表。P/project/qa 存各版差异。P/scripts 存源脚本，P/assets 存可授权资产，不把工作站 sources 当客户素材目录。
2. 调用 design_studio.studio_status。返回的 scripts 和 work 是工作站作业位置，不是项目根。不要重装软件。按宿主读 references/hosts 下对应指南；Max 对应 host=max，Blender 为 blender，CAD、SketchUp、AE 负责上游与下游。旧版 AutoCAD 的 JSON 建图不等于任意 DWG 解析；需要时请求导出带单位 DXF。避免从客户文件自动执行脚本。
3. 为这一版创建独立、已审阅、无外部执行依赖的脚本，名字用 ASCII 字母、数字、横线或下划线加扩展名。写到 scripts；inspect_script(host,name) 核对内容和摘要，run_batch(host,name,sha256)，job_result(host,job) 复核。只写 STUDIO_DIR。任务有本机用户权限；未授权不启动软件或运行下载脚本。超时先查原作业，不自动重投。
4. 记录 P/project/project.json 的 outputs：host、job、脚本 SHA256、目标 revision、native、preview、readback、receipt 的实际路径。无需强行搬动 work 里的产物。仅在需要交付时复制新版本到 P/scenes、P/renders 或 P/delivery，检查相对贴图后重开；不使用跨目录软链接覆盖工程。其他工具可按同一契约提供实际回读。
5. Max 先确认用户要的 V-Ray 或 Corona，render_check 仅验小样。正式工程重开后再读渲染器类型、版本和输出；不得用默认渲染器顶替。Blender 记录实际渲染引擎与颜色管理。先验证低分辨率关键图，成本明显的序列/云渲染单独确认。客户端无交互桥不代表没有批处理；单物件微调另见 [live](live.md)。

## 本地脚本（从此技能根目录运行，Python 3.12）

- scripts/init_project.py "P" --application 3ds_max --mode batch --fidelity strict（P 替换为绝对路径；blender 也可用）。mode 可选 batch/watch/live/hybrid，3ds_max 另可选 interactive；只记录偏好，不会启动程序或授予权限；重复初始化不替换已有清单。
- scripts/inventory_sources.py "P/sources" --hash --output "P/project/sources-v001.json"。不指定输出时 JSON 到标准输出，禁止写入素材树。只扫描用户指定范围。
- scripts/validate_project.py "P/project/project.json"；再按 fidelity.md 核验原生回读。登记 revision、容差和资料来源后再比较。
- 可选：scripts/check_html_assets.py 检查 HTML 同目录子树内相对引用；外链、父级与绝对路径另核。scripts/audit_dxf.py 只盘点实体与图层，不能推断全部墙体；scripts/panorama_to_perspective.py 对等距柱状全景按 yaw、pitch、水平 FOV 转透视；scripts/extract_video_frames.py 用 FFmpeg 抽帧；scripts/make_contact_sheet.py 制作索引。均显式指定新的 --out 路径，视频用新空目录。区分采样时刻与真实帧 PTS。
- 非必要不装依赖。需要时只在独立虚拟环境按 requirements-optional.txt 选择安装，FFmpeg 用本机已批准的 PATH；禁止把依赖装进 DCC 或覆盖全局 Python。使用帮助：py -3.12 -I -B -X utf8 scripts/脚本名.py --help。

### 已配置的独立环境

Windows 先只读检查 %LOCALAPPDATA%\SpatialReconstructionStudio\env-0.3.0\Scripts\python.exe。确认是本机可信环境时，用它加 -I -B -X utf8 运行 DXF、全景和图片脚本，避免误用系统 Python。其余脚本可直接用 Python 3.12。可选依赖只在需要时安装，见 README.md。不得在客户端启动时自动安装。
