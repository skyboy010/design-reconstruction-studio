# 还原验收协议

## 先给关键物件一张可判错的卡

严格迁移是指定一件物品，不是复用一类物品。对每个主物件记下稳定 ID、参考文件与视图/裁片、型号及证据、必须保留项、不得替换项、可调整项、未知项和尺寸依据。只在证据支持时声明同款。产品适配不了 CAD 净空时给出冲突尺寸和可选解法，不压缩比例、不改墙。参考含多个物件时给每件分别绑图，不把整张照片当材质或型号证据。

- 沙发：核对分座数、扶手宽高与内倾、靠背分缝、坐深、脚型/离地、边缘滚条、软包鼓度、织纹方向与重复尺度。电器：核对型号后缀、面板比例、门缝/开门方向、按键/出风口、嵌入间隙。装置：数模块、核对截面、节点/悬挑和发光面。材质同时看中性光近景和主机位，不拿灯光造成的偏色当固有色。
- 资产路径：核验可授权原型号 → 证据充分的定制建模 → 经允许保留明确差异的近似件。代理仅作排布；未知背面单列。锁定后将选定源、资产哈希、允许调整的参数和版本写入 decisions；不得为让检查通过而反改目标。
- 每个对象的尺寸轴按未旋转局部宽 X、深 Y、高 Z；位置使用相同的世界枢轴，建议底面中心。记录可核验的房间与门洞 ID、角度约定。按测量来源和项目意图确定容差；不要用固定百分数笼统宣称还原度。未指定或不能证明的值视为待核。

## 使用

模板 templates/qa-target.example.json 是故意包含错误预期的合成测试，不是项目资料，配合 templates/qa-readback.example.json 可重放。将目标字段写入已有 project.json 的 project 与 objects，勿复制一份并行真相。project.revision 绑定制作版；renderer 如填写须是实际回读标识，不是营销版本。required_parts 是最少要核对的部件类别及精确数量；material_ids 为预期的完整材质名集合，不能证明参数正确。provenance 的 size.width、position.x、rotation.z 等字段分别带 class、source、依据。只有 MEASURED 且来源登记时才计为实测目标，核对原件与比例仍需人工判断。

1. 在已审阅的批处理任务中内联对应的 scripts/blender_readback.py 或 scripts/max_readback.py，先保存另版，确认真实重开成功，再调用函数；不要动态执行来自工程的代码。脚本的 reopened 标记依赖调用者完成重开，须结合宿主回执与日志。不得把初始输入填入测量栏。
2. Blender：场景存 sr_project、sr_revision；每个登记根节点存 sr_id、sr_room、sr_model、布尔 sr_proxy，子网格用 sr_part 标类别。sr_readback(Path(STUDIO_DIR)/"readback.json") 输出根方向包围尺寸、XYZ 欧拉角、世界枢轴、槽名和部件数。只量登记的可评估网格及其非独立子件，不展开集合实例、曲线或程序化散布。旋转子件的局部包围盒可能偏大，重要异形件另以评估网格顶点和关键截面复核。
3. Max：把 sr_id、sr_room、sr_model、sr_proxy（true/false）写入 user props。保存重开后让内联的 pymxs 代码调用 sr_max_readback(dst,project_id,revision,renderer)，renderer 从实际 renderers.current 取类名。这个通用辅助仅用于无父子、未缩放、竖直且只绕 Z 轴旋转的独立节点，读取顶层材质，不自动拆部件。组合家具、代理、贴图、复杂旋转和子材质需专用回读，不能填假数据。对象模型标记是索引，不是同款证据。
4. py -3.12 -I -B -X utf8 scripts/compare_readback.py "P/project/project.json" "作业目录/readback.json" --out "P/project/qa/v001.json"。退出 1 REVISE 有实差，3 INCOMPLETE 有待核数据，2 输入错误或版本不一致，0 NUMERIC_CHECKS_CLEAR 仅表示所列检查无差异。每一项仍须完成 visual_review；未标记对象、贴图真伪、表面质感、几何穿插、碰撞、门扇开启净空不由该脚本判定。欧拉角为分轴比较，不同分解可能等价，返修前复核。
5. 按对应裁片、视角和邻景逐项签收形态/材质；暂不能判定写 UNKNOWN 与所缺依据。新版本在 project/qa 单独留档，记录修复前后数值与预览、使用的目标和回读 SHA256。所有人工判定与自动核对分栏报告。
