# 3D 基础动作库生成与网页端动作审查

在角色模型完成绑定（3C）之后、进入正式镜头制作（5B）之前，先为角色生成一套可复用的标准基础动作库，并通过本地 Three.js 网页端完整呈现动作列表，方便用户直观旋转、慢放、逐帧检查并提出微调意见，避免把关节或动力链问题带入长视频渲染。

## 触发条件

- 三维角色已完成 3C 绑定并拿到主绑定文件（`*_rig.blend`）；
- 仅二维图片/绘画路线跳过本环节并在项目状态中记录跳过原因。

## 必须遵守的通用物理原则

1. **未发力手自然垂落**：所有动作中未发力或未用于平衡的手臂自然垂落于身体两侧（背后有尾巴或配重时微向前倾平衡重心，不得向后撇）。
2. **手指解剖学约束**：手指仅允许向掌心弯曲闭合，严禁向手背反折。
3. **自下而上物理动力链**：走路、跑步、起跳、摇摆等地面动作以双脚踩实地面为发力起点（解析两段 IK 锁定支撑脚、膝盖严格朝正前、绝不平移代跳），发力沿脚 → 膝 → 骨盆 → 脊柱 → 手臂 → 头 → 天线逐级带相位延迟传递。
4. **保留角色专属附属物动态**：如角色存在已定版的持续附属物动态（如 CatBot 的 12 节尾巴呼吸摆），采样并完整保留其四元数动态，不得在生成基础动作时丢失。

## 执行步骤

1. **准备角色配置文件**：参照 `/Users/admin/Documents/Codex/tools/character-motion-kit/profiles/catbot_v1_14.json`，为当前角色创建 `rig_profile.json`（登记 `rig_blend`、骨骼名映射、`finger_curl_sign`、`stance` 脚踝站立坐标与 `preserve_bones`）。
2. **生成基础动作库与多段 GLB**：调用通用动作工具包批量生成基础动作（默认包含 `idle_breathe`、`walk_loop`、`run_loop`、`jump`、`wave_hello`、`happy_sway`，并可按角色特点追加专属动作）：

```bash
/Applications/Blender.app/Contents/MacOS/Blender --background \
  --python /Users/admin/Documents/Codex/tools/character-motion-kit/cli.py -- \
  --profile <project>/rig_profile.json \
  --clips idle_breathe,walk_loop,run_loop,jump,wave_hello,happy_sway \
  --out-glb <asset>/model/<Character>_actions.glb \
  --out-mp4-dir <asset>/preview/clips/
```

3. **构建并启动 Three.js 网页动作列表审查台**：使用 `web_viewer.py` 生成交互式审查网页并启动本地服务（默认 `http://127.0.0.1:8765/`）：

```bash
python3 /Users/admin/Documents/Codex/tools/character-motion-kit/web_viewer.py \
  --glb <asset>/model/<Character>_actions.glb \
  --name "<Character>" \
  --out-dir <project>/motion-review-web/
python3 -m http.server 8765 --bind 127.0.0.1 --directory <project>/motion-review-web/
```

4. **用户审查与迭代闭环**：将本地网页链接交给用户，由用户在网页端切换完整动作列表、360° 旋转、切换正/侧/背视角或 0.25x 慢放检查：
   - 若发现肩/膝关节轴向、手部穿插、手指弯曲方向或动力链异常，先修正主绑定或动作参数，重新生成 GLB 与 MP4 并刷新网页复核，**不得**将未确认版本纳入动作库；
   - 用户在对话中明确确认基本动作满意（或点名确认的动作清单）后，立即执行第 5 步自动入库，并继续调度 [04 音效制作](04-sound.md)。

5. **确认即自动纳入动作库（硬性约定）**：用户确认通过后，不再要求用户手动复制任何文件，直接运行一键入库脚本自动完成固化：

```bash
python3 /Users/admin/Documents/Codex/tools/character-motion-kit/finalize_library.py \
  --asset-root <asset> \
  --glb <asset>/model/<Character>_actions.glb \
  --character-id "<Character 版本>" \
  --rig-rel model/<Character>_rig.blend \
  --clips idle_breathe,walk_loop,run_loop,jump,wave_hello,happy_sway
```

   自动入库必须一次完成以下事项并向用户回报清单：
   - 将确认版多段动作 GLB 固化至 `<asset>/model/`；
   - 为每个确认动作在 `<asset>/motion-library/clips/<clip_id>.py` 生成独立入口文件；
   - 更新 `<asset>/motion-library/index.json` 登记每个动作的 `module`、`glb_bundle` 与 `preview_mp4`（同 id 旧条目自动替换）；
   - 清理已过时旧版本模型/视频（保留权威历史预览与定版参考图）；
   - 仅对**用户已确认**的动作自动入库，未确认或点名驳回的动作保持待调整状态并返回第 2 步重新生成。
