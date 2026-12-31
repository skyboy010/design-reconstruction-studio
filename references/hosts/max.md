# 3ds Max 建筑表现

## 用户明确要求在同一窗口连续编辑
Windows + 3ds Max 2024 参见 [interactive 常驻可视建模](../interactive.md)。先确认选中的副本与授权对象，不在用户窗口运行批处理脚本。单选手动确认微调仍按 [live](../live.md) 处理，不共享授权。以下独立进程要求仅适用于批处理；最终验收可对另存副本单独进行。

## 批处理：先做可保存的小样
读 studio/hosts/max/NOTES.md 和 example.ms。本适配器使用独立 3dsmax.exe 的 -silent -U MAXScript 路径；不用 3dsmaxbatch.exe 替代，也不修改日常启动目录。脚本用括号包裹、UTF-8 编码，按 units.decodeValue "1mm" 换算，不更改系统单位。以 STUDIO_DIR + "/scene.max" 保存；检查返回值和 doesFileExist，并在本次新实例里重开核对对象数与主相机。
## 室内和建筑
按 SITE、SHELL、OPENING、FURN、LIGHT、CAM 建独立命名层。先确定零标高、柱网和门洞，按实际净空复核通道。格栅、桌椅和窗洞优先实例；保留样条线、挤出和倒角堆栈，禁止为方便合并整层。先做两点透视总览，再选材质特写。
## 渲染器分支
可用 render_check(renderer="vray") 或 render_check(renderer="corona") 各自做小样，生成独立原生文件和 320×200 的 PNG，查看 renderer.txt 中 Reloaded 与 Rendered 的实际引擎。仅需小样验证时按需选一项，不默认双跑。使用指定引擎时不得偷偷改成扫描线；单帧测试不代表 GPU、分布式渲染或长片稳定性。按本机渲染器实际参数处理物理材质和灯光，先灰模定曝光、再材质、最后正式出图。
