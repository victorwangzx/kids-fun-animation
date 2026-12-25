"""Humanoid joint-chain regressions. Synthetic bone names only."""
import unittest

from humanoid_joints import require_humanoid_joints


COMPLETE = [
    "root", "torso", "head",
    "upper_arm.L", "upper_arm.R", "forearm.L", "forearm.R", "hand.L", "hand.R",
    "leg.L", "leg.R", "shin.L", "shin.R",
]


class HumanoidJointTests(unittest.TestCase):
    def test_biped_without_a_knee_is_rejected(self):
        bones = [name for name in COMPLETE if not name.startswith("shin")]
        with self.assertRaises(ValueError):
            require_humanoid_joints(bones, "biped_humanoid")

    def test_complete_biped_chain_passes(self):
        report = require_humanoid_joints(COMPLETE, "human_character")
        self.assertIn("knee", report["joints"])

    def test_rigid_assembly_is_not_forced_into_a_human_chain(self):
        report = require_humanoid_joints(["chassis", "wheel.L"], "rigid_assembly")
        self.assertEqual(report["joints"], [])

    def test_extra_foot_joint_is_required_only_when_declared(self):
        with self.assertRaises(ValueError):
            require_humanoid_joints(
                COMPLETE, "biped_humanoid",
                required={"ankle": ("foot.L", "foot.R")},
            )


if __name__ == "__main__":
    unittest.main()
