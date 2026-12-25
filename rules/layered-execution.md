# 全局设定、动作轨与轻量镜头表

第2、3、4、5环节采用本模式时必读。第2环节输出白话梗概，以及一份`execution_plan.json`；本地编译为完整`shots.json`。**减少重复填写，不删制作信息或降低v3预演/QA要求。** 不要求额外图片故事板。

## 三层各写一次

| 层 | 字段与职责 |
|---|---|
| globals | scene_ref、actors（实际角色标识列表）、lighting（环境光/原角色自带光/必要辅助光）、cameras（相机预设→景别）；其余角色原形、规格、声音和已标定相机引用项目既有资产 |
| actions | id、start/end全局秒、actor、action、start_state、end_state、visible_result、rig_test；可选track（默认main）、target、contact、emotion、lighting。每段动作一项，可跨多个镜头；静止也可登记保持姿态动作 |
| cuts | 每镜id、start/end、camera_ref；可选focus（主要动作id）、lighting/visible_result/transition/rig_test、beat等已定义的本镜差异。景别继承相机，其他常量继承globals，不重复写九项 |

`schema`为`kfa-execution-plan-1`。spec仍是项目唯一画幅/fps/时长/声音规格，不把另一份spec塞进源计划；spec.execution_mode设`layered-v1`。

相机预设里的scale用于逻辑取景，实际矩阵、投影、正交scale和必要运动仍在已标定`cameras`资产。只有相机名称不能证明实际构图。actions中的角色、目标、状态须来自真实资产与已确认能力，不能把“推球”等自然语言当成Blender自带动作或已经执行过。

同角色同track动作不重叠，前段end_state须与后段start_state相同；推荐用稳定的状态标识，避免同义描述造成误判。并行动作使用不同track，例如main、left_hand、right_hand、lamp；是否物理相容仍由制作检查和实际QA核实。动作只在全局时间线上创建一次。切换相机不重播动作、不清空姿态、不重置持物或灯光状态。

## 编译而非反复抄写

```sh
python3 <skill>/scripts/compile_execution.py --plan <project>/video-design/execution_plan.json --spec <project>/video-design/spec.json --out <project>/video-design/shots.json
```

只读取JSON并生成任务数据，不运行Blender、不创造动画曲线、资产或QA通过。执行者仍须把动作映射到真实骨骼/物体控制器，完成实际动画。

每个镜头自动找到与其相交的动作，保存`action_windows`（动作id、原始全局起止、该镜覆盖段）。完整动作仍只存于源计划，不切成独立重播片段。编译补齐v3必需的action、rig_test、scale、camera_ref、lighting、visible_result、transition，供既有消费者继续读取。多动作且各自需要不同rig_test时，须在cut明确提供组合测试id；不能丢掉辅助动作的绑定验证来凑单个字段。

story-led-v1必须显式写cuts和beat，编译器不会生成固定景别顺序。未设layout的旧项目或fixed-v1没有显式cuts且采用eight-shot-room-v1时，编译器从权威八镜JSON生成8＋7结构、景别和机位；unit_timing可选24/28/30，默认权威预设的28秒。共用全景只生成一次，同时承接closure与establish。总时长必须与spec一致。显式cuts可调整时长。门禁按layout核对数量、组时长与共用关系；只有fixed-v1强制旧机位顺序。

首尾状态、相机和默认灯光有引用就能继承；发生实际变化时写在动作轨/本镜差异中。特殊灯光动作的说明会带入后续镜头，提示制作按其全局时序与终态延续；不因切镜恢复基础光。灯体可见发亮、照射目标与遮光结果继续按v3检查实际输出，不能只靠描述或光源数值通过。

## 与v3.0.0合并

- 原v3完整内联shots保持可用，不强制迁移已经批准的项目。
- 新轻量计划登记artifact `execution_plan`；编译结果登记为`shots`。qa.py会重新编译并逐字段核对，拒绝漏掉全局光照、动作引用、私改结果或源计划变化后沿用旧QA。
- execution_plan进入story/rig/preview/final的依赖。修改动作、全局灯光或镜头，重新编译与核实受影响结果，不批量改旧QA输入哈希冒充复核。
- 仍按“文字→实际场景与动画→完整低清动态预演→preview门禁→正式渲染”执行，预演保留实际光照/关键材质、完整镜头/fps/时长/声音模式。视觉抽样和结果证据继续由原QA规则管理，本模块不新增抽帧量或扩大豁免。
- PACELAMBS仅作为复杂表演/多主体/特殊运镜时的可选策划参考；常规项目不强制逐镜九项。独立PACELAMBS Skill的完整格式不改写，项目简表也不冒称其完整九项输出。

## 简短例子

原角色和相机均已确认时：动作a1在0—6秒内从standing转到reached，镜头1拍0—3秒全景、镜头2拍3—6秒近景。a1只创建一次；第二镜看到动作的后半段，不从standing重新开始。例子仅解释时间关系，不是实际角色设定、合格绑定或完整故事。

未支持的cuts字段直接报错，不静默忽略场景、动作或景别的额外要求；动作写入actions，常量写入globals。编译参数来自权威八镜JSON，未来预设首尾时长不一致时须修正共享计时后再执行，不允许悄悄复制共用镜头。

三维部件模式必读[功能部件协议](functional-parts.md)，actions使用part_uses；编译命令追加`--parts <注册表路径>`。注册表是唯一权威，不在计划中复制定义。编译结果保留action_ref/part_ref/capability_ref，生产者据此查part_bindings中的真实控制路径。
