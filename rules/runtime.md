# 环境与执行边界

## 本地资源与完整记录

大型 Blender 阶段须结合实际内存、交换区及磁盘余量调度；相互独立不等于可同时装入多个大网格。发生空间不足时，先按宿主留存规则核对依赖、清理已经消费完毕的中间文件，保护当前模型、活动候选、原始输入、ImageGen 图片、正式交付及共享资源，再用新尝试 ID 恢复；不能覆盖原失败状态。阶段包装器可声明实际所需磁盘余量，须在创建阶段文件及启动子进程前检查；具体余量留在项目，不成为所有模型的固定阈值。

阶段状态和持续更新的 QA 报告采用同目录临时文件写完后原子替换；写入失败须向上传播并保留上一次有效记录，不能把截断文件或运行中快照当作完成。修复实际消费者后，以真实不足余量的启动前拒绝和可控 ENOSPC 写入负例验证旧截断失败、新记录保全及未启动进程。储存失败的部分观测可如实恢复，但不冒称原阶段通过或仿真完成。

## 从零运行

此Skill的状态检查与测试仅用Python 3.9+标准库；不依赖其他Skill。3D快照脚本需已有Blender；成片探测需已有FFprobe，完整解码需FFmpeg；实际合成需宿主选定并已配置的工具。此Skill包含四种Blender原生绑定适配器，不自带骨架语义预测模型、渲染农场、TTS或转写模型，不承诺任意网格自动绑定。

第一次运行先定位已安装工具，记录路径与版本。没有工具时不下载/安装，先说明所需组件、用途、是否免费、商业授权及用于测试还是正式制作，得到安装授权再继续。外部上传与付费调用分别需授权。

不要照抄作者机器路径。通过以下环境变量或PATH定位：
- `KFA_BLENDER`：后台Blender可执行文件。
- `KFA_FFPROBE` / `KFA_FFMPEG`：媒体检查工具。
- 项目根路径由命令参数给定；用户资产可在项目外，但路径需真实存在。

本机已有可选路径：Blender为 `/Applications/Blender.app/Contents/MacOS/Blender`；FFprobe/FFmpeg在 `/Users/admin/Documents/Codex/tools/ffmpeg/`。这些是本机提示，不是可移植默认值。

## 命令

```sh
python3 <skill>/scripts/compile_execution.py --plan <project>/video-design/execution_plan.json --spec <project>/video-design/spec.json --out <project>/video-design/shots.json
python3 <skill>/scripts/qa.py <project> --stage story
python3 <skill>/scripts/qa.py <project> --stage preview --report <project>/qa/preview-gate.json
python3 <skill>/scripts/qa.py <project> --stage final --report <project>/qa/gate.json
python3 <skill>/scripts/test_qa.py
```

Blender快照：先准备包含完整角色的collection，中性姿态/当前帧；由执行者替换以下路径与名称，参数作为独立进程参数传入，禁止拼接未知输入为代码。

```sh
<blender> --background --disable-autoexec <scene.blend> --python <skill>/scripts/blender_identity.py -- --collection Character --output <project>/qa/rest-before.json
```

已有.blend可能含脚本；不要开启自动运行未知脚本。不要通过live Blender插件、桌面控制、前台播放器或录屏执行本流程。后台QA能力缺失要记录待辅助，不能用前台操作补做。

### Python 脚本参数分隔与保存后失败

Blender 的 `--python SCRIPT` 后给脚本的自定义参数须放在 `--` 之后；裸参数可能在脚本已保存文件后，被 Blender 继续解释成另一个文件名，最终以失败退出。后台执行消费者在启动前拒绝这种已知布局，场景路径放到 `--python` 之前。用实际失败命令和补齐分隔符的对照验证前检，不能只修改示例。

进程失败仍记录失败，不因看到保存日志改判成功；也不因文件已存在盲目重跑覆盖。先核对真实保存路径、哈希和阶段报告，再用独立后台进程重新加载并完成适用的几何、依赖、覆盖及动作检查。独立检查只证明其实际范围，不抹去原失败、替代其余制作或提前晋升候选。

## 责任边界

新增或修改Blender渲染／切帧回调时，用少量代表性原生后台渲染验证实际事件注册，包括适用的切镜与分段起帧；只直接调用Python函数不能证明渲染器传参、执行时点或接入成功。已验证且接入未改的消费者可以复用真实接口证据，不要求每项目重做大量小样。

Blender可能只打印处理器异常而继续渲染。必需检查未执行、报错或失败时，后台工作进程必须以非零状态结束，不能带病输出后仅因进程最终为零便称通过。保留已产生的帧与日志，按当前真实进程状态决定后续动作，不因观察超时重启尚在运行的任务。

原生动画渲染的运动取证须使用`frame_change_post(scene, depsgraph)`传入且`mode == 'RENDER'`的依赖图，读取`obj.evaluated_get(depsgraph)`及其求值骨骼；核对依赖图帧号与待记录帧一致。`render_write`中直接读取原对象矩阵可能仍是镜头起帧，不能当作实际渲染姿态。可在前述回调冻结该帧求值状态，再于文件写出后绑定PNG的真实SHA。修改接入时以真实运动验证连续帧确有变化，并让陈旧原对象值这一已知失败被拒绝；不新增逐镜视觉抽图数量。无法取得真实渲染图时撤回相关运动取证，保留独立源姿态测量和实际视频证据的真实范围。

自动脚本验证状态、实际文件和哈希、镜头时序、动作证据覆盖、静置签名、媒体属性和完整解码；它不声称理解艺术效果。QA须真正查看原作/中性对比，并按qa.md从实际测试/成片每镜抽一帧检查，不再以连续视觉审片作为门槛；有声音时必做本地技术及实际事件同步QA；真实听审为按需补充。没有听审能力不默认阻断交付；缺必做证据或发现具体问题时按QA规则处理。不得伪造听感通过，也不默认调用外部服务。概念确认始终由用户本人完成。

## 可选控制插件

Rigify可从匹配原角色的metarig组件生成骨架与控制器，仍需适配四肢结构和完成蒙皮；四臂机器人不能直接套标准双臂人形。现有绑定已能完成动作时，不因插件存在而重绑。详见[绑定方案](rigging-methods.md)与[官方Rigify说明](https://developer.blender.org/docs/features/animation/rigify/)。

[Add Camera Rigs](https://extensions.blender.org/add-ons/add-camera-rigs/)提供Dolly、Crane、2D相机控制架，适合需要对应运镜的镜头；固定机位/切镜可直接用原生相机、约束与关键帧。插件不自动完成分镜、打光或动作设计，控制架不得作为可见角色部件渲染。可用性按已有Blender版本与本地组件核实，不能一概声称“勾选即有”；未安装则遵守安装授权，不自动下载或启用、不改用户全局偏好。

## 原生绑定适配器调用

第三阶段必读[绑定方案](rigging-methods.md)。`blender_rig.py`与`test_blender_rig.py`只使用已有Blender自带Python/bpy，不安装包；测试命令：

```sh
<blender> --background --factory-startup --disable-autoexec --python-exit-code 1 --python <skill>/scripts/test_blender_rig.py -- --output-dir <project>/qa/rigging-tests
```

测试仅使用合成几何，不接触孩子作品或现有角色库。正式调用与计划结构以绑定方案模块为准。


分层编译只使用Python标准库；其完整输入与能力边界见[分层执行](layered-execution.md)。它输出制作任务，不运行Blender或自动生成关键帧，也不安装任何额外组件。

简单MIDI音效生成器`midi_sound.py`只需Python标准库，不需NumPy、SoundFont、外部合成器或服务；具体输入/输出与声音QA见[声音模块](midi-sound.md)。MID不是可直接混入视频的声音，使用同事件合成的WAV/最终冻结母带。

外部asset-optimization与retopology按[准备调度](model-preparation.md)读取；本地未装时可读上游及必要引用，不伪称本地已安装。MCP指令适配为既有后台Blender Python，不自动安装MCP/外部程序；不能后台完成的交互操作如实记录未完成。

配套环境由[2A环境模块](../stages/02a-environment.md)调度宿主imagegen生成参考，再使用已有后台Blender构建真实场景、props、材质贴图与灯光；不要求安装额外生成模型/MCP，不自动切换外部图像API。

海报首帧检查脚本poster_frame.py只用Python标准库和已配置FFmpeg，实际后台解码第0显示帧，不启用桌面截图/前台播放器；无图像生成/字体安装或外传依赖。

独立电影海报先按海报MD准备完整生图prompt，再由宿主ImageGen整张生成角色、道具、场景和光色统一的无字画面；原模型仅作身份参考，禁止拼接角色/道具或Blender渲染图层。动画正常后台渲染全部帧，独立海报仅在最终合成／导出时替换输出首帧作缩略图，不控制Blender的动画首帧。详见[海报模块](../stages/05a-poster.md)。

声音新默认：全片MIDI背景配乐＋动作／情绪音效，分轨调用midi_sound.py后混成同一母带。背景计划含sections与原生音符events，不伪造动作cue；新增score_mode门禁仅验证结构及来源依赖。现有四音色不具备写实叹气／机械采样能力，其他本地音效制作与能力边界按声音模块执行。

## 后台Blender动态集合遍历

修改hide_render、链接/移除对象或切换其归属时，先将bpy动态集合（尤其collection.all_objects）冻结为list再遍历，避免迭代中触发依赖图更新使RNA迭代器失效并导致原生崩溃。进程崩溃按真实退出码处理，不因已有旧文件声称本次保存/渲染成功；修正实际消费者，再用同一场景真实后台调用验证。


## 多种模拟共场的碰撞依赖

软体、布料等模拟组合在同一角色时，逐项回读实际原生碰撞集合及其对象，不把启用 Collision、参数复制成功或进程退出0当作依赖正确。Blender SoftBody 的 `settings.collision_collection == None` 会采用场景碰撞范围，不能解释为“无碰撞”；即使边／面／自碰撞开关关闭，仍须核对实际依赖图。只允许外部对象参与的软体，须保留明确的外部集合；原设计选择空集合时，集合 ID 仍须真实存在并链接到当前场景。通过对象／节点组追加资产后，重新核验这些引用，不能假定空集合必然随资产导入。

给身体生成供布料使用的碰撞代理时，排除软体自身及依赖其输出的代理，避免“软体→身体→碰撞代理→软体”反馈。保留原有碰撞意图、固定区和其他相关碰撞，不能用关闭布料碰撞或软体响应冒充修复。缓存前的实际消费者须拒绝集合丢失、未链接及已知反馈目标；以真实旧失败输入和明确集合的对照验证拦截。

后台 Blender 输出 `Dependency cycle detected:` 时，受影响的求值／缓存阶段必须判失败，即使 Blender 最终退出0也不能放行。执行包装器可监测该原生日志并结束自身拥有的失败子进程，保留真实原因与退出状态。修复后重新构建并检查实际依赖图，再继续静置、运动和视觉验收；集合检查通过不等于动态通过。

同包 `scripts/soft_collision_scope_preflight.py` 提供 `require_explicit_soft_collision_scopes(scene, forbidden_objects=())`，供后台 Blender 制作者在创建反馈代理／缓存前调用。它检查原生 SoftBody 集合引用、场景链接和明确禁止的对象，返回实际回读记录；调用者仍须准确列出禁止的反馈目标、检查依赖图日志并完成动态／视觉验证。脚本不导入其他 Skill 或第三方包。


### 原生驱动落盘检查

Blender 驱动表达式赋值后必须逐字读回比对，检查编译、is_valid 与 is_simple_expression；长表达式拆分成无环短表达式依赖图，不能依赖被静默截断的 RNA 字符串。使用禁用外部脚本的独立进程重开文件并实际求值。退出码0不代表驱动正常；日志出现 Error in PyDriver、Dependency cycle detected 或 Traceback 时该阶段失败。共享前检 tools/character-geometry-qa/preflight.py 必须能拒绝实际失败日志。

删除或迁移控制属性时，核对所有驱动变量而不只是表达式内使用的名称。未使用的变量若仍引用已删除属性，也会使其他部位驱动失效；清理无用变量后必须重开文件，连带重测弹簧腿、脚部补偿和颈部。共享前检提供 prune_unused_driver_variables，原生求值与错误日志检查仍不可省略。


## 复用原生绑定与追加资源的生命周期

已有原生驱动的绑定只解除旧Action连接，不能用 `animation_data_clear()` 代替；后者会同时删除该ID上的驱动。不要把全部pose骨骼统一归零当作原角色的中性姿态。先读取保存的默认状态与角色专属中性入口，保留原生属性/驱动、约束和有意的骨骼偏置。

通过libraries.load追加对象后，先完成场景链接并更新依赖图，再读取matrix_world、添加整角色父根和保持世界变换；尚未求值的矩阵可能仍是单位矩阵，直接拿来回写会丢失原对象的位置。父级添加后核对全部关联对象的实际世界矩阵及驱动表达式/变量/目标。

本包 `scripts/native_rig_lifecycle.py` 提供 `detach_old_action`、`parent_roots_preserving_world` 与实际签名/矩阵检查；装配消费者应调用它们，不只复制规则。遇到真实失配时以清除原驱动、丢失原对象变换的旧失败验证拒绝，再重新加载源文件完成正确装配。只读源文件、不向源模型保存。该检查不代替原角色完整外观、场景尺度和动作验收。


## 原生动画播放预检（v4.20.3）

创建完曲线再用native_rig_lifecycle.bind_populated_action绑定Action；实际渲染前调用require_action_slots及require_custom_property_ranges，核对有动画的标量自定义属性与已保存硬范围。值曲线正确但硬范围为0到0时，Blender播放仍可钳回零；不得只看FCurve数值或驱动数量宣称机能已生效。范围修复只沿角色已确认控制范围，不扩大能力；重开场景核验实际求值与接触。中性快照的世界矩阵接受compare_snapshots既定容差内的舍入差异，原始几何、材质、UV及实际表面要求不变。

独立中性/诊断机位渲染时，用同模块 `explicit_diagnostic_camera(scene)` 暂停时间线相机标记并在每次render前绑定当前诊断相机，退出时恢复标记和原相机；否则后台渲染重新求值可能切回剧情机位。仅用于独立诊断，不改变实际成片的镜头时间线。实际检查相机和导出画面，不能把数值相机配置当作已消费。
