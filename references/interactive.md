# 3ds Max 常驻可视建模（interactive）

用户明确要在同一窗口连续建模时才启用。首期面向 **Windows + 3ds Max 2024**。Max 负责显示、授权、撤销和另存；外部客户端只提交有限的 JSON 操作。已打开的 Max 不需要再次启动，断开不会关掉窗口。只看进度用 [watch](watch.md)，单选、逐次确认的小幅位移仍用 [live](live.md)。两者的权限不能转给本模式。其他宿主不支持这个入口。

## 连接一次

1. 先核对项目和客户端约束。在技能根目录运行 `py -3.12 -I -B -X utf8 scripts/setup.py plan --project "项目绝对路径"`，必要时带上额外策略和客户端配置。遵守 [禁用和冲突规则](setup.md)。已有适合且获准的连接优先；同一工程只允许一个自动写入方。不要同时启用其他写入脚本、插件或调度器。
2. **连接已打开的工程**：仅检查时在已保存的本机工程中启用。要编辑，先用 Max **File → Save As** 另存为新的 `名称.sr-edit.max`，确认标题栏已切换。不要把原文件改名充当副本。使用固定本地磁盘，不用网络或链接路径。
3. 在目标窗口通过 **Scripting → Run Script** 手动选择 [live/interactive_max.py](../live/interactive_max.py)，无需安装插件、改启动目录或降低脚本安全设置。面板初始只读。核对 Max 版本、PID、完整工程路径、单位及会话 ID；有多个窗口时让用户选定，不能按前台焦点、同名文件或列表次序猜测。
4. 在 Max 选中要改的独立部件，在面板授予选中对象写权限。需要从空场景建模时才允许新建。授权前自动另存恢复副本，失败不写。每次授权 **30 分钟**，范围按授权时的句柄固定，不随之后的选择改变。新建成功的对象加入范围。续期或改变范围时重新选择和授权，再查状态。不要替用户操作授权按钮。
5. 让助手在**同一会话**按轮执行：轮廓 → 厚度和硬边 → 材质 → 尺寸复查。逐轮回读和刷新视口，不持续截图、不把每一步改成外部作业。完成后按需另存版本，停止授权并断开。若只要求预览，不擅自另存交付件。

**没有可用会话时**，先说清是未连接、权限不足、宿主忙还是版本不支持。提供上述连接方式、另开可见副本、改用批处理三种选择，不自动切换。只有用户明确选择**另开一个可见空白工作副本**时，才运行一次以下命令，使用可信 Max 2024 路径和本地已有目录中未被占用的新文件名：

```powershell
py -3.12 -I -B -X utf8 scripts/interactive_launch.py --max-exe "C:\Program Files\Autodesk\3ds Max 2024\3dsmax.exe" --copy "D:\Projects\demo.sr-edit.max"
```

启动后等窗口和面板就绪，再按上面的步骤核对并授权；初始化慢不要重复启动。若用户另选批处理，走 [独立作业流程](studio-integration.md)。`init_project.py --mode interactive --application 3ds_max` 只记录偏好，不启动或授权。

## 客户端操作示例

以下命令在技能根目录、同一 PowerShell 会话中运行。先列出在线会话，填入面板显示的 **32 位小写十六进制**会话 ID。核对 `online`、`pid`、`path`、`version`、`units`、`mode`、`allowed`、`can_create`、`capabilities` 和 `remaining_seconds`；未获授权不得写入。

```powershell
$client = 'scripts/interactive_client.py'
py -3.12 -I -B -X utf8 $client list
$sid = Read-Host '目标面板的 session ID'
py -3.12 -I -B -X utf8 $client status --session $sid
py -3.12 -I -B -X utf8 $client inspect --session $sid --selected
```

### 演示一：从空白副本创建一个 600 × 40 × 210 mm 的硬边箱体

仅在获准新建的测试副本中使用。JSON 用 UTF-8，传入 `--file` 的只有 `ops` 和 `expected`；**不传脚本、文件操作或任意宿主命令**。

```powershell
$st = py -3.12 -I -B -X utf8 $client status --session $sid | ConvertFrom-Json
if (!$st.online -or $st.mode -ne 'write' -or !$st.can_create) { throw '请先在面板核对副本并允许新建' }
$id = 'box-' + [guid]::NewGuid().ToString('N')
$job = Join-Path $env:TEMP "$id.json"
'{"ops":[{"op":"box","name":"Panel","size_mm":[600,40,210],"position_mm":[0,0,0]}],"expected":{}}' | Set-Content -LiteralPath $job -Encoding ascii
py -3.12 -I -B -X utf8 $client apply --session $sid --revision $st.revision --id $id --file $job
```

在回执中核对 `ok`、`created`、`after` 和新的 `revision`。用户可以在 Max 中自行调整视角。新对象的句柄要到下一轮才能作为目标。

### 演示二：一轮移动多个部件

在 Max 中选定已获授权的部件，例如英文的字面、背板和灯片。先只读、核对对象数量与名称、图层、边界和单位，**不要**把中文或其他参照物一起选入。下面示例将这些部件沿世界 Z 轴上移 108 mm。

```powershell
$read = py -3.12 -I -B -X utf8 $client inspect --session $sid --selected --limit 128 | ConvertFrom-Json
if (!$read.ok -or !$read.total -or $read.objects.Count -ne $read.total) { throw '选择为空或读取不完整' }
$read.objects | Format-Table handle,name,layer,position_mm,material
```

确认这正是用户要求的一组部件后，使用**同一次回读**的指纹和版本号，不用对象名猜测目标：

```powershell
$expected = @{}
foreach ($obj in $read.objects) { $expected[[string]$obj.handle] = $obj.fingerprint }
$move = @{op='move'; handles=@($read.objects.handle); delta_mm=@(0,0,108)}
$id = 'move-' + [guid]::NewGuid().ToString('N')
$job = Join-Path $env:TEMP "$id.json"
@{ops=@($move); expected=$expected} | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $job -Encoding ascii
py -3.12 -I -B -X utf8 $client apply --session $sid --revision $read.revision --id $id --file $job
```

检查 `changed`、`before`、`after`，再以 `inspect --session $sid --handles 123 456` 复查特定对象（替换成实际句柄）。需核净距时也读取固定参照物；用上部件最小 Z 减下部件最大 Z，**不要用枢轴差或视口像素代替**。复杂轮廓还要复查真实边界。只回传本轮结果和异常，不默认回传整场数据。

### 操作和限制

| `op` | 字段 | 含义 |
|---|---|---|
| `box` | `name, size_mm, position_mm` | 宽 X、深 Y、高 Z；位置为底面中心。 |
| `mesh` | `name, vertices_mm, faces, position_mm` | 局部 XYZ 顶点数组、从 1 起的三角面索引数组、世界位置。硬边，不自动平滑。 |
| `move` | `handles, delta_mm` | 多个独立节点按同一世界 XYZ 增量移动，不合并网格或创建层级。 |
| `resize_box` | `handles, size_mm` | 修改原生 Box 的局部尺寸，不是对任意网格缩放。 |
| `material` | `handles, name, rgb` | 分配新标准材质，RGB 为三个 0–255 整数；不原地修改已有共享材质，不等于物理材质、贴图或正式渲染。 |

每轮最多 32 个操作、合计 128 个目标引用、4096 个顶点和 8192 个三角面；请求须小于 1 MiB。长度使用毫米，单值绝对值不超过 1,000,000，尺寸须为正。每个现有目标必须在 `expected` 中给出当前指纹，键为十进制句柄字符串。读数按 `--offset 0 --limit 100` 分页，单页最多 128 项。世界包围盒 `bounds_mm` 为最小和最大 XYZ，`box_mm` 是 Box 局部尺寸。

只编辑支持的独立、可见、未锁定静态几何。遇到层级、组、实例、动画、非标准控制器、修改器、子对象编辑或其他不安全状态时停止，不能自行打散、塌陷、解锁或关闭用户设置。指纹覆盖回读字段和身份，不是对所有顶点、贴图和插件状态的完整追踪。手改前先暂停，恢复后重新读取，发现冲突先解释，不自动覆盖。

## 回执、恢复和交付

- 面板的“撤销上一轮”要求宿主能读取撤销栈顶，并复核本轮对象仍然匹配。没有该能力时（例如 Max 2024.0），按钮会提示使用 Max 原生撤销菜单，不能让助手盲发 Ctrl+Z。备份与版本在工作副本同目录下，名称分别包含 `.backup-` 和 `.version-`，不会切换当前工程或清除原有未保存标志。
- 一条 `apply` 对应一轮原生撤销。需要撤销时先确认撤销栈顶部仍为本轮 `DRS <id>`，在 Max 中撤销并重读；若其后有手改，不自动撤销用户操作。等待安全停止点再暂停或停止，不能强杀正在进行的宿主操作。暂停保留授权计时，停止撤销写权限；换文件、过期或单位变化后重新核对。原路径重开也不可沿用旧命令。
- 操作 ID 为 1–64 个小写字母、数字、下划线或连字符，首位字母或数字，同一会话每个意图只用一个 ID。每次只允许一条在途命令。默认等回执 10 秒，`--timeout 0` 只提交，最长等待 120 秒。**超时不等于未执行**：只用 `py -3.12 -I -B -X utf8 $client result --session $sid --id $id` 查原结果。同 ID 不同内容拒绝，不要换 ID 重投。心跳过期约 10 秒视为离线；命令 15 秒内未开始会被拒绝。退出码 0 成功、1 失败、2 参数错误、3 待确认。
- `pending` 或 `unknown` 表示未确认。宿主忙、崩溃或断线时保留回执，停止新操作，待用户检查现场。未经确认不得重放。失败若无法确认回滚，会锁定写入；检查备份和现场，必要时由用户在另一副本恢复。重连后重新绑定会话、读数及授权。
- 仅在需要且获准时调用 `screenshot --session $sid --id view-001` 保存当前视口，或 `checkpoint --session $sid --revision N --id save-001` 另存版本；均接在 `py -3.12 -I -B -X utf8 $client` 后，替换版本号和操作 ID。保存位置由宿主决定，读回执中的路径。另存是整个场景的副本，包括用户其他对象，不是只导出授权对象。
- 把会话、操作 ID、版本号、实际输出路径及差异写入项目记录。最终交付如需重开，另用独立进程验证已保存的副本，对照对象数、单位、尺寸、材质、贴图路径、相机和视角，不能重开或退出用户窗口。没有独立验证时明确说明。
- 通道只用本地文件，不开放网络端口。**仅在可信账户和受信工程中使用**：同账户的其他进程也能读取会话数据，并可能在授权期间提交范围内的命令。关闭面板或断开后，回执等仍在 `%LOCALAPPDATA%\DesignReconstructionStudio\interactive\<session>`。确认会话已断开且不再需要记录时，可手动清理对应会话目录和自己生成的临时 JSON；不要删除活动会话、锁文件、工程或备份。卸载见[安装与保护](setup.md)。

## 复测与计时

1. 在测试副本记录 PID、路径、单位和初始位置。连续执行 10 次不同 ID 的小幅位移，每次读最新状态，检查同一 PID、视口可见、总位移正确；已开窗口编辑阶段新增 Max 进程应为 0，新开空白副本应只启动一次。
2. 暂停后手改一个对象，恢复时旧版本或旧指纹应被拒绝；重读后再修改，撤销这一轮，手改应保留。试同名不同路径、多窗口争写、切换文件、重复 ID、超时查询、无权目标和中途失败；确认无重复效果或未确认时明确锁定。
3. 在同机同场景、相同操作和相同预览条件下对比批处理。分列启动次数、首次就绪时间、每步至视口刷新时间、总时间、CPU 时间、空闲 CPU、峰值与空闲内存、调用次数和回传字节。渲染和独立验收另计。未测项目标“未测”，不把等待时间换算成 Token、能耗或费用。
4. 从源码根运行 `py -3.12 -I -B -X utf8 -m unittest discover -s tests -v`，再验证 batch 独立作业、watch 只看进度、live 单选逐次确认和 hybrid 先批处理后微调。项目模式测试只验证偏好记录和限制，不能代替真实宿主验收。

### v1.1.0 原生测试记录

源码仓库的 `tools/max_smoke.py` 是专门给全新、空白且有作业进程标记的 Max 测试实例用的，不要在日常工程运行。按文件头准备独立的 .ms 测试入口，审阅入口和依赖后按 [工作站流程](studio-integration.md) 串行运行。要求作业返回成功，且同一目录的 `interactive-smoke.jsonl` 最后一行是 `pass`；仅有 .max 文件或启动成功都不够。重开核验另用测试实例，不在编辑窗口内重载。

在 Windows、3ds Max 2024.0 上的一次测试中，同一 PID 完成 13 轮：创建 Box 和三角网格，修改尺寸与材质，连续移动 10 次，暂停手改后拒绝旧指纹，重读再修改，撤销并保留手改。另存、按需截图和断开均通过。第 1 至 10 次连续移动期间没有新开 Max，两个对象共上移 100 mm，10 份回执共 11,514 字节。测试直接调用面板的主线程分发函数，10 轮合计约 0.312 秒，进程 CPU 时间约 0.484 秒；不含正常 250 ms 定时器等待、外部客户端启动、对话、截图或渲染。含一次独立启动和退出的整项测试约 43 秒，不能据此推算用户端响应或批处理加速倍数。相同负载的十次冷启动对照、空闲资源、Token 和电耗未测。
