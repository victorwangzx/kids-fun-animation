# 项目状态与证据协议

## 当前输入与低传输复核

续作、诊断和预览先解析项目唯一的当前角色/工件指针及真实SHA-256，区分当前工作模型、历史身份/回归基准和未验候选。不得按最高版本号、文件名相似度或旧的`current_*`快照猜当前文件；报告路径也从同一当前指针推导，并核对报告绑定的实际工件哈希。明确的历史对照保留其原角色和范围，不能标成当前。

加载工件、渲染或读取预览前调用`scripts/current_artifact_source.py`的`require_current_source(current_path, current_sha256, source_path, source_sha256)`；调用者先按所属项目基准解析绝对路径。该检查在打开内容前拒绝错路径/错源哈希，并流式重算实际当前文件哈希；不代替模型、艺术或动画QA。候选检查须显式绑定当前父件及独立候选路径/哈希，不能借“候选”回退到旧当前文件。

先读紧凑的本地数值/状态数据；需要视觉复核时读取与已锁定源对应的必要视图，核对渲染索引、图像哈希、分辨率和源哈希后再查看，已消费的相同图像不重复传输。用户要求降低传输时，按可判断问题的尺寸和范围处理，不以此豁免实际必要视觉检查。用同内容但错误路径、旧哈希及变更后当前文件验证实际消费者会拒绝，不能只补规则。

所有路径相对项目根或使用真实绝对路径；不能相对运行目录猜位置。项目记录 `project.json`，过程文件建议source/、video-design/、rig/、renders/、qa/。制作和预览一直调用过程目录原件，最终选定并验收后才复制到final/，过程原件继续原位留存。新建实际动画任务时按宿主项目目录规则落盘。

## 过程原件、候选验收与最终复制

阶段稿、失败稿及其他产出保留原路径和版本，不因撤回或新版而搬移、覆盖、删除；清理沿宿主既有定期任务或用户对特定文件的新明确指令。新一轮输出用独立版本目录，发布副本不作为后续生产的输入。撤回只改状态和生产引用，不让已提供的阶段链接失效。

最终候选的`video`、`poster`先指向过程原件，真实视觉/音频QA完成后运行`qa.py PROJECT --stage final --candidate`。它执行原有身份、预演、媒体、海报首帧、视觉与音频检查，仅暂不要求文件在final/；通过结果明确`candidate_only: true`，不代表已经发布。失败仍返工，不预先复制到final占位。

候选实际通过后，才复制选定文件到final/，保留原件；核对复制件SHA一致并登记交付路径，再运行普通final门禁核对交付目录。旧版已发布文件按宿主留存规则和明确登记的历史成品保留，不靠删除旧文件使目录过门；未定稿/过程文件从一开始放过程目录。

## 项目结构

```json
{
  "schema_version": 1,
  "artifacts": {
    "source:model": {"path": "source/child.blend", "sha256": "真实64位SHA256"},
    "concept": {"path": "video-design/concept.md", "sha256": "真实64位SHA256"}
  },
  "concept_approval": {
    "by": "user",
    "confirmed": true,
    "record": "approval-record",
    "inputs": {"concept": "概念哈希", "source:model": "源哈希", "approval-record": "确认记录哈希"}
  },
  "checks": []
}
```

上例是协议形状，不是可执行通过样本。`approval-record` 同样须在artifacts内，记录实际用户原话、可定位消息来源与确认对象；缺记录不通过。确认inputs同时绑定确认记录自身哈希；记录变化同样需要重新核实确认，不可用概念文件冒充用户消息。不得生成一条虚构确认作为测试之外的生产证据。

artifact的键是角色：source:*任意多个、concept、approval-record、story、shots、spec、rest_before、rest_after、rig、rig_tests、rig-test:*、video，以及检查报告。SHA-256由文件真实字节计算；脚本重算全部artifact，不信登记值。

- `spec` JSON：duration正秒数、width/height正偶整数、fps正数、audio为silent或audible。只有批准选择或明确说明的暂定默认进入spec。
- 选择八镜模板时，新项目spec加入`story_template: eight-shot-room-v1`和`story_template_revision: 3`（1080×1440）；shots的beat、scale、camera_ref、scene_ref按[八镜规则](eight-shot-story.md)生成。校准后登记cameras为相机参数资产，使后续变化自动失效相关QA。
- `shots` JSON：非空列表，每项id唯一、start/end覆盖完整spec.duration、action非空、rig_test非空。
- `rig_tests` JSON：列表，每项id对应shots的rig_test、artifact为rig-test:*、start/end是已测试片段的有效时间范围。QA核实该片段真实完成该动作，不是只看文件名。
- 使用`rig_adapter: blender-native-v1`时新增`rig_input`（源工作副本）、`rig_plan`与`rig_build_report`资产；具体格式见[绑定方案](rigging-methods.md)。报告与实际rig、计划、输入哈希逐一核对；加入全部绑定/成片QA的依赖，不能沿用变更前检查。
- `rest_before/rest_after`：脚本生成的Blender角色快照，记录角色collection、mesh对象、基础数据签名及evaluated_neutral求值表面；旧快照缺后者须重新采集与验收。不是手填“未变形”。

## QA记录

v3.1分层模式增加`execution_plan`资产，spec.execution_mode为layered-v1；qa.py重编译核对shots，源计划哈希纳入story及后续全部阶段。旧v3内联shots兼容；具体协议见[分层执行](layered-execution.md)。

v3制作还需`animation_scene`、`preview`与`preview_qa`，shots增加scale、camera_ref、lighting、visible_result、transition。具体字段和预演门禁以[文字分镜与动态预演](text-shots-and-preview.md)为准。额外外部动画依赖登记为`animation-input:*`，脚本自动纳入预演及成片QA输入；相机仍使用已有cameras角色。

`checks` 中每项包括：

```json
{
  "id": "story_qa",
  "status": "pass",
  "reviewer": "qa",
  "method": "实际检查方法和范围",
  "inputs": {"concept": "哈希", "story": "哈希", "shots": "哈希", "spec": "哈希"},
  "evidence": ["qa-report:story"]
}
```

证据文件必须真实存在且注册为artifact。报告写检查者、方法、实际看过/听过的文件哈希、机位/时间范围、发现和结果。语义QA不由脚本自动伪造；结构完整也不证明报告陈述真实。视觉/运动/声音审查须满足qa.md规定；镜头视觉检查采用每镜一帧shot_samples记录，不以未执行连续视觉审片作为缺项。实际抽帧或其他必需检查缺项记录pending，不填pass。

每项inputs至少包含qa.py列出的本阶段全部依赖；记录审批依赖与所有上游状态。修改文件后重新登记哈希，旧批准/QA输入哈希仍保留直到真复核；禁止把旧记录中的哈希批量替换冒充新验收。任一上游变化，门禁顺序重跑；即使下游文件字节未变，也须重新核实其对新上游的适用性。

## 状态

- `waiting_user`：等待用户概念确认或明确的设计变更授权；说清具体问题，不称执行失败。
- `review_needed`：缺QA检查或辅助能力；列待验项、已有文件、所需辅助，不称已合格。
- `rework`：已有证据表明不合格，按原要求返工。
- `execution_blocked`：真实执行故障，如无法读取文件/无可用绑定方案/渲染工具缺失；写具体原因。
- `pass`：本门禁的自动检查与必需QA都通过；最终仍以实际成片审查范围为准。

qa.py退出码：0通过，2需要用户确认/QA辅助，1返工或执行问题；具体状态与问题写JSON。不用脚本次数推导目标失败；没有正在执行的目标时不自动创建目标。

三维新项目采用`parts_mode: semantic-v1`，登记`parts`及绑定阶段的`part_bindings`资产，遵循[功能部件协议](functional-parts.md)。parts进入概念确认及全部下游QA依赖；part_bindings进入rig及下游QA依赖。旧项目未声明模式仍兼容，不用移除声明来绕过已有门禁。

新识别的角色三维建模/动画任务与既有模型返工采用`part_physics_mode: part-physics-v1`，按同一[部位物理表现协议](functional-parts.md#建模前的部位物理表现分析)登记建模前part_physics及实现后的physics_bindings。分析进入概念与下游依赖；实现映射及其真实测试证据进入rig及后续依赖，旧未返工项目兼容。输入表通过不代表模型/模拟通过。

采用[简单MIDI音效](midi-sound.md)时将事件计划、MID、生成报告及混音母带登记为animation-input:*，自动纳入preview和final的上游哈希；spec.audio使用audible。生成报告的numeric状态不等于final_audio_qa通过。

新三维绑定采用model_preparation: blender-pre-rig-v1，新增prep_original、prep_report、rig_input并关联rest_before；model_preparation_qa及rig/preview/final依赖见[准备协议](model-preparation.md)。旧未重绑项目兼容原路径。

新环境路线采用environment_mode: blender-scene-v1，环境参考/说明/.blend/manifest与外部纹理依赖登记为animation-input:*；environment_qa在preview前核实，协议见[环境制作](environment-production.md)。

## v4.3声音检查范围

新spec的`audio_review_mode`为`local-technical-v1`，`listening_requested`默认false，仅用户明确要求时设true。final_audio_qa增加technical_checks四项（format_duration/full_decode/no_clipping/event_sync）及listening实际执行状态。默认not_performed不阻断；不得借此忽略已知音频失败。未声明新模式的旧记录保留原语义。

新成片采用poster_mode: first-frame-v1，新增poster、poster_layout、poster-input:*及poster_qa；poster纳入preview/final依赖并与video共同作为必交成品，具体协议见[海报规则](poster-delivery.md)。旧未声明项目保留兼容，不追改历史影片。

采用spec.sound_design_mode=midi-cues-v1时，sound-plan为kfa-midi-cues-1，cues的evidence_artifact也登记SHA并纳入preview/final依赖；修改实际动作时序后需重生对应声音并核验事件同步。协议见[声音规则](midi-sound.md)。

交付后按[复盘规则](delivery-retrospective.md)登记项目notes/交付复盘.md及retrospective资产SHA；计时与建议引用实际来源。它不加入原final门禁必要依赖，不批量改旧QA哈希，也不把复盘状态混同成片交付状态。

新角色项目采用character_profile_mode: reusable-v1，登记character_profiles、character-profile:*与character-profile-confirmation:*；与concept/parts/source一起绑定真实概念确认及全部下游QA，具体复用/修订协议见[角色档案](character-profile.md)。

新独立电影海报登记poster_design_mode: imagegen-poster-v1；原作身份参考、真实生成整图记录、实际完整生成图及统一适配后的无字底图均用poster-input:*登记，按海报MD执行whole-imagegen-v1；禁止模型或角色/道具图层拼接，实际消费检查规范化图像一致性。动画正常渲染完整帧，独立海报在最终合成／导出时替换输出首帧作缩略图；详见海报权威模块，不用改动画场景首帧。

新有声项目另设spec.score_mode: midi-score-v1，登记animation-input:score-plan、score-midi、score-wav、score-report，并与动作音效混成原audio-master。score-plan的duration/events用于背景音乐、sections连续覆盖全片情绪走向；背景配乐不伪造动作cue。真实配乐覆盖、拟音及非语言情绪同步按声音模块和final_audio_qa核对，不以计划或全长文件冒充声音实际合格。
