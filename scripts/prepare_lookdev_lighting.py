"""动画制作前灯光与电影质感准备模块（Cinematic Look-Dev Pre-Production Setup）。

把 4 个清晰自然的关键做法封装为可复用配置，在 Blender 场景完成角色缩放与摆位后、
正式预演/渲染前统一调用：

1. 清理导入自带的未缩放棚拍灯，按真实故事身高重算并挂接 Light-Linking 角色专属三点光（character_lights.py）；
2. 配置有方向性的房间暖主光 + 窗边冷轮廓光 + 实景光源 + 冷调暗部 World 环境光（拒绝平光与死黑）；
3. 启用 AgX - Medium High Contrast 色彩管理、曝光基线、shadow_pool_size>=1024 及合成器 FOG_GLOW + LIFT_GAMMA_GAIN；
4. 为各镜头相机按景别自动启用真实光学景深（DoF：全景 f/5.0、中景 f/3.5、近景/特写 f/2.4）。

在 Blender 脚本中调用示例：

    import sys
    sys.path.insert(0, "/Users/admin/.codex/skills/kids-fun-animation/scripts")
    import prepare_lookdev_lighting as lookdev

    lookdev.prepare_scene(
        scene=bpy.context.scene,
        preset="indoor_night_warm",
        characters=[
            {"armature": boldd_arm, "name": "BoldD", "facing": "-Y"},
            {"armature": ym_arm, "name": "YellowMax", "facing": "-Y"},
            {"armature": catbot_arm, "name": "CatBot", "facing": "-Y"},
        ],
    )
    lookdev.configure_camera_dof(cam_obj, target_pos=(2.45, 2.65, 1.50), scale_label="特写")

命令行独立执行示例（对已有 .blend 场景做一键准备并保存）：

    blender -b animation_scene.blend --python prepare_lookdev_lighting.py -- \
        --preset indoor_night_warm --save
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Iterable

import bpy
from mathutils import Vector

CHARACTER_LIGHTS_DIR = "/Users/admin/Documents/Codex/assets/3d-models"

PRESETS = {
    "indoor_night_warm": {
        "exposure": 0.12,
        "look": "AgX - Medium High Contrast",
        "world_color": (0.14, 0.22, 0.38, 1.0),
        "world_strength": 0.26,
        "existing_light_scale": 0.22,
        "table_lamp_energy": 35.0,
        "table_lamp_color": (1.0, 0.80, 0.52),
        "window_fill_energy": 28.0,
        "window_fill_color": (0.48, 0.68, 1.0),
        "key": {
            "name": "LookDev_WarmKey",
            "energy": 68.0,
            "color": (1.0, 0.84, 0.62),
            "size": 1.6,
            "location": (1.35, 0.75, 2.50),
            "rotation_deg": (32.0, 16.0, 0.0),
        },
        "rim": {
            "name": "LookDev_CoolWindowRim",
            "energy": 36.0,
            "color": (0.45, 0.68, 1.0),
            "size": 1.5,
            "location": (0.20, 2.00, 1.85),
            "rotation_deg": (70.0, 0.0, -90.0),
        },
        "glare_threshold": 1.15,
        "glare_mix": -0.80,
        "lift": (0.97, 0.99, 1.03),
        "gamma": (1.01, 1.00, 0.98),
        "gain": (1.04, 1.01, 0.96),
    },
    "indoor_daylight": {
        "exposure": 0.08,
        "look": "AgX - Medium High Contrast",
        "world_color": (0.38, 0.56, 0.82, 1.0),
        "world_strength": 0.30,
        "existing_light_scale": 0.55,
        "table_lamp_energy": 10.0,
        "table_lamp_color": (1.0, 0.88, 0.72),
        "window_fill_energy": 45.0,
        "window_fill_color": (0.82, 0.90, 1.0),
        "key": {
            "name": "LookDev_WarmKey",
            "energy": 85.0,
            "color": (1.0, 0.90, 0.76),
            "size": 1.8,
            "location": (0.60, 1.50, 2.40),
            "rotation_deg": (48.0, 18.0, -25.0),
        },
        "rim": {
            "name": "LookDev_CoolWindowRim",
            "energy": 30.0,
            "color": (0.60, 0.78, 1.0),
            "size": 1.6,
            "location": (3.20, 2.20, 1.90),
            "rotation_deg": (65.0, 0.0, 90.0),
        },
        "glare_threshold": 1.25,
        "glare_mix": -0.82,
        "lift": (0.98, 0.99, 1.02),
        "gamma": (1.00, 1.00, 0.99),
        "gain": (1.03, 1.01, 0.97),
    },
}

DOF_FSTOP_BY_SCALE = {
    "远景": 5.6,
    "全景": 5.0,
    "中景": 3.5,
    "近景": 2.4,
    "特写": 2.4,
}


def setup_color_and_compositor(scene: bpy.types.Scene, cfg: dict) -> None:
    """做法 3：色彩管理（AgX + Medium High Contrast）、阴影池与合成器轻电影调色。"""
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    if hasattr(scene.eevee, "shadow_pool_size"):
        scene.eevee.shadow_pool_size = "1024"

    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = cfg["exposure"]
    try:
        scene.view_settings.look = cfg["look"]
    except Exception:
        pass

    scene.use_nodes = True
    nt = scene.node_tree
    nt.nodes.clear()

    rl = nt.nodes.new("CompositorNodeRLayers")
    glare = nt.nodes.new("CompositorNodeGlare")
    glare.glare_type = "FOG_GLOW"
    glare.quality = "MEDIUM"
    glare.threshold = cfg["glare_threshold"]
    glare.mix = cfg["glare_mix"]
    glare.size = 7

    cb = nt.nodes.new("CompositorNodeColorBalance")
    cb.correction_method = "LIFT_GAMMA_GAIN"
    cb.lift = cfg["lift"]
    cb.gamma = cfg["gamma"]
    cb.gain = cfg["gain"]

    comp = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
    nt.links.new(glare.outputs["Image"], cb.inputs["Image"])
    nt.links.new(cb.outputs["Image"], comp.inputs["Image"])


def setup_environment_lighting(scene: bpy.types.Scene, cfg: dict, collection_name: str = "LookDev_Lights") -> None:
    """做法 2：冷暖分离的房间方向性主光、冷轮廓光与暗部 World 环境光。"""
    col = bpy.data.collections.get(collection_name)
    if col is None:
        col = bpy.data.collections.new(collection_name)
        scene.collection.children.link(col)

    managed_names = {cfg["key"]["name"], cfg["rim"]["name"]}
    for obj in list(bpy.data.objects):
        if obj.type != "LIGHT":
            continue
        if obj.name in managed_names:
            bpy.data.objects.remove(obj, do_unlink=True)
            continue
        # 跳过已由 character_lights 管理的专属角色灯
        if "_Light_" in obj.name:
            continue
        lname = obj.name.lower()
        if "tablelamp" in lname:
            obj.data.energy = cfg["table_lamp_energy"]
            obj.data.color = cfg["table_lamp_color"]
        elif "window" in lname:
            obj.data.energy = cfg["window_fill_energy"]
            obj.data.color = cfg["window_fill_color"]
        else:
            obj.data.energy *= cfg["existing_light_scale"]

    if scene.world and scene.world.use_nodes:
        bg = scene.world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs[0].default_value = cfg["world_color"]
            bg.inputs[1].default_value = cfg["world_strength"]

    for spec in (cfg["key"], cfg["rim"]):
        ldata = bpy.data.lights.new(spec["name"], type="AREA")
        ldata.energy = spec["energy"]
        ldata.color = spec["color"]
        ldata.size = spec["size"]
        lobj = bpy.data.objects.new(spec["name"], ldata)
        lobj.location = spec["location"]
        lobj.rotation_euler = tuple(math.radians(a) for a in spec["rotation_deg"])
        col.objects.link(lobj)


def apply_scaled_character_lights(characters: Iterable[dict]) -> None:
    """做法 1：先清除未缩放的旧角色棚拍灯，再按当前真实身高重算 Light-Linking 角色三点光。"""
    if CHARACTER_LIGHTS_DIR not in sys.path:
        sys.path.insert(0, CHARACTER_LIGHTS_DIR)
    import character_lights

    # 清除随旧角色资产导入、未按新身高缩放的旧棚拍灯，防止过曝发雾
    char_prefixes = {f"{c['name'].lower()}_light_" for c in characters if c.get("name")}
    for obj in list(bpy.data.objects):
        if obj.type == "LIGHT" and any(obj.name.lower().startswith(p) for p in char_prefixes):
            bpy.data.objects.remove(obj, do_unlink=True)

    bpy.context.view_layer.update()
    for c in characters:
        arm = c.get("armature")
        if isinstance(arm, str):
            arm = bpy.data.objects.get(arm)
        if arm is None:
            continue
        character_lights.apply(arm, name=c["name"], facing=c.get("facing", "-Y"))


def configure_camera_dof(
    cam_obj: bpy.types.Object,
    target_pos: tuple[float, float, float] | Vector,
    scale_label: str = "中景",
    fstop_override: float | None = None,
) -> None:
    """做法 4：按景别启用真实光学景深（DoF），焦点锁在当前镜头主体。"""
    cam_data = cam_obj.data
    cam_data.dof.use_dof = True
    cam_data.dof.focus_distance = (Vector(target_pos) - cam_obj.location).length
    cam_data.dof.aperture_fstop = (
        fstop_override if fstop_override is not None else DOF_FSTOP_BY_SCALE.get(scale_label, 3.5)
    )


def prepare_scene(
    scene: bpy.types.Scene,
    preset: str = "indoor_night_warm",
    characters: Iterable[dict] = (),
) -> dict:
    """一键执行动画制作前的 4 项清晰自然灯光与质感准备。"""
    if preset not in PRESETS:
        raise ValueError(f"Unknown preset '{preset}'. Choose from: {list(PRESETS)}")
    cfg = PRESETS[preset]
    setup_color_and_compositor(scene, cfg)
    setup_environment_lighting(scene, cfg)
    char_list = list(characters)
    if char_list:
        apply_scaled_character_lights(char_list)
    return {"preset": preset, "characters_lit": [c["name"] for c in char_list]}


def _parse_cli() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="Apply cinematic lookdev & scaled character lights to a Blender scene.")
    ap.add_argument("--preset", default="indoor_night_warm", choices=list(PRESETS))
    ap.add_argument("--save", action="store_true", help="Save the .blend file in place after applying setup.")
    return ap.parse_args(argv)


if __name__ == "__main__":
    args = _parse_cli()
    scene = bpy.context.scene
    # CLI 模式下自动识别场景中的常见角色骨架
    auto_chars = []
    for obj in bpy.data.objects:
        if obj.type != "ARMATURE":
            continue
        lname = obj.name.lower()
        if "boldd" in lname:
            auto_chars.append({"armature": obj, "name": "BoldD", "facing": "-Y"})
        elif "yellowmax" in lname:
            auto_chars.append({"armature": obj, "name": "YellowMax", "facing": "-Y"})
        elif "catbot" in lname:
            auto_chars.append({"armature": obj, "name": "CatBot", "facing": "-Y"})
    res = prepare_scene(scene, preset=args.preset, characters=auto_chars)
    print("LOOKDEV_PREPARE_DONE:", res)
    if args.save:
        bpy.ops.wm.save_mainfile()
