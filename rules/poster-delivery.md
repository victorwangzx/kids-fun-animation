# 动画海报与首帧交付

[5A海报环节](../stages/05a-poster.md)与动画制作必读。用户明确增加海报交付，并允许将海报作为动画第一帧；因此本Skill新成片默认同时交付独立海报PNG及同图首帧视频。旧已批准项目不追改；只要策划时不擅自制作成品。

构图与艺术方法必读[故事驱动电影海报设计](poster-art-direction.md)，研究来源见[北美官方样本观察](../references/north-american-animation-posters.md)。

## 设计与原作身份

海报按项目spec尺寸制作，新项目为3:4、1080×1440。以片名、一句Tagline、原角色与独立海报视觉构成单一视觉焦点，Tagline占唯一辅助文案层级，不另加第二条宣传语；不泄露必须留给故事揭示的关键结果。海报独立于影片场景，用宿主ImageGen生成电影海报画面；输入原角色视图并保持原作特色，允许独立背景／概念舞台。角色、道具、场景与光色必须由ImageGen生成统一完整画面；原角色视图仅作身份参考，不拼接Blender渲染、原模型透明图层或影片截图。生成失败时按既定设计重新生成整张画面。

## Tagline：一句海报引言

每张新海报除片名外，必须有一句Tagline；是贴合故事气质、吸引观众的短句，不要求完整交代剧情，不把Plot Outline/长梗概缩印上去。IMDb对Tagline的说明见[官方指南](https://origin-help.imdb.com/article/contribution/titles/taglines-taglines/G6ZXC4NF9NUDSTZX)。本模块只借鉴含义，不表示向IMDb投稿或引用他片原句。

从当前故事的愿望、情绪、反差或小悬念中原创提炼，默认用孩子看得懂的中文，建议约8—20字，可按表达与排版适当调整。不得虚构角色能力、夸大故事事件、泄露关键解法/结局或照抄他片宣传语。海报只显示短句本身，不印“Tagline”“Plot”等字段名；通常低于片名层级，必要时自然分成两行，不为挤成一行过度缩字。

第2阶段形成候选，5A结合最终片名与画面完成；QA核对短句与故事气质一致、无无依据承诺/剧透，并在实际PNG及缩略图检查文字、中文禁则、遮挡与自然背景上的文字可读性。更改Tagline须重新排版海报、更新同图首帧及相关QA；不能只改布局JSON却保留旧图片。

渲染底图不包含最终中文，片名与Tagline使用[电影海报文字规则](poster-typography.md)及其参数JSON。新海报默认无文字底板，片名用指定阿里字体、字号/字色和可选柔投影，Tagline以统一字号黑字/白字直置于自然安静区；这项用户明确选择优先于此前宿主营销封面样式，仅作用于本Skill电影海报。
默认无版权、作者、制作署名；用户明确要求时才加入并记录授权来源。标题不遮挡脸部、关键手部或故事道具，中文禁则、缩略图可读性、文字边界按实际输出核验；禁止用合成粗体加重本已粗重的标题字体。海报QA由QA执行，不逐次要求孩子确认排版。

## 与视频时间线的关系

新成片在project.json设置`poster_mode: first-frame-v1`。先正常渲染完整动画，保留动画原始首帧。仅在最终合成／导出时，用独立海报替换输出视频第0个显示帧；这样缩略图可以显示海报。不得将Blender动画首帧设计／渲染为海报，不把动画第2帧改作新的起点。第0个显示帧完整展示同一张海报，无淡入、黑帧、片名晚出现或变形裁切；预演可同比缩小，成片使用原尺寸。默认仅第0帧（1/fps秒）作为海报，正文从下一帧可见；不默认另加一秒片头、暂停配音/动作、移动音符或增加第9镜。动画与声音时间线保持原位，覆盖仅作用于最终输出的首个视觉帧；不为海报重新编排动画开场。

若项目明确希望海报停留更久，先在同一spec/动作/镜头/声音时间线内设计；不能在合成结束后临时插图导致时长和同步变化。本协议默认一帧，并不宣称观众能在正常播放的1/fps秒内读完片名；独立海报用于静态查看与缩略图。

## 实际文件与资产

- `poster`：最终不透明PNG，通过检查后放final/，宽高与spec一致；独立可直接使用。
- `poster_layout`：过程JSON，新项目schema为`kfa-poster-4`，design按艺术指导填写、typography按文字规则绑定真实阿里字体与无底板设置，width/height、title和tagline均非空、include_authorship布尔、font_artifacts为非空已登记字体artifact键列表；字体键使用poster-input:font:*。署名为true时另登记poster-authorship-record实际用户指令，不能用通用署名偏好冒充授权。
- 新项目设置`poster_design_mode: imagegen-poster-v1`，layout.image_mode设`whole-imagegen-v1`。`poster-input:generation-record`须为`kfa-poster-generation-2`，记录真实工具/提示词/原作身份参考、`whole_image=true`、`generated_sha256`、`render_sha256`、`normalization=ffmpeg-fit-lanczos-v1`。`poster-input:generated`为ImageGen生成的完整无字电影海报；`poster-input:render`仅为该整图按固定FFmpeg Lanczos适配规格后的无字底图，不得叠加其他画面。`poster_whole.py`在实际消费者与preview/final门禁中对照规范化像素，拒绝生成背景后拼入角色/道具。原作视图使用`poster-input:reference:*`，字体使用`poster-input:font:*`；新ImageGen海报不得登记poster-input:scene、character-layer、object-layer或composite-layer。
- `poster_qa`：按通用checks保存真实方法、实际图像/字体/原作来源、原尺寸与缩略图查看结果、片名与Tagline一致性、排版/身份/遮挡/无未授权署名结论和报告。poster_qa可在预演前检查PNG与真实来源，不要求输入尚未产生的preview/animation_scene；实际首帧由后续机器检查。poster及全部poster-input:*纳入preview与final依赖，不能改图后沿用旧QA。

预演封面须在合成前按同一明确缩放算法准备到目标尺寸，避免浏览器隐式缩放与验收参考使用不同滤镜。Remotion合成此类中文封面时显式使用PNG中间帧（`--image-format=png`），防止默认JPEG中间帧叠加有损编码损伤字边；最终视频仍可使用已批准的H.264设置。首帧相似性失败先比较已缩放源PNG与参考、再比较实际编码帧，定位缩放/中间图/编码影响，修实际消费者；不得调宽门槛替代修复。

preview门禁先验证poster文件PNG结构/实际宽高、布局/字体引用和poster_qa，再实际解码预演第0帧，与同尺寸缩放的海报做数值相似性检查；final对实际MP4第0显示帧再验一次。不依赖截图、容器thumbnail或合成配置。FFmpeg有损编码可产生像素差异，数值检查只证明定义范围内的相似，不自动证明文字语义与艺术效果；明显不匹配须修复合成或编码，不能直接调宽阈值绕过。其余动作/身份/音频门禁不变。

final/自动允许且必须包含登记的video及poster，layout、Blender工程、字体、QA、首帧抽图和过程文件放相应过程目录，不加入delivery_extras冒充成品。海报和影片分别提供链接；如仅海报完成，明确其范围，不能称全片完成。

兼容：已批准的kfa-poster-1/2/3保留原图，不自动补字或改影片；新海报使用kfa-poster-4，tagline、本片design及typography必填，旧schema不得用来绕过新项目要求。
