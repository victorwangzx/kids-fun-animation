# 小小动画导演：运作说明

对照技能 **v4.23.0** 的现有文件整理。本文只做调度：判断标准看 Principle，工序看 Playbook。每一步怎么做，以该步点名的规则文件为准。

技能入口仍是 [SKILL.md](SKILL.md)。那里的阶段编号（1、2、2A、3A–3C、4、5A、5B、6）是现有模块。本文把这些模块收成两条线。与入口调度不一致的地方，写在对应环节里。

## 两条线

资产线跨项目积累，一部片子不必从头建角色和场景。成片线从故事进入；缺的角色或场景再回到资产线，只补这一部要用的。

```text
资产线（有缺口才做）
  1 角色库 ──┐
  2 场景库 ──┤
            │ 调用
成片线      ▼
  3 故事梗概 ──► 4 海报（故事定稿后并行，不挡住后面的步骤）
            └──► 5 镜头 ──► 6 动画与 QA ──► 7 声音 ──► 8 复盘
                                                      │
                      可提前规避的问题写回 1 和 2 ◄────┘
```

门禁命令不变，仍是 `python3 <skill>/scripts/qa.py PROJECT --stage recognition|story|rig|preview|final`。退出码 0 才能越过对应门禁。

开始或恢复一部片子时，先读下面四份 Principle，再查项目记录和已有资产，从第一个没通过的环节继续。

---

## Principle

Principle 管所有环节。工序不能改写这些判断。

| 原则 | 文件 | 管什么 |
|---|---|---|
| 创作原则 | [principles/creation.md](principles/creation.md) | 孩子是作者。事实和想象分开记。故事从角色已有特点长出来，不把教育口号当成默认趣味。一次只问一个能听懂的问题。形象优先于好不好绑。口述不自动变成配音。证据决定状态。 |
| 原作身份 | [rules/identity.md](rules/identity.md) | 原作是外形基准。改轮廓、补未见过的背面、加嘴、换材质，每次单独授权。故事身高和模型单位分开记。 |
| 状态与证据 | [rules/state-and-evidence.md](rules/state-and-evidence.md) | 确认必须有用户原话和哈希。阶段稿、失败稿留在原处。候选验收通过后才复制到 final。 |
| 放行标准 | [rules/qa.md](rules/qa.md) | 自动门禁之后还要有真实审查。概念确认只证明“理解对了”，不等于成片通过。听审只有用户明确要求时才成为门槛。 |
| 执行边界 | [rules/runtime.md](rules/runtime.md) | 不自动安装软件、不调用付费服务、不上传儿童作品、不发布视频。磁盘不够时，只清理已经消费完的中间文件，留下原作、活动候选、正式交付和共享资产。 |
| 计时从开工就记 | [rules/delivery-retrospective.md](rules/delivery-retrospective.md) 的「开始工作即记录」 | 复盘时才能核实用时。这条在第 8 步使用，开工时就要记。 |

### 本次约定、尚未单独成文

下面几条是本 Playbook 的原则。现有规则里还没有同名文件，执行时以本节省为准，直到写进对应规则。

1. **库和片子分开。** 角色库、场景库跨项目复用。片子优先选用已有资产。
2. **发布梗概另行交付。** 约 200 字、用于小红书或抖音的梗概是额外成品。制作用的故事还要写清因果、能力边界和可执行镜头。现行白话梗概在 [rules/story-and-pacelambs.md](rules/story-and-pacelambs.md)，篇幅是 80–180 字，没有平台文案规则。
3. **没有故事时给一个完整方案。** 方案从角色已有特点长出来。节日、节点可以当素材。教育主题只有用户点名才做。依据是 [principles/creation.md](principles/creation.md) 第 3 条。
4. **角色灯只打该角色。** 角色入库时自带灯光，用灯光链接只照亮自己，不照亮其他角色和布景。场景另有场景灯。脚与地面的接触仍要看得见。现行文件只在 [rules/layered-execution.md](rules/layered-execution.md) 把灯光分成环境光、角色自带光和辅助光，没有灯光链接专文。
5. **动作代码是来源，Blender 里的求值结果是证据。** 可复用动作用 Python 写进该角色的动作库，项目调用这份代码。渲染、速度和落点检查仍读取 Blender 里求值后的轨迹。没有“用 Python 取代 Action”的规则文件。[references/blender-animation-solutions.md](references/blender-animation-solutions.md) 只是按需方案库。
6. **已有合格模型不重造。** 库里有匹配且可用的模型和绑定时直接复用。神笔马良 AI 只用于还没有合格模型的新人物；上传画作要单独授权。生成结果仍对照原画验收。[rules/character-modeling-by-type.md](rules/character-modeling-by-type.md) 没有这条外部建模路线。
7. **能提前挡住的问题写回资产环节。** 复盘里若有办法在建模、绑定或场景阶段避开穿插，就写进第 1 步或第 2 步，并记到该资产的当前版本。项目专属的角度、阈值留在项目里。

---

## Playbook

### 1. 角色制作与选择

从用户交来的画、模型、照片或口述开始。看部件和功能，用白话确认一次，再按类型建模、绑定，写入角色库。以后的片子先查库。

**要人参与：** 首次确认这个角色，或理解变了。沉默不算确认。会改变外形的做法另要一次授权。

**调用：**

| 用途 | 文件 |
|---|---|
| 工序 | [stages/01-recognition.md](stages/01-recognition.md) |
| 部位功能与软硬、固定区 / 自由区 | [rules/functional-parts.md](rules/functional-parts.md) |
| 身份与不可改处 | [rules/identity.md](rules/identity.md) |
| 可复用档案：职业、故事尺寸、确认记录 | [rules/character-profile.md](rules/character-profile.md)、[templates/character-profile.json](templates/character-profile.json) |
| 按结构选建模和绑定路线 | [rules/character-modeling-by-type.md](rules/character-modeling-by-type.md) |
| 绑定前诊断 | [stages/03a-asset-optimization.md](stages/03a-asset-optimization.md) |
| 必要拓扑 | [stages/03b-retopology.md](stages/03b-retopology.md) |
| 诊断与拓扑的外部技能入口、两段保真 | [rules/model-preparation.md](rules/model-preparation.md) |
| 绑定与蒙皮 | [stages/03-rigging.md](stages/03-rigging.md)、[rules/rigging-methods.md](rules/rigging-methods.md) |
| 工具路径、不自动安装 | [rules/runtime.md](rules/runtime.md) |
| 动作按全局动作 id 组织，镜头只引用窗口 | [rules/layered-execution.md](rules/layered-execution.md) |

类型路线用现有分类，不另造能力。机械类按原设计在 Blender 里从零件建，BoldD 是该文件里的专属案例，不是所有机器人的模板。人形必须能分开驱动颈、肩、肘、腕、髋、膝。帽子、围巾等可分开的部件单独建，再装回同一角色。

外部技能 `asset-optimization`、`retopology` 不在本目录。按 [rules/model-preparation.md](rules/model-preparation.md) 读取本地或上游说明后再做。读到网页不等于已安装。

**检查：** `qa.py --stage recognition`，绑定完成后 `qa.py --stage rig`。相关脚本：`scripts/part_physics.py`、`scripts/functional_parts.py`、`scripts/character_profile.py`、`scripts/blender_identity.py`、`scripts/blender_rig.py`、`scripts/humanoid_joints.py`。

**入库：** 可复用模型按 [rules/delivery-retrospective.md](rules/delivery-retrospective.md) 归入 `assets/3d-models/<模型名>/`。本步可以在复盘时正式归档；制作中途就应把当前可用版本放在该角色的权威目录。

### 2. 场景制作与选择

编故事时先选已有场景。风格、尺度、互动方式对得上才复用，不改角色去迁就旧场景。

要新的室内场景时：先做等轴测房间设定图，再拆物品，用 Blender 搭会互动的结构。毛毯、软垫这类会接触的物件，在建模时写上软硬和碰撞范围。远景、天空、宏大景色用贴图或 Matte Painting。场景有自己的灯光。等轴测图是设定，不是成片机位。

**调用：**

| 用途 | 文件 |
|---|---|
| 工序 | [stages/02a-environment.md](stages/02a-environment.md) |
| 参考、混合场景、等轴测与竖屏分工 | [rules/environment-production.md](rules/environment-production.md) |
| 外部模型、贴图、HDRI 的许可 | [rules/asset-sources.md](rules/asset-sources.md) |
| 道具的软硬与固定 / 自由 | [rules/functional-parts.md](rules/functional-parts.md) |
| 故事厘米尺寸，不改角色比例 | [rules/identity.md](rules/identity.md)、[rules/character-profile.md](rules/character-profile.md) |
| 程序化搭场景时按需查阅 | [references/blender-animation-solutions.md](references/blender-animation-solutions.md) 的环境与道具一节 |

**检查：** 环境规则要求的 `environment_qa`。预演门禁会消费这些证据。脚本：`scripts/hybrid_environment.py`、`scripts/environment_alignment.py`、`scripts/asset_references.py`。

### 3. 创作故事

向用户问这一部想讲什么。用户给了故事线或完整故事，就保留人物、事件、重点动作和结局。用户没有想法，就给一个完整方案，并说明这是建议。

交付两份文字：

- **发布梗概：** 约 200 字，给小红书、抖音。本 Playbook 的额外成品，尚无规则文件。
- **制作故事：** 白话梗概，加上可执行的分层计划。字数按讲清楚为准。

优先从用户已有的角色和场景里选。不够时回到第 1 步或第 2 步，只做缺口。

**要人参与：** 故事方向。技术分镜、机位和 QA 不逐项请用户批。

**调用：**

| 用途 | 文件 |
|---|---|
| 工序 | [stages/02-story.md](stages/02-story.md) |
| 因果、信息揭示、白话梗概 | [rules/story-and-pacelambs.md](rules/story-and-pacelambs.md) |
| 新短片的八镜数量、时长、3:4 | [rules/eight-shot-story.md](rules/eight-shot-story.md) |
| 导演提示词与规格 | [templates/eight-shot-director.md](templates/eight-shot-director.md)、[templates/eight-shot-room.json](templates/eight-shot-room.json) |
| 全局设定、动作轨、镜头表 | [rules/layered-execution.md](rules/layered-execution.md) |
| 角色能不能做这个动作 | [rules/functional-parts.md](rules/functional-parts.md)、[rules/character-profile.md](rules/character-profile.md) |
| 配乐情绪和关键音效先标在动作轨上 | [rules/midi-sound.md](rules/midi-sound.md) |
| 海报片名和一句 tagline 的来源 | [rules/poster-delivery.md](rules/poster-delivery.md) |

画面上怎么切，放在第 5 步写完。这一步先把悬念、因果和动作时间线定下来。

**检查：** `qa.py --stage story`。编译：`scripts/compile_execution.py`。

### 4. 海报制作

故事、片名和 tagline 定稿后就可以做，与第 5、6 步并行，不作为开拍条件。

海报是整张生成的独立画面，包含角色、道具、场景和光色，再排中文片名和一句不剧透的 tagline。不用影片截图，也不把模型和背景分层拼起来。最终用同一张图替换视频第 0 帧。

现行 [rules/text-shots-and-preview.md](rules/text-shots-and-preview.md) 写的是「完整预演实际开渲后再开始海报」。本 Playbook 把开工提前到故事定稿之后。艺术规则仍用下面这些文件。

**调用：**

| 用途 | 文件 |
|---|---|
| 工序 | [stages/05a-poster.md](stages/05a-poster.md) |
| 悬念、构图、光色 | [rules/poster-art-direction.md](rules/poster-art-direction.md) |
| 无底板、阿里字体 | [rules/poster-typography.md](rules/poster-typography.md)、[templates/poster-typography.json](templates/poster-typography.json) |
| 尺寸、tagline、第 0 帧 | [rules/poster-delivery.md](rules/poster-delivery.md) |
| 生图 prompt 模板 | [templates/poster-director.md](templates/poster-director.md) |
| 构图方法的样本来源，不复制现成电影字 | [references/north-american-animation-posters.md](references/north-american-animation-posters.md) |
| 出场角色的已确认身份 | [rules/character-profile.md](rules/character-profile.md)、[rules/identity.md](rules/identity.md) |

脚本：`scripts/poster_whole.py`、`scripts/poster_typography.py`、`scripts/poster_frame.py`。

### 5. 规划镜头

根据已经定稿的故事找戏剧冲突，再排镜头。先定观众先知道什么、后知道什么，再选景别和机位。新短片默认八镜、约 28 秒、1080×1440。用户另有明确要求时按用户的来。

这一步在动画之前完成，也在决定“还要补哪些动作”之前完成。它没有单独的阶段文件，内容在第 3 步已读的故事规则里。

**调用：**

| 用途 | 文件 |
|---|---|
| 八镜数量与 story-led 顺序 | [rules/eight-shot-story.md](rules/eight-shot-story.md)、[templates/eight-shot-director.md](templates/eight-shot-director.md) |
| 信息揭示、每镜要看见的结果 | [rules/story-and-pacelambs.md](rules/story-and-pacelambs.md) |
| 文字分镜如何落到 Blender，预演查什么 | [rules/text-shots-and-preview.md](rules/text-shots-and-preview.md) |
| 动作只建一次，切镜只换相机 | [rules/layered-execution.md](rules/layered-execution.md) |
| 多机位、移动跟拍、Marker 切镜，按需 | [references/blender-animation-solutions.md](references/blender-animation-solutions.md) |

**检查：** 镜头表变更后重新编译，并重跑 `qa.py --stage story`。脚本：`scripts/compile_execution.py`。

### 6. 动画制作

默认在本机用 Blender 做角色动画，用 Remotion 合成。上传到云端或调用付费渲染，按 [rules/runtime.md](rules/runtime.md) 单独授权。没有云端渲染专文。

先做关键片段动态预演和每镜首帧。预演门禁退出码为 0 之后，再正式渲染。成片上不出现文件名、提示词和检查表。

**QA 必查三项：**

| 问题 | 怎么查 | 文件 |
|---|---|---|
| 闪屏 | 最终高清 MP4 做全帧亮度跳变扫描，镜头内异常跳变必须为 0。EEVEE Next 单进程顺序渲染。 | [rules/qa.md](rules/qa.md)、[stages/05-production.md](stages/05-production.md) |
| 动作不顺 | 先看支撑脚是否踩实、身体是否由蹬地带动，再看步态、换脚、落点、速度层次和衔接。数值通过不等于画面已经表达出来。 | [rules/rigging-methods.md](rules/rigging-methods.md#地面反作用力动力链) |
| 穿插 | 见下表。每镜从实际成片抽一帧，加上已经能用网格算出的接触检查。抽帧通过只说明这一帧没看见穿插。 | [rules/qa.md](rules/qa.md)、[rules/rigging-methods.md](rules/rigging-methods.md) |

穿插分四类。脚正常踩地、手正常抓住物体，算接触。

| 穿插 | 动画里怎么处理 |
|---|---|
| 角色部件进入自己的身体，或配件脱落进模型 | 回第 1 步查布线、厚度、权重、关节限位 |
| 角色进入要互动的道具 | 改站位、手的停止位置或道具接触面 |
| 角色进入墙、地面、家具 | 改路线或场景碰撞；换机位挡住不算通过 |
| 道具互相穿进对方，例如毛毯陷进沙发 | 回第 2 步补该物件的碰撞和软硬 |

**调用：**

| 用途 | 文件 |
|---|---|
| 工序 | [stages/05-production.md](stages/05-production.md) |
| 电影级画面质感（镜头制作前置启动） | [rules/cinematic-lookdev.md](rules/cinematic-lookdev.md) |
| 预演范围与正式渲染条件 | [rules/text-shots-and-preview.md](rules/text-shots-and-preview.md) |
| 放行、抽帧、闪屏、声音同步 | [rules/qa.md](rules/qa.md) |
| 部件 id 与真实控制 | [rules/functional-parts.md](rules/functional-parts.md) |
| 接触、避让、速度 | [rules/rigging-methods.md](rules/rigging-methods.md) |
| 角色外形 | [rules/identity.md](rules/identity.md) |
| 动作轨与切镜 | [rules/layered-execution.md](rules/layered-execution.md) |
| 八镜项目的机位 | [rules/eight-shot-story.md](rules/eight-shot-story.md) |
| 把已通过的环境装进镜头 | [rules/environment-production.md](rules/environment-production.md) |
| 渲染资源与授权 | [rules/runtime.md](rules/runtime.md) |

**检查：** `qa.py --stage preview`，通过后再 `qa.py --stage final`。最终内容先在过程原件上用 `--stage final --candidate` 验收，通过后才复制到 final。脚本还包括 `scripts/selected_preview.py`、`scripts/locomotion_evidence.py`、`scripts/motion_speed.py`。

现行模块把声音放在动画预演之前。本 Playbook 把贴母带放在第 7 步。预演可以先无声或沿用已有母带；声画是否卡准，以成片的音频检查为准。

### 7. 配音

当前方案是全片原创 MIDI 配乐，加上脚步、碰撞、机械运动等关键音效。画面上的动作时间锁定之后再生成和贴合，避免用拉伸旧音频去追新动作。

用户明确要求静音时，记录本环节不适用。旁白、对白和口型库不是当前默认。以后要加，单独授权；没有说话器官时不自动加嘴。依据 [principles/creation.md](principles/creation.md) 和 [rules/midi-sound.md](rules/midi-sound.md)。没有口型库规则文件。

本地要做的是格式、时长、完整解码、峰值与截断、事件是否卡在动作上。实际听审只有用户要求时才成为门槛。

**调用：**

| 用途 | 文件 |
|---|---|
| 工序 | [stages/04-sound.md](stages/04-sound.md) |
| MIDI、分轨、事件和生成 | [rules/midi-sound.md](rules/midi-sound.md) |
| 技术检查与听审边界 | [rules/qa.md](rules/qa.md)、[rules/state-and-evidence.md](rules/state-and-evidence.md) |
| 第 3 步已经标好的情绪和事件 | [stages/02-story.md](stages/02-story.md) |

脚本：`scripts/midi_sound.py`。

### 8. 复盘

影片和海报通过 QA 并交付后做。不等用户再逐条批准复盘。核实用时，列出制作中发现的可优化方案，把可复用的角色、场景和动作代码归档。

**可优化方案每条写清四项：** 发现的问题、证据在哪、最早能拦住它的环节、改完怎么验证。只对这一部有用的参数留在项目。下一部也能用的办法，写回第 1 步或第 2 步使用的规则或该资产的当前版本。

穿插若总是在第 6 步才被发现，按原因回流：

| 第 6 步看到的穿插 | 写回哪里 |
|---|---|
| 弯曲时肢体或衣服进入身体 | 第 1 步：[rules/functional-parts.md](rules/functional-parts.md) 的厚度、固定区和自由区；[rules/character-modeling-by-type.md](rules/character-modeling-by-type.md) 的布线与关节；[rules/rigging-methods.md](rules/rigging-methods.md) 的限位和权重 |
| 坐下、握手进入家具 | 第 2 步的接触面，以及该角色动作库里的落点和手的停止位置 |
| 软垫、毛毯进入支撑物 | 第 2 步建模时的软硬和碰撞，依据 [rules/environment-production.md](rules/environment-production.md) 与 [rules/functional-parts.md](rules/functional-parts.md) |
| 网格没有相交，只是机位看起来叠在一起 | 留在第 6 步改镜头，不改资产 |

共性经验追加到 [rules/character-modeling-by-type.md](rules/character-modeling-by-type.md) 的「后续经验如何补充」。角色专属参数仍留在该角色目录。

**清理：** 已经消费完、且没有被门禁引用的缓存可以清，按 [rules/runtime.md](rules/runtime.md)。失败稿、阶段原件、QA 输入留在原处，按 [rules/state-and-evidence.md](rules/state-and-evidence.md)。归档是复制到 `assets/` 和 `tools/`，不从项目里搬走。

**调用：**

| 用途 | 文件 |
|---|---|
| 工序 | [stages/06-retrospective.md](stages/06-retrospective.md) |
| 用时、建议、归档 | [rules/delivery-retrospective.md](rules/delivery-retrospective.md) |
| 报告模板 | [templates/delivery-retrospective.md](templates/delivery-retrospective.md) |
| 类型经验如何回写 | [rules/character-modeling-by-type.md](rules/character-modeling-by-type.md) |
| 什么不能删 | [rules/state-and-evidence.md](rules/state-and-evidence.md) |
| 什么缓存可以清 | [rules/runtime.md](rules/runtime.md) |

现行复盘规则要求提出有证据的建议，并归档已证实的资产。把“能提前挡住穿插的办法写回资产制作”定为必做回流，是本 Playbook 在该规则上的补充。

---

## 人在哪些地方必须出现

| 时机 | 做什么 |
|---|---|
| 第 1 步 | 确认角色理解；外形要改时单独授权 |
| 第 3 步 | 给出故事，或接受 / 改掉建议的故事 |
| 安装、付费、上传、发布、云端渲染 | 单独说一声 |
| 指定听审 | 听审才成为交付门槛 |
| 只要策划、不要成片 | 第 3 步和第 5 步结束后停止 |

绑定参数、机位、MIDI、海报排版、抽帧 QA 和第 8 步复盘，由执行者完成。
