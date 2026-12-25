# 可直接执行的3D绑定方案

**优先使用已有骨骼；分件模型用刚性骨骼；连续网格用自定义骨架＋自动热权重；自动权重不合适时用明确分区权重。** 都可通过本机已有Blender后台Python执行，无额外插件或云服务费。没有任何一种方法可免除原作身份与真实动作QA。

本模块为第三阶段必读。先按作品结构与故事动作选方法，再使用`scripts/blender_rig.py`；不让孩子选择技术名词。骨架坐标来自真实模型、多视图与已确认部件语义，不能按对象包围盒猜出“这是人的胳膊”。脚本不负责自动语义识别或任意网格的一键骨架预测。


## 复用机械关节：原生轴先于动作幅度

已有joints/locks/驱动/约束先从原模型读取，核对锁定轴所用的坐标系与骨骼局部坐标映射；不能根据左右位置、世界XYZ或“看起来能转”猜转轴。Quaternion关键帧可能绕过UI轴锁，写入成功不代表符合原关节自由度。先检查实际保存动作曲线，再在实际镜头看清动作与接缝；不得为扩大表演擅自解除原约束。

`scripts/blender_native_axes.py`适用于明确提供原生XYZ锁、同名骨骼映射、直接局部Quaternion动作的单自由度关节。后台Blender载入工作副本后运行，传入`--rig`、`--joints`、`--report`、`--start`、`--end`；检测锁定分量非零会退出1。原约束若使用不同坐标系，应先明确转换；不支持的驱动/NLA/约束/新版动作接口会拒绝，执行者须补匹配的真实求值检查，不据此删除角色能力或取消约束。将适用检查接入实际渲染前预检，并用真实旧失败/新修复回归；报告不是视觉验收。

轮式移动还须从实际轮轴、轮脚姿态推导地面滚动方向、测量原轮半径，再用有符号路程核对转角；本片局部方向、半径、旋转角度不得成为其他角色默认值。

## 方案与适用范围

| 方案 | 适合 | 本Skill如何直接采用 | 限制与失败处理 |
|---|---|---|---|
| 复用已有骨骼 `reuse` | 已有可用骨架、权重的模型 | 指定现有armature，核对全部角色网格确实受控；保留控制器、权重、动画，不重绑 | 现有控制器、驱动、IK须用原控制方式测试；新动作若超出能力才补控制 |
| 分件刚性骨骼 `rigid` | 机器人、积木、机器、小车、独立翅膀/硬壳 | 每个现有网格对象的全部顶点给对应骨骼100%权重；隐藏骨架；原对象与变换不变 | 不适合需要软弯曲的连续皮肤；不拆网格、不新增可见关节。整件刚性运动仍需检查接缝/穿插 |
| 自动热权重 `auto_heat` | 有足够拓扑、需弯曲的连续皮肤，骨架位置明确 | 创建匹配原作的骨架，用`ARMATURE_AUTO`计算权重，归一化现有变形权重，检查零权重/异常权重和真实变形 | 重叠、细小/贴近部件和复杂几何可能错误；失败不自动重拓扑、改比例或删部件，换明确权重或修原骨架 |
| 明确分区权重 `explicit` | 不规则小怪兽、触手、少肢/多肢角色、自动热权重失败 | 同一自定义骨架；按真实顶点索引写骨骼权重，逐点校验覆盖与归一化。一个网格可给多个骨骼，也可混合软硬区域 | 执行者先定义分区与过渡；仅按空间最近骨骼容易串到相邻肢体，不能当成语义分区 |
| 骨骼包络权重 | 简单长条、尾巴、触手的初始权重草稿 | Blender支持`ARMATURE_ENVELOPE`；本版本没有将它接入主适配器 | 影响体积会覆盖邻近部位；不是自动热权重的等价替代，未实测不宣称本Skill已支持放行 |
| Rigify | 需要成熟IK/FK控制的人形、四足或模块化多肢骨架 | 已安装且版本兼容时可生成控制骨架；匹配原模型的metarig，另行完成蒙皮 | 本次未安装/实测，不是默认直接路径；Rigify只自动生成骨架与控制器，不替你完成网格蒙皮。缺插件先按安装规则询问 |

刚性模式不是物理模拟；FK/IK是控制方法，不是另一种蒙皮算法。已有物件可用原父子层级或约束驱动时也不必加多余骨骼；需要统一可导出骨架时采用本适配器的刚性模式。

## 执行计划

在项目`rig/plan.json`记录：schema、mode、完整角色collection、armature名称、全部mesh对象名称、骨架世界坐标、骨骼父子关系、rigid映射或explicit权重、max_influences、静置容差、测试姿态。先确认原作和概念已经通过第一阶段。

```json
{
  "schema": "kfa-rig-plan-1",
  "mode": "rigid",
  "collection": "Character",
  "armature": "CharacterRig",
  "meshes": ["Body", "Wing"],
  "bones": [
    {"name": "root", "head": [0, 0, 0], "tail": [0, 0, 1]},
    {"name": "wing", "head": [0, 0, 1], "tail": [1, 0, 1], "parent": "root"}
  ],
  "rigid_map": {"Body": "root", "Wing": "wing"},
  "max_influences": 4,
  "rest_tolerance": 0.000001,
  "tests": [{"id": "wing-flap", "bone": "wing", "rotation_degrees": [0, 25, 0]}]
}
```

示例仅说明结构，不是任何真实模型的骨架或角色设定。`head/tail`使用世界坐标；骨架对象新建于单位变换，骨骼以父先子后列出。原模型不要求套T姿势、不改世界变换、不应用几何缩放。测试旋转为骨骼局部XYZ欧拉角，数值由故事动作和骨轴确定；不可直接套示例角度。

- `reuse`不需要bones/rigid_map；armature须真实存在且控制全部mesh。已有姿态与动画保留，脚本只临时测试并恢复；中性基准需执行者事先准备。依赖自定义控制器的rig可设置tests为空并标待QA测试，不能因此判动作通过。
- `explicit`需要`weights`对象，结构为`{"MeshName":{"0":{"root":1.0},"1":{"root":0.3,"wing":0.7}}}`，覆盖每个网格的所有顶点索引；每点权重和为1，名称必须是实际骨骼。生成分区时依据实际连接/语义，不改几何；材料分区仅作为线索。
- `auto_heat`用同样bones创建骨架；只在没有既有Armature修改器、动画或冲突权重时用于新绑定。失败返回原始工作文件重新选择方案，不在半完成现场继续叠加修改器。
- 混合刚性/软体角色可用`explicit`表达：硬部位单骨1.0，软部位多骨混合；不得将多个互斥绑定重复叠加在同一网格上。

## 后台调用

```sh
<blender> --background --disable-autoexec <working-copy.blend> --python-exit-code 1 --python <skill>/scripts/blender_rig.py -- --plan <project>/rig/plan.json --output <project>/rig/character-rig.blend --report <project>/qa/rig-build.json
```

输入应是项目工作副本；输出必须是新文件，禁止覆盖输入、既有库或其他文件。脚本不自动下载依赖；绑定结果默认不打包外部贴图，引用外部资源时保留可解析路径。出错退出不保存半成品；重新读取工作副本重试。

适配器会拒绝遗漏角色网格、已有骨架被重复绑定、骨名冲突、零长骨骼、非有限坐标、未覆盖顶点、超影响数、静置基础签名或实际求值形状变化。采集器与绑定脚本共同使用同姿态求值表面对比，不能只比较基础网格哈希。报告包含模式、源/计划/输出哈希、覆盖统计、实际中性最大偏移及测试姿态的数值响应，**不包含自动视觉通过**。临时姿态测试后恢复原始状态，导出的rig保持基准状态；正式动作片段仍按shots制作。

将项目`rig_adapter`设置为`blender-native-v1`，并登记`rig_input`（绑定源工作副本）、`rig_plan`、`rig_build_report`、`rig`。qa.py核对报告与真实源文件、计划、绑定文件的哈希一致，连同其余绑定证据一起纳入QA依赖。不得把数字响应称为完整动作验收。

## IK与控制层

需要脚底贴地、手抓物或触手目标控制时，在已合格蒙皮上追加IK：指定末端骨、有限chain_count、真实目标与极向目标；默认关闭拉伸，检查弯曲方向和极值，再测试锁足/持物。可用`pose_bone.constraints.new('IK')`配置，不改变原网格。此版本适配器只直接执行FK姿态测试，IK需按真实骨架编写并实测，未完成时不得声称已经具备IK控制。

## 道具接触与完整角色表面

### 开口碰撞面与封闭体分别判定

眼皮薄片、叶片等开口表面的最近法线点积没有通用的“体内”含义：位于法线背侧但远离表面的点，不能仅因此判为穿入。实际消费者须将这类对象与封闭身体、头部、完整眼球等体目标分别登记；封闭体保留适用的内部／有符号距离检查，开口面保留真实三角面接触／相交检查。开口面不自动继承宿主皮肤允许根部插入的例外，须按真实固定关系检查完整相关薄片，包括固定根部。不能直接删掉眼皮目标或关闭接触检查来消除误报。

修正消费者时，用原生“远离开口面的背侧点／薄片”确认旧误报被消除，同时验证自由端穿面、固定根部穿面及真实封闭体内部仍会被拒绝。误报与真实失败分开记录；修正开口面分类不撤销同时发现的身体／鳞片真实穿插，也不代替角色动作与实际画面验收。项目中的具体网格、尺度和失败点只留项目。

坐姿等接触同时核验支撑与不相交：单一对象的最低Z、座面内部区域的竖直间距或画面中看似贴合，均不能代替完整关联角色与道具实际求值曲面的检查。四肢及座面前沿／圆角等真实结构须纳入适用的曲面相交或接触距离测量。修正接触轨迹后，按该项目已有时段／门槛复核过渡与落稳，报告实际覆盖范围；局部通过不冒充全段通过。尺度、余量和坐标只留项目，不设为其他角色默认；视觉QA仍沿既有每镜一帧范围。

叶子、帽子等道具落到角色头顶、肩部或其他部位时，先依据原部件表与实际层级列全角色关联的可见几何，包含分离的头罩、面片、衣服和装饰。不能把名字含`BODY`的单对象当作完整角色，也不能只检查躯干支持就声称没有被头罩遮住。以当前姿态的实际求值表面定位支撑与遮挡；骨骼锚点用于辅助定位，旧世界坐标或轨迹重定向不能代替真实表面复核。原角色几何及眼脸保护区继续保持。

接触、遮挡和实际机位可读性分别检查：有支撑不等于镜头里看得见，物体在画框内也可能侧薄、同色或被其他原部件盖住。按当前角色尺度、道具和镜头建立适用的数值预检并接入实际生产消费者，用已知旧失败确认会拒绝；具体坐标、网格名单和阈值留项目，不套作其他角色默认。实际视觉仍遵循既有每镜一帧范围，不用测量替代抽样，也不增加固定多态或多帧检查。

### 过渡细化读取真实固定字段

固定／自由分界缺少实际网格边时，从当前顶点字段与实际三角面插值求出原分界，不能把名义深插比例直接当成它的位置。新增过渡边须对齐原字段切点，保留旧点的材质UV、固定字段及原自由区；以旧字段重放或可证明的UV场比较验证没有扩大排除范围。只有新增字段边仍会穿皮时，实际修改其几何贴合并检查真实求值曲面，不能通过加深固定区掩盖原自由段。新增边界点的原生固定权重、封闭壳和后续静置模拟分别验证，模板数学通过不等于模型或布料通过。

按点传递模拟位移时，求解壳沿分界细化不代表显示壳也已对齐。检查实际求值显示三角面；跨越分界的面会在固定点不动时仍拖动插值分界轮廓。生产装配前拒绝这类未对齐显示输入，沿原真实三角面补边并保留原表面、逐角UV和法线；不能扩大固定区域。用实际旧输入的固定点零误差／轮廓非零误差证明旧检查漏项，再验证新轮廓固定且自由段仍响应；该局部连接测试不替代完整角色模拟与动作验收。

固定边界的排布、保护区和模拟消费者使用同一实际字段判定：已固定的分界点不能因名义阈值的包含关系被误算为自由点；不允许插入的完整眼球等目标仍检查完整附件，不能继承固定根部豁免。新增点的插值地址只作来源记录时，不把它无条件当成新的有效宿主UV。以实际旧无效地址确认默认查询仍拒绝，核验自由域没有扩大或缩小。

在接近薄片间隙的原生浮点精度下，代数等价的插值也可能因中间乘积舍入制造新接触。优先用局部差值插值等经过验证的稳定计算，回读原生求值点并复核真实接触；用同一旧接触与修正后的保存文件验证，不扩大碰撞忽略距离或修改原分界。

### 局部优化分别保护接触子类

鳞片、羽片等存在固定／自由区域的附件，局部调整须分别记录自由段对皮肤、自由段对邻片固定区、自由段对邻片自由段，以及封闭实体内部包含。整体邻片接触对减少，不能放行某个子类新增失败；原先碰到他片根部的接触，变成两个自由段相交，仍是新增的自由段问题。实际拟合消费者保存并比较各子类的关系集合，不只比较合并总数。

以真实保存模型回放已出现的子类转移，验证修正后的消费者会拒绝；撤回相关局部修改，若后续修改依赖它们，再按实际几何撤回依赖修改。对最终保存文件重新做完整关联表面的同口径检查，不能用局部探针或总数下降冒充全局通过。零件数量、具体关系、距离和回退名单只留项目；原有根部插入宿主的例外不得扩大到邻片自由段。

## 实测与证据边界

### 行走与观看的行为逻辑

#### 地面反作用力动力链

用户明确要求（2026-12-18）：在地面上活动的生物，动作来自身体和地面的相互作用。人用脚蹬地，地面把力还回来，再经过小腿、膝盖、大腿传到骨盆，然后才到躯干、头和上肢。动力链的起点是当时踩实的那只脚。

做站立、重心转移、走、跑、招手、转身等地面动作时，按这个顺序：

1. 先确定支撑脚。两只脚不同时发力时，至少一只脚的足底贴在支撑面上；这只脚担任支撑的整段时间里，足底接触点停在原地。
2. 身体的下蹲、升起、前移和左右转移，都由支撑脚蹬地、支撑腿屈伸之后产生。骨盆和根节点跟着这条腿走。
3. 另一只脚只在已有支撑脚踩实之后抬起、向前落下，并在换支撑前与原支撑脚有一段同时踩实。
4. 手臂、头和尾巴接在这条链后面，作为平衡和跟随。它们不把身体从支撑面上带起来。

动作样片、绑定动作测试和关键片段预演，在登记为动作证据之前先做这件核对：独立重开保存的动画，看求值后的足底网格。支撑段的最低点贴住支撑面，接触点的水平位置在该段内保持，角色在地面上活动的每一帧至少保留一个支撑接触。故事明确要求的跳跃或飞行可以有腾空，腾空前要有蹬地，腾空后要有落地。

骨盆或根节点先在空中位移、双脚被拖离或滑过地面的片段，不能作为动作测试通过，也不能进入预演。步长、离地高度和接触容差按该角色的尺度留在项目里，不写成所有角色的默认数值。

用户偏好（2026-11-24，正式项目）：短腿及 mini 造型可提高步频和前进速度，以小步快走保持轻快，避免显得缓慢迟钝。步幅仍小；具体速度按镜头距离和节奏确定，不套用统一倍率。调整时同步重定时根位移、脚步、身体与摆臂，并在实际预演核对落脚、滑步和起停；不能只加快根位移或只加快腿部。资产能力演示的慢速不作为正式影片默认速度，既有测试不因此重制。

人形角色的关节按[人形关节结构](character-modeling-by-type.md#人形关节结构强制)执行。早先“整条腿没有膝盖”的做法只适用于没有归入人形的刚性组件；已经归为人形的角色，走路、跑和蹲必须用髋和膝分开驱动。

### 移动速度与平移距离

当故事或用户要求慢走、中速蹦跳、快速奔跑等移动层次时，分别界定肢体周期与实际世界平移速度，写清每段时长、行进距离和平均速度；不能用片段播放倍率代替平移设计。由保存场景的真实求值位置计算水平累计路程及速度，转弯累计路径长度，不用起终点直线距离。段间差距依本片意图定义，不把某片的倍率、米/秒或比例设成其他角色默认。

可用 `scripts/motion_speed.py --measure 实测.json --spec 本片速度要求.json --out 报告.json` 检查速度层次。measure含fps与frames列表（frame、position），数据须来自独立重开后的真实求值／有效原生动画曲线，不直接拿生产计划充作实测；spec.phases列id/start/end，min_adjacent_ratios逐项对应相邻段最低速度比。报告只证明平移数据，不证明脚步自然或观感。实际渲染入口消费同一工件SHA绑定的检查；用已发生差距不足的旧动画确认消费者拒绝，再验证修正版。

跟拍会抵消主体在画面中的平移。摄影须让观众能借固定景物看见速度差异，可采用可比固定机位、保留背景参照的跟拍或其他本片适合的方法；不强制统一镜头数量。实际预演核对移动快慢、步频/腾空/落脚与位移配合，保留脚部可见的必要机位，不能以世界速度数值合格冒充画面已表达。修改速率后重新核验机位、遮挡和预演，既有角色网格、绑定与冻结动作库不随之获得修改授权。

按原模型真实正面、足底和关节坐标检查动作意图：向前行走时身体朝向、实际位移和步态应一致；转向先有可辨的转身与重心衔接。倒退、侧步和坐下前的短后撤只能在故事明确安排时使用，不能把根节点朝后平移当正常前行。脚底接触与滑步结合实际动作数据核对，不能只看根节点在移动。

“看见、观看、回应”须落实人物头身朝向、目标位置及必要遮挡关系；不能让人物背向目标却表演已看到，也不能为了所有角色同时正脸对镜头而取消真实观看关系。原角色若有独立头部转动，应检查头部实际方向，不能只用身体方向判定。无对白观察者可侧身或背向镜头看目标，保持原五官造型。

预演前将当前故事适用的位移—朝向、视线—目标检查接入实际生产预检，使用求值变换与动作意图，明确合理后撤/侧步等例外。用已知错误场景确认会被拒绝；阈值、局部正面轴与检查时段留在项目，不能将Yellowmax某镜坐标套作通用默认。仍按既定每镜一帧做视觉抽样；静帧和几何保真均不能独自证明行为逻辑正确。

本模块四种直接模式须在本机Blender后台分别测试：静置形状不变、部件/顶点随正确骨骼运动、恢复基准、输出可重新打开；并测遗漏网格、非法权重、已有绑定与输出覆盖会被拒绝。项目QA记录当前工具版本与结果。合成夹具验证适配器行为，不代表所有用户角色绑定都能成功，也不能代替原角色实际镜头的视觉检查。

## 官方依据（2026-11-16核查）

- [Armature Deform Parent](https://docs.blender.org/manual/en/5.0/animation/armatures/skinning/parenting.html)：自动热权重/包络权重及需修权重的限制。
- [Object Operators](https://docs.blender.org/api/current/bpy.ops.object.html)：`parent_set`与`ARMATURE_AUTO`等接口；实际兼容性以本机4.5.13实测为准。
- [VertexGroup 4.5](https://docs.blender.org/api/4.5/bpy.types.VertexGroup.html)、[ArmatureModifier 4.5](https://docs.blender.org/api/4.5/bpy.types.ArmatureModifier.html)：显式权重和骨架修改器。
- [Rigify Introduction 4.5](https://docs.blender.org/manual/en/4.5/addons/rigging/rigify/introduction.html)：控制骨架生成与蒙皮职责分离。
- [IK Constraint 4.5](https://docs.blender.org/manual/en/4.5/animation/constraints/tracking/ik_solver.html)：目标、极向、链长和拉伸参数。

## 关键帧角色的环境避让

绑定/关键帧角色不会因为桌椅加了Collision或刚体属性就自动停止或绕开。先根据真实网格规划站位、可达域、路径及完整机械臂扫掠范围，按该片的输出时段检查角色与桌面/桌腿/椅背/柜墙等实际求值表面；用改路线、停靠点或手臂轨迹修复，再复查。包围盒可作快速排除，不能单独当作实际表面间隙证明；换机位遮住失败也不能放行。脚底等预期接触与禁止穿插分别检查。

只有实际采用刚体、布料、软体等模拟并需要碰撞响应时，才对参与对象按功能部位协议配置相应碰撞表面。打包贴图/字体等依赖属于资源完整性，不等于启用碰撞；不为关键帧动画给整场环境统一挂碰撞属性。项目渲染前预检绑定真实scene/plan SHA并拒绝失败或过期证据。

环境与多角色避让修改后，可先用本片明确的风险姿态/边界帧做少量快速数值预检，尽早拒绝已知穿插，再执行已要求的完整轨迹覆盖。快速通过不替代全段证据；包围盒仅作保守排除、按需构建实际BVH或批量矩阵计算等优化须保持同一实际网格/帧范围，并用已知失败验证仍被拒绝。

## 布料静置网格的实际三角化

用四边形两个三角面的法向判断静置折叠时，消费者必须读取该求值网格的 `calc_loop_triangles()` 结果，不能固定沿顶点0—2对角线切分。合法凹四边形在不同循环起点下可能被固定切分误判；实际三角化一致性也不能单独证明没有自交、片间穿插或模拟稳定。改动检测器时，以循环顶点顺序变化的合法凸/凹面与蝴蝶面、塌边负例验证，并确认项目既有真实失败输入仍在创建布料/缓存前被拒绝；数值阈值和项目网格留在项目。仍须完成适用的实际接触、动态和视觉检查，不用更换检测器放行已知失败。


## 展平参数域的点内判定

在展平的 UV／生长参数域内查找源三角形时，不以脱离域尺度和浮点精度的极小最近距离阈值单独判定越界。可用原生垂直射线命中及重心坐标等可靠点内方法；域外无命中仍须明确拒绝，不把点夹到边界或改成最近身体投射。修正实际消费者，并以已出现误拒绝的真实内部点和真实域外负例验证；命中后仍须核对原生 UV、宿主表面及根部位置。点内回归只证明包含判定，不证明鳞片排布、覆盖、静置接触或动画合格。项目的具体坐标、精度与尺寸保留在项目。


## 三维宿主表面的参数回写

鳞片、叶片等母版的生长根部以作者保存的原生 UV 根点、源参数或已确认锚点为准，不假定网格一定含有规范坐标 `(0, 0)` 的顶点，也不把最近的轮廓顶点当作真实根部。原生参数存在时先核对其来源、宿主和实际 UV 域，再用于位置与生长方向的推导；参数缺失或落在域外须明确拒绝，不能改用最近身体投射或夹到边界。修复消费者时，以确实没有零坐标顶点的原模型执行实际根部解析，并验证缺失元数据和真实域外负例；根部解析通过不等于排布、接触、覆盖或动画合格。

单片试件通过不等于批量原生 UV 绑定和厚度生成后的几何通过。生成器须在实际批量求值后复核新增片与真实宿主、完整眼球及其他片的接触；若最终求值暴露先前预测漏检，应在保存前淘汰或修复实际问题片，并同步根部记录、数量及生成输入，不能只扩大坐标误差容差。以真实漏检片和同批正常片验证实际消费者；淘汰后仍需独立重载检查保留几何、全身接触和覆盖，不能把局部检查当成整模验收。

将原生 BVH 命中回写为宿主 UV 时，在真实源三角形平面上求重心坐标，并核对权重和、包含关系及离面残差；不能把带离面分量的三维坐标变换结果直接当平面权重。域外点、过大残差或无有效源地址仍须拒绝，不靠 UV 夹边填补空缺。修正实际消费者并用已出现失败的真实命中、域外点和退化三角形回归；距离容差留在项目。

需要用细分后的宿主位置场贴合薄片时，比较通用点属性插值与该网格实际原生几何细分结果；二者不一致时使用与预期几何相符的位置场。只修输入地址或细分不等于叶片已经无折叠、无自交或完整覆面；布料创建/缓存前继续执行实际静置和接触检查。


## 薄片母版的等比厚度与实体接触

同一有厚度母版按比例复制时，把 Solidify 等后置壳厚纳入实际求值检查，不能只缩放中面或模板坐标而让小尺寸保留大尺寸壳厚。按原作与项目的缩放语义核对实际前后表面距离；不以更改参数配置代替原生求值证据。

中面边线未穿过对方三角形，不等于圆润、加厚后的实体已经无接触问题。检查实际求值壳面，包含适用的共面正面积重叠；用“被包含的共面三角形”负例确认边线检测漏项会被拒绝，并保留共享边、分离平行面等合理反例。根部固定/插入宿主的规则与自由端接触分别处理，不能通过抬离根部、忽略已知相交或任意削薄来冒充通过。尺寸和距离容差留在项目；静置通过仍不替代覆盖、原作外观及动态验收。

多对象角色的薄片/覆鳞同时接近头、身体等独立表面时，实际接触消费者检查所有已提供且相关的皮肤，不限于每片自身的绑定宿主；按当前帧复用真实求值皮肤 BVH 可以减少重复构建，不能减少检查范围。用已知“自身宿主未穿入、相邻部位却穿入”的真实输入确认会拒绝；未完成这项检查，不把局部宿主通过写成全角色接触通过。固定根部的既定插入范围与自由部分分别判定。


## 沿表面回溯根部与生长方向

在薄片补洞或根部定位时，向上游移动根部与向下游生长是两个不同方向。表面路径函数若返回实际行进切向，负距离回溯返回的是反向切向；须恢复平行传输后的生长方向，再构造薄片，不把反向行进切向直接作为其生长方向。零距离保持原切向。实际消费者用原生曲面上的往返测试确认：根部地址不变，修正切向能回到目标，旧反向切向会远离目标并被拒绝。仍分别核验实际薄片覆盖、全部相关宿主与相邻薄片接触；方向回归不代替这些检查或外观/动态验收。

## 薄片固定根部的碰撞范围与内部寻址

固定/嵌入区从布料自碰撞中排除，不代表它可以从其他薄片自由端的碰撞目标中消失。按实际功能分析检查自由端与邻片根部、自由端与自由端及所有相关皮肤；可通过适当的根部碰撞代理、有效碰撞边界或其他经过实际验证的方法实现。根部自身不得被模拟抬离宿主来消除问题。真实实体接触检查须保留相交三角形双方的生长进度/部位，以已知自由端穿入他片根部的原生失败帧确认仍会拒绝；代理存在或求解器开启自碰撞不等于动态通过。

若用物理缓存复现失败，先验证实际求值网格确实消费了缓存位置，并与记录的根部误差、自由端响应及原接触失败一致；不能只比对解码数组。形态键等前置变形仍可能覆盖手工写入的网格坐标，未匹配实际失败前不据此诊断。

大量薄片的内部唯一寻址图不必使用很大的UDIM坐标范围；当不需要保留UDIM语义时，可同步对源/目标地址施加同一仿射缩放，以控制空间索引范围。保持原宿主UV和真实几何不变，核验原生采样域有效、实际静置位置及根部地址；先定位真实性能热点，再记录实际耗时，不能把归一化、索引优化或单帧通过写成完整物理/动作通过。具体布局、缩放因子与参数仅在项目维护。


## 原生模拟合并后的真实对应与固定边界

精简物理代理前，分别核验实际显示壳、碰撞壳及其运动映射。中性时用增量传递保留原形，不能证明简化碰撞壳覆盖了显示壳的弧度或边缘；须测量显示点与代理插值表面的残差。没有经过验证的保守碰撞包络时，使用实际原生壳面作为碰撞输入，并在创建模拟前核对完整点身份、三角面及点映射。输入消费者应能拒绝已发生“代理无相交、显示壳相交”的旧简化输入，同时接受其真实完整壳面对照。

实际运动失败时，在同一失败帧保存显示壳、求解壳、实时目标及原生固定权重，先比较二者的相交与片根误差。求解壳无相交而显示壳穿插时，先修复包络或映射，不仅调高布料刚度、质量或迭代次数。仍以完整角色的实际运动和显示壳接触验收；完整输入或局部诊断不等于动态通过。

多个网格经 Join Geometry 等操作合并时，不假定输出顶点按对象列表、创建顺序或连接顺序排列。合并前给实际点赋唯一身份，合并后读取真实身份→索引映射，核验恰好覆盖完整点域，并逐点比较模拟目标与原始求值几何。中性时 solved−target 为零，即使索引错误也可能通过，不能作为对应正确的证据；以已知错位输入或受控错误索引验证实际消费者会拒绝。真实点身份和目标对应必须在进入耗时模拟/缓存前通过。

布料对象碰撞按实际引擎的固定标志及三角形判定，混合固定/自由角点的面并不自动非法。Blender4.5原生对象碰撞已跳过全固定面；自碰撞保留固定面与其他自由面的配对，跳过双方全固定或共享顶点的配对，并在应用碰撞位移时跳过固定顶点。不得一律拒绝混合面或扩大排除带到所有含固定点的面，从而让近根部自由段失去皮肤碰撞。缓存前读取真实输入权重、拓扑与所选排除组，核验每个需响应的自由顶点有实际可用的碰撞面、固定根部误差及邻片根部仍可接触。部分权重或其他版本先核实其原生固定标志语义，不套用二值假设。

所用原生引擎若已能让固定根部成为邻片自由段的自碰撞目标，应先验证该路径；另加包含本片根部的外部碰撞代理可能失去原生共享顶点排除，产生额外自身排斥，不能仅为保留根部目标而默认重复添加。实际小型固定片/自由片正反例与角色全几何接触继续分别验收。依据：[Blender4.5 collision.cc](https://raw.githubusercontent.com/blender/blender/blender-v4.5-release/source/blender/blenkernel/intern/collision.cc)。

中间面与实体壳分别验收；中间面也须检查有正面积的近共面重叠，不能把开启 Solidify 作为共面检查的条件。保持既定根部插入范围、自由区与所有相关皮肤的真实检查，不以某层检查通过取代另一层或动态验收。


## 长缓存前的静置平衡检查

耗时布料缓存前，使用角色实际形状和求解拓扑，先跑至少四个连续的静置帧。实际禁用重力和所有外力权重，冻结或移除该测试的动作输入，并逐点核验目标几何确实不动；保留拟使用的碰撞和材料设置。记录真实自由段漂移、固定根部误差、有限性、实体接触及所用弯曲模型。初始几何无相交、根部误差小或已选某预设均不能替代该动态平衡测试。漂移超过该资产按最小物理间隙／细节尺度确定的容差时，先修复拓扑、初始层间间隙或求解设置，不进入长缓存。

Angular与Linear是不同的原生弯曲模型，不能假定相同数值代表相同材料；按实际形状做匹配对照，不把某项目中Linear更稳的结果设为所有作品的通用默认。可比实验须明确外力、动作、弯曲模式、自碰撞、内部尺度、质量与间隙，不以同时改多项的试验断言单一因果。固定权重的原生判定也须按版本核实：Blender4.5使用 `pow4(weight)>=.999`，而非权重大于0.5；碰撞排除组中任意正权重即可能排除，不能套用0.5阈值。

真实消费者须拒绝已观测到的静置大幅漂移，再用稳定的实际数值对照验证检测有效；无外力及目标静止的证据缺失时不冒称完整平衡检查通过。静置通过仍不等于运动、碰撞响应或作品外观通过。

## 细小实体的相交精度与内部包含

小尺寸鳞片和叶片须采用与几何尺度相称的三角形相交精度；原生射线函数的固定行列式阈值可能漏掉毫米级三角面。消费者先平移、统一尺度归一化，或使用可靠的双精度计算，并用同一相交构型在不同尺寸下的正反例确认一致。

覆盖查询也遵循同一精度规则：远距离相机射线漏掉细小封闭面时，保持原相机射线、实际求值几何、有限距离及原材质／解剖资格不变，先将射线裁近真实包围盒再作归一化双精度复核。用实际旧漏命中和移走／错开薄片等真实未覆盖负例验证，并接入最终覆盖消费者；不能因原生漏命中反复堆叠补片，也不能以放宽掩膜代替修复。

封闭薄片另查自由部分是否包含在另一片实体内部；表面边线无相交不构成完整无穿插证据。采用实际封闭求值几何与稳健点内判定，检查双方方向并保留生长进度、深度及固定与自由区域。补片候选也消费同一规则，不在已知坏几何上继续调物理参数。用真实旧漏检输入及分离对照验证门禁；修正揭示历史漏检时撤销受影响结论。修复保持原作造型、五官保护区与根部固定规则，不能靠任意削薄、扩大忽略区或删除要求放行。


## 自由部位与宿主的实际面接触

贴附鳞片、叶片等薄片的自由部分，除顶点内外外还须检查实际求值三角面与真实宿主表面的穿越；顶点都在皮肤外不能证明面片没有穿过曲面。固定的生长插入带按同一原生进度／权重边界裁切后，仅豁免其真实固定范围，不把整个混合面自动排除。完整眼球等不允许插入的目标保持全片检查。

皮肤距离容差须与资产单位、厚度和数值精度相称，不能把已证实的埋入当作零穿插；必要时用多方向点内判定区分真实包含与近点法向误判。补片候选和整模消费者均执行对应规则。曲面贴合应保持既定形状、母版、UV与根部，按需要在实际宿主采样前提高局部求值精度，并核验原有锚点与实际结果；普通几何细分不等于已重新贴合宿主。用真实旧漏检输入验证门禁拒绝，撤销受影响旧结论。静态通过仍不替代覆盖、原生物理、动作和外观验收；项目数值阈值与个别鳞片调整不提升为全项目默认。


## Same-frame control for action-response diagnostics

When procedural breathing, frame drivers, inertia or simulation are present, peak-pose displacement from frame 1 alone does not prove that the assigned action affects the mesh. The actual numerical consumer must evaluate action-on and action-off states at the same target frame with the same initial controls and properties, record the assigned action slot and evaluated mesh difference, and check neutral restoration. Preserve the normal frame drivers in the no-action control. An Action name or nonzero between-frame displacement is insufficient.

When simulation history affects the result, use equivalent initial states and cache conditions; otherwise record the comparison as unverified. This diagnostic establishes only actual geometric response to the action, not continuous simulation, contact, identity preservation, test-media or visual acceptance. Withdraw action-specific claims from confounded old diagnostics and verify the corrected consumer with the real old input and same-frame control. Keep project amplitudes and units project-specific.


## Stored boundary precision before native simulation

When the actual mesh already contains a fixed/free boundary row, derive the solver cut from the stored field representation and validate it against the actual fixed group. A nearby epsilon-expanded threshold can cut a second row beside that boundary, producing tiny interpolation edges that collapse when stored in the native solver mesh. Preserve original render points, progress values and the intended fixed region; do not enlarge the exclusion band. Verify the actual mesh after the chosen internal-scale conversion, not only double-precision temporary arrays.

Use the real old input to demonstrate rejection of collapsed slivers and compare the corrected actual native mesh, original pin classification and closed-surface integrity. Such topology proof does not establish Cloth equilibrium, contact, motion or artistic acceptance. Keep project cut values and internal scale in the project.


## Consistent eligibility for individual contact subtypes

When a local repair may retain existing intersections, candidate and whole-mesh checks must use the same eligibility for each independent contact subtype. An existing free-to-whole intersection does not justify skipping a containment check that the whole auditor performs when free-free faces are clear. Preserve all applicable skin, full-eye, free-free, free-to-whole and closed-containment checks.

Verify the actual consumer with the real saved failure, including a case that retains an old free-to-whole relation but adds a newly contained free sample without a free-free crossing. Revert offending edits and any dependent fits, then rerun the complete saved checks. Do not promote a candidate merely because aggregate contact counts decrease.


修复收益同样按独立接触子类计算。消除自由端之间的穿插、但仍保留原有自由端对邻片根部接触，是有依据的局部进展；不能因合并邻片计数不变而误拒绝。保留各子类与有向包含关系的新增失败检查，不以承认局部收益替代完整零穿插要求。用真实保存前后模型中此类关系变化验证旧评分会误拒绝、新评分能识别，不能只测试总数下降。


## Native subdivision preserves source fields

When refining a warped quad cage, carry source height and other scalar/vector fields as named attributes through the actual native subdivision. A bilinear quad midpoint need not lie on either old tessellation triangle; nearest-triangle reconstruction can reject valid refined points or change their intended fields. Preserve and verify the original points and fields explicitly.

For a new host address, compute closest-point barycentric coordinates on the selected actual host triangle from the original query in sufficient precision. Do not extrapolate UV from a rounded BVH hit outside a tiny triangle, or clamp a bad UV into the host. Keep locality, host, fixed/free-field, full contact and saved-model fidelity checks. A successful local refinement does not waive new neighbor contacts, coverage, physical or visual acceptance.

Verify the actual consumer against the real warped-quad reconstruction failure and valid native-interpolated result before reusing it. Project coordinates, tolerances and diagnostic mesh names stay in the project.


## Geometric probes promoted into visible assets

A temporary geometry probe is not a complete visible asset. Before its mesh is used in production, copy and verify all source corner UV layers, material slots, polygon material assignments and smooth/sharp shading in addition to point fields, weights and geometry. Native subdivision must carry the source UV field explicitly where needed and restore actual corner UV; a geometry-only subset helper must not silently become a production-asset constructor. Keep the real missing-UV/material candidate as a rejection witness while repairing the consumer, then verify the saved repaired model against the source.

Do not assume every live attachment node group stores the same diagnostic attribute. Validate the actual UV sampler Is Valid outputs in an unsaved private instrumentation copy when the source group does not store them. Restore all original groups and data afterward, confirm real bad-UV input is rejected and restored input succeeds, and retain saved geometry/material identity checks. Never turn a missing field into unconditional success.

## Closed-containment rays cover the actual target

Derive ray extent from the actual target bounding box so the ray exits it. A fixed distance chosen for small leaves can miss containment in large armor or a head. Keep ray origins in sufficient precision and scale the post-hit advance to the normalized BVH resolution; exhausting the hit budget is ambiguous, not outside. Exercise the real consumer with small and large closed targets, inside and outside controls, and the demonstrated old failure. Re-audit both saved source and candidate with the same query scope before comparing contact changes. Record newly detected pre-existing problems as unresolved; do not describe them as new modeling regressions or as already repaired.


## 资产记录的原生数据块依赖

对象自定义属性里保存 Text 等数据块的名称字符串，不会建立资产库依赖。需要随对象复用的根部／控制记录，保存实际 ID 引用，消费者先解析该引用；名称仅作兼容索引。保存或追加后须真实回读记录内容。旧文件缺记录时，先用当前几何的原生字段与既有制作记录核对，不直接套用同名旧记录；浮点字段按实际存储表示比较，不能误把序列化舍入当作尺寸变化。

修改保存消费者后，用真实后台库写入→对象追加回归验证字符串旧路线会丢记录、ID依赖新路线能保留；仅写入 Text 文件或恢复名称不证明对象追加时已带回依赖。已有模型的缺失记录须另行修复，不把新生产者通过写成旧资产已修好。


大量结构化记录写入原生 Text 时，避免将大 JSON 压成一条超长行逐字符插入；可用分行 JSON 与 `Text.from_string`。先以实际进程采样定位热点，再比较同一批真实记录的解析结果和写入耗时；小样用时不外推为整套资产的性能倍数。保存后仍核验记录及原几何，格式改进不等于旧资产数据已补齐。


## 小于概览像素的局部替换

细小补片的范围接近或小于概览采样间距时，概览缺口数不变不能证明原覆盖完整保留。沿原实际可见方向，在被替换部件的完整投影范围内按局部特征尺度加密采样，核对同姿态宿主、真实封闭覆层及原材质保护区；记录新增缺口的点集，不只比较总数。可用后台射线减少图片传输，不以数值覆盖替代最终艺术及动作验收。

消费者须拒绝已出现的“概览通过、局部新增露底”真实旧候选；补齐后核验实际保存文件的局部点集和原有全局检查。采样间距随该部件大小推导，项目数值不固化为所有资产默认。未覆盖的方向和连续表面范围如实记录，不以一个局部视角冒充全角色完成。

无新增缺口只证明替换没有退步；原有露底点仍须保留待修。消费者分别报告局部回归结果和局部是否已铺满，不能用前者通过代替后者。


## 同帧父子控制矩阵的更新顺序

同一帧先修改父级ROOT／对象姿态、再按目标世界矩阵设置子级COG／头部时，必须先更新父级与依赖图，再计算或赋值子级矩阵。每个实际动作帧核对子级求值后的目标矩阵，拒绝额外旋转；不能只检查写入的控制值或单个方向轴。已有首帧正背面错误须以旧失败的实际头部朝向／矩阵作负例，修正动作通过同一消费者后，首帧从实际导出视频确认所需朝向。镜头全景阶段同时核验当前完整角色表面的投影边界，避免只检头部而裁掉尾巴。具体镜头矩阵、镜头焦距与阈值留在项目，不作为其他角色默认值。


## 拟人两足角色的转身

拟人两足动物沿人物动作习惯设计：视线和头肩先行、支撑脚承重、另一脚抬起迈转、换脚接续、站稳后做下一手势。除故事明确要求旋转表演，不用单脚固定而整角色情境性旋转半圈代替正常回身。制作消费者须从实际求值足部轨迹确认两脚交替抬步和支撑；可调用共享工具`biped_step_turn_preflight.py`，阈值按本项目实际尺度提供。用已发生的单脚整体旋转负例证明拒绝，再核验修正动作；数值检查不代替整体动作预演。头肩提前量、步数、弧线和摄影参数留在项目。


姿态语义与接地分别验收。坐姿不能仅凭最低点接地认定通过；按已确认意图实看实际保存姿态。需要数值方向校验时，沿原模型已核实的身体控制轴／同名解剖锚点标定，不将受顶点分布影响的两个网格质心连线直接当作身体轴。角度和接触标准由项目声明，不将本片坐姿数值推广成通用默认；用真实旧躺姿负例与修正后的坐姿验证实际消费者。

落地转坐稳时，从实际表演取躯干解剖接触点的世界水平位置，后续坐稳沿用该落点；不得因切换动作而回到预设根位置。帮助者应围绕真实落点靠近／伸手，不能把已坐稳者挪回方便抓握的位置。除已批准的滑动／挪动表演，生产入口须核对保存后接触点的水平轨迹，同时核对躯干及双脚支撑；仅作竖直最低点校正不能证明没有滑移。角色专属实现放在其权威动作库，时段、锚点与容差由项目明确提供；用真实旧回位负例验证拒绝，不以局部截图或少量姿态代替已声明的完整帧窗。

混合两个姿态时同步继承实际控制状态：已有坐姿髋角不得被衔接段恢复的步行限位夹回去，再靠抬高整个人物消除脚部穿地。按原角色已批准范围保持该段限位并烘焙，重开文件检查接触；不扩大为新增关节或改造原模型。
# 循环、衔接与重量表现

脚步行走不能以整角色平移、腿角曲线存在或“最低点接地”代替迈步。需要走/跑时，基础动作按进入、短周期、退出组织：周期首尾的姿态和速度连续；原地周期去掉净位移，前进周期保留累计根位移。循环长度与多步演示时长分开，保留小数时间，不能取整后靠姿态停顿减速。动作连接核对支撑脚相位、姿态、位置、方向和速度，需要时建立短过渡；不强迫每一步停回中性。单次跳跃应有准备、起跳、腾空、落地和恢复，不用连续蹦跳冒充。

重量感落实到重心转移、稳定承重、摆动脚离地、落脚与收势，以及失衡时身体相对脚的延迟。地面动作的承重和离地顺序以[地面反作用力动力链](#地面反作用力动力链)为准。原角色没有膝/独立踝时，沿原髋与整体重心设计，不添加可见关节或拉伸部件。确定性接地不是质量/惯量动力学仿真。顺序接地生产者先烘焙Action，再由成片渲染器读取；切镜不重新启动步态。

新增或返工足式移动采用spec.locomotion_validation_mode=`evaluated-stride-v1`及locomotion_windows（全局first/last帧窗），登记`locomotion_evidence`。从独立重开后的实际保存动画逐帧测量这些窗口；项目设置适合角色尺度的抬脚、支撑、根位移和跳位阈值，并检查支撑点连续性、进入/退出与相关碰撞。报告包含scene_sha256、frames、按窗顺序的samples、errors及visible_steps各窗口的双脚peak_foot_clearance和actual_path_length；status仅真实完成且通过后为pass_numeric_saved_gait。qa.py在rig及下游核对源哈希、完整窗口及真实移动摘要。

同时实际查看基础动作测试片段的代表姿态，确认可见迈步、重量与衔接，再沿原每镜一帧规则审查影片；不新增每镜18态或逐帧视觉审片。用已知“整根平移、双脚几乎不抬”的旧测量验证实际消费者会拒绝；数值通过不证明摄影中可见、自然或完整影片合格。角度、净空、步幅、 cadence等项目参数不固化为通用默认。

