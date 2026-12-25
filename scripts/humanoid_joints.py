"""Check that a humanoid rig has a separate bind for each folding joint.

Names come from the caller. This does not guess a skeleton from a mesh,
and it does not apply to vehicles, props, or rigid assemblies.
"""

REQUIRED_BIPED = {
    "neck": ("head",),
    "hip": ("leg.L", "leg.R"),
    "knee": ("shin.L", "shin.R"),
    "shoulder": ("upper_arm.L", "upper_arm.R"),
    "elbow": ("forearm.L", "forearm.R"),
    "wrist": ("hand.L", "hand.R"),
}

HUMANOID_CLASSES = {"biped_humanoid", "human_character"}


def missing_joints(bone_names, body_class="biped_humanoid", required=None):
    if body_class not in HUMANOID_CLASSES:
        return []
    names = set(bone_names)
    required = REQUIRED_BIPED if required is None else required
    missing = []
    for joint, bones in required.items():
        absent = [bone for bone in bones if bone not in names]
        if absent:
            missing.append({"joint": joint, "bones": absent})
    return missing


def require_humanoid_joints(bone_names, body_class="biped_humanoid", required=None):
    if body_class not in HUMANOID_CLASSES:
        return {"body_class": body_class, "joints": []}
    missing = missing_joints(bone_names, body_class, required)
    if missing:
        detail = ", ".join(
            f"{item['joint']} ({', '.join(item['bones'])})" for item in missing
        )
        raise ValueError(f"humanoid rig is missing joints: {detail}")
    return {
        "body_class": body_class,
        "joints": list((required or REQUIRED_BIPED).keys()),
    }
