# 绑定前模型准备与外部Skill调度

第3环节依次调度[3A诊断](../stages/03a-asset-optimization.md)、[3B必要拓扑优化](../stages/03b-retopology.md)、[绑定](../stages/03-rigging.md)。第三方指令只负责适用的技术方法，原作保真、授权、后台执行及本Skill的QA优先。

## 外部入口与读取

| 外部Skill | 权威入口 | 调度范围 |
|---|---|---|
| asset-optimization | [上游SKILL.md](https://github.com/arjun988/blender-skills/blob/main/.claude/skills/asset-optimization/SKILL.md) | 每个新模型绑定前先做实际诊断；依据问题选择必要修整 |
| retopology | [上游SKILL.md](https://github.com/arjun988/blender-skills/blob/main/.claude/skills/retopology/SKILL.md) | 仅在计划动作的变形区域确有拓扑问题时执行；否则有理由地跳过 |

先在宿主已安装Skill目录按名称查找，读取其SKILL.md及本次操作要求的参考文件；没有本地安装时可在线读取上游文件及相对引用，记录实际来源与读取方式。网页读取不等于安装，不能写“已安装/已直接调用本地Skill”。生产记录保存读到的版本/commit（可定位时）和实际路径或URL；禁止仅写Skill名称而不读文件。

上游以MCP为主要通道；此工作区把适用操作转为后台Blender Python执行，记录实际命令与结果，不连接用户正在使用的live Blender。原文中的交互手工修整如无法后台完成，应记录真实未完成项，不声称自动重拓扑已完成。远程指令/必要参考无法读取且没有已授权本地版本时，报告缺少的具体依赖，不假装调用。外部Skill、插件、音色、模型及软件安装仍需单独授权；本次调度接入不自动安装。

## 覆盖第三方默认值

- 禁止把合并重复点、删内部面、强制封闭、应用全部变换/修改器、统一对称、材质合并、纹理重烘焙当作例行必做。开放壳体、不对称、内部功能零件可能正是学生设计；先查真实问题及动作需要。
- 不套游戏面数/LOD预算、强制SM_/MAT_改名或按固定比例减面；已有骨骼、形状键、UV、部件ID与材质引用必须保留或完整迁移。轮廓、比例、原细节、色彩、材质与机能不可擅改，不添加可见关节。
- 重拓扑只处理确需变形的区域；硬壳/扳手/灯具优先刚性控制。不要用重拓扑掩盖骨轴或权重错误，不重建一个近似角色替换原作。
- 原文件和角色库只读；在项目工作副本处理。确需改变可见设计时说明影响并取得明确授权；本环节的技术优化授权不等于重设计授权。

## 两段保真证据，不丢原作

已采用part-physics-v1的角色先读取part_physics，检查准备后仍保留其固定/自由区域、厚度、柔性布线、实际碰撞形状和后续求解条件。通过part_map保持同一部位ID；不为清理网格删掉物理表现所需结构。交接规范见[部位物理表现分析](functional-parts.md#建模前的部位物理表现分析)。

新三维绑定启用project.model_preparation为`blender-pre-rig-v1`，已有未重新绑定项目兼容原协议。模型准备本身是制作环节3A/3B，不新增CLI阶段名。

登记`prep_original`（从原作实际采集的中性身份快照）、`rig_input`（准备后工作副本）、`rest_before`（从该副本采集的绑定前快照）、`prep_report`（JSON）。源文件继续为source:*，不将优化候选替换成原作。prep_report格式：

```json
{
  "schema": "kfa-model-preparation-1",
  "source_artifact": "source:model",
  "source_sha256": "源哈希",
  "prepared_sha256": "rig_input哈希",
  "original_snapshot_sha256": "prep_original哈希",
  "prepared_snapshot_sha256": "rest_before哈希",
  "geometry_changed": false,
  "asset_optimization": {"status": "completed", "instruction_source": "实际本地路径或URL", "finding": "实际诊断/修整结果"},
  "retopology": {"status": "skipped", "reason": "实际不需要的原因"},
  "part_map": {}
}
```

执行了retopology时其status为completed，并提供instruction_source及finding。`part_map`在有parts注册表时必须覆盖全部稳定部件ID，每个值为非空的准备后几何定位说明（实际对象/区域、必要拓扑签名和区域索引）；部件ID不变。原parts作为用户确认的语义档案保持原源引用，不用新索引覆盖原作索引。绑定和动画生产者先通过part_map解析准备后的实际区域，QA核验映射；不能只在JSON写了映射却继续使用过期索引。

1. **原作→准备后**：`model_preparation_qa`真实核验原作与准备后在同姿态、相机、灯光下的轮廓/比例/细节/配色/材质、部件机能和映射。拓扑变化时不能用逐顶点相等证明外观相同，也不能只对比准备后与自身。需要实际对比视图和必要表面测量，报告范围及误差；数值不能自动证明视觉通过。geometry_changed为false时脚本还会复用compare_snapshots核对原快照与rest_before，拒绝漏报几何变化。
2. **准备后→绑定后**：既有rest_before/rest_after的基础与同姿态求值表面严格比较保持不变。绑定过程不得再次悄悄更换拓扑；rig_rest_qa和实际镜头QA仍对照最初原作。

prep_report、prep_original、rig_input、rest_before进入model_preparation_qa及rig/preview/final依赖，任一变化使旧检查失效。实际QA检查由qa.py既有review协议消费；不会因报告写completed而自动通过。QA通过前不进入生产绑定。没有局部重拓扑执行/外观证据时不得填completed/pass。
