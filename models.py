"""Centimeter/inch polyhedral character models, full multi-joint rigs & animations (Player, 7 Enemies, 6 Bosses)."""

from __future__ import annotations

import argparse
import math
from pathlib import Path

from panda3d.core import NodePath, Vec3

from geometry import make_weapon_viewmodels
from rig_core import (
    CM,
    RigAssembly,
    _loft_rings_cm,
    make_armor_pauldron_cm,
    make_articulated_hand_cm,
    make_articulated_heel_cm,
    make_articulated_toe_cm,
    make_beveled_plate_cm,
    make_chamfered_limb_cm,
    make_curved_blade_cm,
    make_joint_housing_cm,
    make_ring_torus_cm,
    make_sculpted_helm_cm,
    make_sculpted_torso_cm,
    make_serrated_sawblade_cm,
    make_wing_segment_cm,
)


def _attach_pair(asm: RigAssembly, joint: str, pair: tuple[NodePath, object], pos_cm=(0.0, 0.0, 0.0), hpr=(0.0, 0.0, 0.0)) -> NodePath:
    np, rec = pair
    return asm.attach_part(joint, np, rec, pos_cm=pos_cm, hpr=hpr)


# ==============================================================================
# PLAYER MODEL (185 cm / 72.8 in Articulated ULTRAKILL War Machine, 40 Joints)
# ==============================================================================

class PlayerModel:
    """High-poly centimeter-sculpted 3rd-person player rig holding active weapon & Feedbacker arm."""

    def __init__(self, parent: NodePath) -> None:
        cobalt = (0.14, 0.38, 0.82, 1.0)
        cobalt_dark = (0.09, 0.22, 0.52, 1.0)
        steel = (0.14, 0.16, 0.22, 1.0)
        trim = (0.38, 0.44, 0.56, 1.0)
        gold = (1.0, 0.86, 0.18, 1.0)
        cyan = (0.20, 0.94, 1.0, 1.0)
        crimson = (0.98, 0.14, 0.24, 1.0)

        asm = RigAssembly("player_war_machine", "player", parent, height_cm=185.0)
        self.rig_assembly = asm
        self.root = asm.root
        self.joints = asm.joints

        # Spine & Head chain
        self.pelvis_pivot = asm.add_joint("pelvis", None, (0.0, 0.0, 95.0), dof="H/P/R+Z", limits_deg="root", role="Center of mass & pelvic carriage")
        _attach_pair(
            asm,
            "pelvis",
            _loft_rings_cm(
                "p_pelvis",
                [(-10.0, 14.0, 11.0, 0.0, 0.0), (-2.0, 21.0, 15.0, 0.0, 0.0), (9.0, 22.0, 16.0, 0.0, 1.0), (15.0, 18.0, 14.0, 0.0, 0.0)],
                segments=16,
                color=steel,
                subdiv=1,
            ),
        )
        _attach_pair(
            asm,
            "pelvis",
            make_beveled_plate_cm("p_codpiece", [(-6.0, -10.0), (6.0, -10.0), (11.0, 8.0), (-11.0, 8.0)], depth_cm=7.0, chamfer_cm=1.2, curve_x=0.8, color=cobalt),
            pos_cm=(0.0, 14.0, 2.0),
        )

        self.spine_pivot = asm.add_joint("spine_lower", "pelvis", (0.0, 0.0, 11.0), dof="H/P/R", limits_deg="H:+-45 P:+-35 R:+-20", role="Upper/lower body twist split")
        _attach_pair(
            asm,
            "spine_lower",
            _loft_rings_cm(
                "p_waist",
                [(0.0, 16.0, 13.0, 0.0, 0.0), (10.0, 18.5, 14.5, 0.0, 1.0), (20.0, 23.0, 17.0, 0.0, 2.0)],
                segments=16,
                color=steel,
                ridge_amp=0.04,
                ridge_freq=6,
                subdiv=1,
            ),
        )

        self.torso_pivot = asm.add_joint("chest", "spine_lower", (0.0, 0.0, 18.0), dof="H/P/R", limits_deg="P:+-35 R:+-20", role="Armored chest cuirass & blood core")
        _attach_pair(
            asm,
            "chest",
            make_sculpted_torso_cm(
                "p_cuirass",
                height_cm=42.0,
                waist_w_cm=21.0,
                chest_w_cm=31.0,
                depth_cm=19.5,
                color=cobalt,
                trim_color=cobalt_dark,
                crest_color=crimson,
                emissive_crest=False,
                segments=18,
                subdiv=1,
            ),
        )

        # Emissive blood core scaled dynamically via blood_core_pivot
        self.blood_core_pivot = NodePath("p_blood_core_pivot")
        self.blood_core_pivot.reparentTo(self.torso_pivot)
        core_np, core_rec = make_beveled_plate_cm(
            "p_blood_core",
            [(-6.5, 16.0), (6.5, 16.0), (8.5, 25.0), (0.0, 31.0), (-8.5, 25.0)],
            depth_cm=3.6,
            chamfer_cm=0.8,
            color=crimson,
            emissive=True,
        )
        core_np.setPos(0.0, 24.5 * CM, 0.0)
        core_np.reparentTo(self.blood_core_pivot)
        asm.parts.append(core_rec)
        asm.parts[-1].joint = "chest"

        self.neck_pivot = asm.add_joint("neck", "chest", (0.0, 1.5, 41.0), dof="H/P", limits_deg="H:+-30 P:+-25", role="Cervical actuator pitch")
        _attach_pair(asm, "neck", make_joint_housing_cm("p_neck_sock", 9.0, color=steel))

        self.head_pivot = asm.add_joint("head", "neck", (0.0, 0.5, 7.0), dof="H/P/R", limits_deg="P:+-55 H:+-60", role="V1 optic camera helm")
        _attach_pair(
            asm,
            "head",
            make_sculpted_helm_cm("p_helm", width_cm=28.0, height_cm=30.0, depth_cm=33.0, primary_color=cobalt, accent_color=gold, style="visor_knight", subdiv=1),
            pos_cm=(0.0, 1.0, 12.0),
        )
        for sx in (-1.0, 1.0):
            _attach_pair(
                asm,
                "head",
                make_curved_blade_cm(
                    f"p_hfin_{int(sx)}",
                    [(sx * 13.0, -2.0, 17.0), (sx * 17.0, -10.0, 27.0), (sx * 18.0, -19.0, 36.0)],
                    [(2.4, 3.6), (1.6, 2.5), (0.6, 0.8)],
                    color=trim,
                ),
            )

        # 8 Two-Segment Hinged Wings (17 joints total)
        self.wings_pivot = asm.add_joint("wing_pack", "chest", (0.0, -20.5, 28.0), dof="P", limits_deg="P:+-20", role="Dorsal flight thruster mount")
        _attach_pair(
            asm,
            "wing_pack",
            _loft_rings_cm("p_wing_hub", [(-13.0, 11.0, 9.0, 0.0, 0.0), (0.0, 15.0, 12.0, 0.0, 0.0), (13.0, 11.0, 9.0, 0.0, 0.0)], segments=12, color=steel),
        )

        self.wings_l: list[tuple[NodePath, NodePath]] = []
        self.wings_r: list[tuple[NodePath, NodePath]] = []
        wing_configs = ((52.0, 56.0, 22.0, -14.0), (62.0, 64.0, 8.0, -18.0), (56.0, 58.0, -8.0, -16.0), (46.0, 48.0, -24.0, -12.0))
        for side_sign, lst, tag in ((-1.0, self.wings_l, "l"), (1.0, self.wings_r, "r")):
            for idx, (inner_cm, outer_cm, pitch_deg, sweep_deg) in enumerate(wing_configs):
                wj = asm.add_joint(
                    f"wing_{tag}_{idx}",
                    "wing_pack",
                    (side_sign * 9.0, -4.0, 6.0 - idx * 5.5),
                    dof="H/R",
                    limits_deg="H:+-45 R:+-35",
                    role=f"Inner wing blade {idx} ({tag.upper()})",
                    initial_hpr=(side_sign * sweep_deg, 0.0, side_sign * pitch_deg),
                )
                vcol = gold if idx % 2 == 0 else cyan
                _attach_pair(asm, f"wing_{tag}_{idx}", make_wing_segment_cm(f"p_wi_{tag}_{idx}", side_sign, inner_cm, 14.0, vcol, steel))

                wmid = asm.add_joint(
                    f"wing_{tag}_{idx}_mid",
                    f"wing_{tag}_{idx}",
                    (side_sign * inner_cm, -3.5, 2.0),
                    dof="H/R",
                    limits_deg="H:+-35",
                    role=f"Outer feather hinge {idx} ({tag.upper()})",
                )
                _attach_pair(asm, f"wing_{tag}_{idx}_mid", make_wing_segment_cm(f"p_wo_{tag}_{idx}", side_sign, outer_cm, 12.0, vcol, steel))
                lst.append((wj, wmid))

        # Left Arm: Feedbacker Parry Arm (clavicle_l -> shoulder_l -> elbow_l -> wrist_l -> fingers_l)
        self.clav_l_pivot = asm.add_joint("clavicle_l", "chest", (-20.0, 1.0, 32.0), dof="H/R", limits_deg="H:+-25", role="Left scapular protraction")
        self.arm_l_pivot = asm.add_joint("shoulder_l", "clavicle_l", (-14.0, 1.0, -1.0), dof="H/P/R", limits_deg="P:-60..145", role="Feedbacker shoulder gimbal")
        _attach_pair(asm, "shoulder_l", make_joint_housing_cm("p_sh_l", 10.5, color=steel))
        _attach_pair(asm, "shoulder_l", make_armor_pauldron_cm("p_pd_l", 14.5, 17.5, cobalt, trim), pos_cm=(-3.0, 0.0, 2.0), hpr=(0.0, 0.0, 18.0))
        _attach_pair(asm, "shoulder_l", make_chamfered_limb_cm("p_upper_l", 30.0, 9.2, 8.4, 7.4, steel, cobalt, segments=12))

        self.elbow_l_pivot = asm.add_joint("elbow_l", "shoulder_l", (0.0, 0.0, -30.0), dof="P", limits_deg="P:0..135", role="Feedbacker hydraulic elbow")
        _attach_pair(asm, "elbow_l", make_joint_housing_cm("p_elb_l", 7.6, color=steel))
        _attach_pair(asm, "elbow_l", make_chamfered_limb_cm("p_fore_l", 29.0, 8.6, 9.2, 7.6, steel, cobalt_dark, segments=12))
        _attach_pair(
            asm,
            "elbow_l",
            _loft_rings_cm("p_fb_cuff", [(-2.5, 9.2, 9.2, 0.0, 0.0), (2.5, 9.2, 9.2, 0.0, 0.0)], segments=14, color=cyan, emissive=True),
            pos_cm=(0.0, 0.0, -24.5),
        )

        self.wrist_l_pivot = asm.add_joint("wrist_l", "elbow_l", (0.0, 0.0, -29.0), dof="H/P/R", limits_deg="R:+-80 P:+-45", role="Feedbacker wrist swivel")
        _attach_pair(asm, "wrist_l", make_joint_housing_cm("p_wr_l", 6.2, color=trim))

        self.fingers_l_pivot = asm.add_joint("fingers_l", "wrist_l", (0.0, 0.5, -2.5), dof="P", limits_deg="P:0..75", role="Articulated Feedbacker fist & knuckles")
        _attach_pair(asm, "fingers_l", make_articulated_hand_cm("p_fb_hand", scale=1.05, color=cobalt, accent_color=cyan, emissive_accent=True))

        # Right Arm: Weapon Arm (clavicle_r -> shoulder_r -> elbow_r -> wrist_r -> weapon_mount)
        self.clav_r_pivot = asm.add_joint("clavicle_r", "chest", (20.0, 1.0, 32.0), dof="H/R", limits_deg="H:+-25", role="Right scapular protraction")
        self.arm_r_pivot = asm.add_joint("shoulder_r", "clavicle_r", (14.0, 1.0, -1.0), dof="H/P/R", limits_deg="P:-45..150", role="Weapon arm shoulder pitch/yaw")
        _attach_pair(asm, "shoulder_r", make_joint_housing_cm("p_sh_r", 10.5, color=steel))
        _attach_pair(asm, "shoulder_r", make_armor_pauldron_cm("p_pd_r", 14.5, 17.5, cobalt, trim), pos_cm=(3.0, 0.0, 2.0), hpr=(0.0, 0.0, -18.0))
        _attach_pair(asm, "shoulder_r", make_chamfered_limb_cm("p_upper_r", 30.0, 9.2, 8.4, 7.4, steel, cobalt, segments=12))

        self.elbow_r_pivot = asm.add_joint("elbow_r", "shoulder_r", (0.0, 0.0, -30.0), dof="P", limits_deg="P:0..130", role="Weapon forearm hinge")
        _attach_pair(asm, "elbow_r", make_joint_housing_cm("p_elb_r", 7.6, color=steel))
        _attach_pair(asm, "elbow_r", make_chamfered_limb_cm("p_fore_r", 29.0, 8.6, 9.2, 7.6, steel, cobalt_dark, segments=12))

        self.wrist_r_pivot = asm.add_joint("wrist_r", "elbow_r", (0.0, 0.0, -29.0), dof="H/P/R", limits_deg="R:+-45 P:+-45", role="Weapon grip wrist")
        _attach_pair(asm, "wrist_r", make_articulated_hand_cm("p_hand_r", scale=0.92, color=cobalt, accent_color=trim, emissive_accent=False))

        self.weapon_mount = asm.add_joint(
            "weapon_mount",
            "wrist_r",
            (0.0, 5.0, -7.0),
            dof="P/R",
            limits_deg="aligned -90P",
            role="3rd-person weapon hardpoint",
            initial_hpr=(0.0, -90.0, 0.0),
        )
        self.weapons = make_weapon_viewmodels()
        self.current_weapon = "revolver"
        for wname, (wroot, _, _) in self.weapons.items():
            wroot.setScale(1.55)
            wroot.setPos(0.0, 0.08, 0.04)
            wroot.reparentTo(self.weapon_mount)
            if wname == self.current_weapon:
                wroot.show()
            else:
                wroot.hide()

        # Left & Right Articulated Legs (hip -> knee -> ankle -> toe)
        for side_sign, tag in ((-1.0, "l"), (1.0, "r")):
            hip_j = asm.add_joint(f"hip_{tag}", "pelvis", (side_sign * 17.0, 0.0, -2.0), dof="H/P/R", limits_deg="P:-65..95 R:+-25", role=f"{tag.upper()} hip ball socket")
            _attach_pair(asm, f"hip_{tag}", make_joint_housing_cm(f"p_hip_{tag}", 11.2, color=steel))
            _attach_pair(asm, f"hip_{tag}", make_chamfered_limb_cm(f"p_thigh_{tag}", 44.0, 12.8, 11.2, 9.4, steel, cobalt, segments=12))

            knee_j = asm.add_joint(f"knee_{tag}", f"hip_{tag}", (0.0, 0.0, -44.0), dof="P", limits_deg="P:-135..0", role=f"{tag.upper()} knee hinge")
            _attach_pair(asm, f"knee_{tag}", make_joint_housing_cm(f"p_kn_{tag}", 9.6, color=trim))
            _attach_pair(asm, f"knee_{tag}", make_chamfered_limb_cm(f"p_shin_{tag}", 42.0, 9.8, 10.2, 7.6, steel, cobalt_dark, segments=12))

            ankle_j = asm.add_joint(f"ankle_{tag}", f"knee_{tag}", (0.0, 0.0, -42.0), dof="P/R", limits_deg="P:-45..45", role=f"{tag.upper()} ankle & heel spur")
            _attach_pair(asm, f"ankle_{tag}", make_articulated_heel_cm(f"p_heel_{tag}", 1.0, steel, cobalt))

            toe_j = asm.add_joint(f"toe_{tag}", f"ankle_{tag}", (0.0, 11.5, -2.5), dof="P", limits_deg="P:-20..55", role=f"{tag.upper()} boot toe hinge")
            _attach_pair(asm, f"toe_{tag}", make_articulated_toe_cm(f"p_toe_{tag}", 1.0, steel, cobalt))

            setattr(self, f"leg_{tag}_pivot", hip_j)
            setattr(self, f"knee_{tag}_pivot", knee_j)
            setattr(self, f"foot_{tag}_pivot", ankle_j)
            setattr(self, f"toe_{tag}_pivot", toe_j)

        self._stride_phase = 0.0
        self._pelvis_yaw_lag = 0.0

    def select_weapon(self, name: str) -> None:
        if name not in self.weapons:
            return
        self.current_weapon = name
        for wname, (wroot, _, _) in self.weapons.items():
            if wname == name:
                wroot.show()
            else:
                wroot.hide()

    def get_muzzle_world_pos(self, render: NodePath) -> Vec3:
        _, muzzle, _ = self.weapons[self.current_weapon]
        return muzzle.getPos(render)

    def set_visible(self, visible: bool) -> None:
        if visible:
            self.root.show()
        else:
            self.root.hide()

    def update(
        self,
        dt: float,
        pos: Vec3,
        vel: Vec3,
        yaw: float,
        pitch: float,
        grounded: bool,
        is_sliding: bool,
        slam_active: bool,
        dash_active: float,
        parry_anim: float,
        recoil_kick: float,
        blood_frac: float,
        blood_frenzy: bool,
        elapsed_time: float,
        coin_anim: float = 0.0,
        reload_timer: float = 0.0,
        wall_jump_anim: float = 0.0,
        ability_anim: float = 0.0,
    ) -> None:
        self.root.setPos(pos)
        self.root.setH(yaw)

        horiz_spd = math.hypot(vel.x, vel.y)
        if grounded and not is_sliding and horiz_spd > 0.6:
            self._stride_phase += dt * min(16.0, 5.5 + horiz_spd * 0.48)
        stride_amp = min(1.0, horiz_spd / 15.0) if (grounded and not is_sliding) else 0.0

        # Upper/lower body strafe yaw lag (pelvis aligns toward movement, chest locks back to aim yaw)
        target_lag = 0.0
        if horiz_spd > 2.2 and not is_sliding:
            move_yaw = math.degrees(math.atan2(-vel.x, vel.y))
            diff = ((move_yaw - yaw + 180.0) % 360.0) - 180.0
            if diff > 95.0:
                diff -= 180.0
            elif diff < -95.0:
                diff += 180.0
            target_lag = max(-38.0, min(38.0, diff * 0.65))
        self._pelvis_yaw_lag += (target_lag - self._pelvis_yaw_lag) * min(1.0, max(0.05, dt * 11.0))

        pelvis_z = 0.95 + math.sin(elapsed_time * 3.0) * 0.015
        lower_p = -1.5 + math.sin(elapsed_time * 3.0) * 0.8
        chest_p = -1.5
        chest_r = 0.0
        pelvis_r = 0.0

        if is_sliding:
            pelvis_z = 0.46
            lower_p = 18.0
            chest_p = 14.0
            self.leg_l_pivot.setHpr(0.0, 74.0, -8.0)
            self.knee_l_pivot.setP(-12.0)
            self.foot_l_pivot.setP(18.0)
            self.toe_l_pivot.setP(10.0)
            self.leg_r_pivot.setHpr(0.0, -28.0, 12.0)
            self.knee_r_pivot.setP(-62.0)
            self.foot_r_pivot.setP(-10.0)
            self.toe_r_pivot.setP(28.0)
        elif slam_active:
            pelvis_z = 0.88
            lower_p = -14.0
            chest_p = -12.0
            self.leg_l_pivot.setHpr(0.0, 34.0, -6.0)
            self.knee_l_pivot.setP(-72.0)
            self.foot_l_pivot.setP(-18.0)
            self.toe_l_pivot.setP(-10.0)
            self.leg_r_pivot.setHpr(0.0, 34.0, 6.0)
            self.knee_r_pivot.setP(-72.0)
            self.foot_r_pivot.setP(-18.0)
            self.toe_r_pivot.setP(-10.0)
        elif dash_active > 0.0:
            pelvis_z = 0.90
            lower_p = -11.0
            chest_p = -10.0
            self.leg_l_pivot.setHpr(0.0, -26.0, -5.0)
            self.knee_l_pivot.setP(-38.0)
            self.foot_l_pivot.setP(-12.0)
            self.toe_l_pivot.setP(-18.0)
            self.leg_r_pivot.setHpr(0.0, 20.0, 5.0)
            self.knee_r_pivot.setP(-44.0)
            self.foot_r_pivot.setP(-12.0)
            self.toe_r_pivot.setP(-14.0)
        elif wall_jump_anim > 0.0 and not grounded:
            wp = math.sin(min(1.0, wall_jump_anim / 0.26) * math.pi)
            pelvis_z = 0.96
            lower_p = -6.0
            chest_p = -4.0
            pelvis_r = 16.0 * wp
            self.leg_l_pivot.setHpr(0.0, 42.0 * wp, -8.0)
            self.knee_l_pivot.setP(-68.0)
            self.foot_l_pivot.setP(-18.0)
            self.toe_l_pivot.setP(-16.0)
            self.leg_r_pivot.setHpr(0.0, -24.0 * wp, 8.0)
            self.knee_r_pivot.setP(-22.0)
            self.foot_r_pivot.setP(-24.0)
            self.toe_r_pivot.setP(-20.0)
        elif not grounded:
            pelvis_z = 0.96
            lower_p = -4.0
            chest_p = -4.0
            self.leg_l_pivot.setHpr(0.0, 28.0, -4.0)
            self.knee_l_pivot.setP(-54.0)
            self.foot_l_pivot.setP(-15.0)
            self.toe_l_pivot.setP(18.0)
            self.leg_r_pivot.setHpr(0.0, -14.0, 4.0)
            self.knee_r_pivot.setP(-26.0)
            self.foot_r_pivot.setP(-12.0)
            self.toe_r_pivot.setP(-14.0)
        else:
            s = math.sin(self._stride_phase)
            c = math.cos(self._stride_phase)
            pelvis_z += abs(s) * 0.045 * stride_amp
            lower_p -= 6.0 * stride_amp
            chest_p -= 5.0 * stride_amp
            chest_r = -4.0 * s * stride_amp

            l_hip = 42.0 * s * stride_amp
            r_hip = -42.0 * s * stride_amp
            l_knee = -max(0.0, -c) * 50.0 * stride_amp - 6.0 * stride_amp
            r_knee = -max(0.0, c) * 50.0 * stride_amp - 6.0 * stride_amp

            self.leg_l_pivot.setHpr(0.0, l_hip, 0.0)
            self.knee_l_pivot.setP(l_knee)
            self.foot_l_pivot.setP(-l_hip * 0.35 - l_knee * 0.2)
            self.toe_l_pivot.setP(max(0.0, -l_hip) * 0.55)

            self.leg_r_pivot.setHpr(0.0, r_hip, 0.0)
            self.knee_r_pivot.setP(r_knee)
            self.foot_r_pivot.setP(-r_hip * 0.35 - r_knee * 0.2)
            self.toe_r_pivot.setP(max(0.0, -r_hip) * 0.55)

        total_torso_p = lower_p + chest_p
        self.pelvis_pivot.setZ(pelvis_z)
        self.pelvis_pivot.setH(self._pelvis_yaw_lag)
        self.pelvis_pivot.setR(pelvis_r)
        self.spine_pivot.setHpr(-self._pelvis_yaw_lag * 0.55, lower_p, 0.0)
        self.torso_pivot.setHpr(-self._pelvis_yaw_lag * 0.45, chest_p, chest_r)

        # Neck + Head divide pitch naturally
        head_pitch = max(-45.0, min(55.0, pitch * 0.72 - total_torso_p * 0.85))
        self.neck_pivot.setP(head_pitch * 0.35)
        self.head_pivot.setP(head_pitch * 0.65)

        # Right Weapon Arm + Reload Dip + Wrist Roll
        reload_dip = math.sin(min(1.0, reload_timer / 0.7) * math.pi) if (reload_timer > 0.0 and self.current_weapon == "smg") else 0.0
        self.clav_r_pivot.setH(-4.0 - recoil_kick * 18.0)
        aim_p = 84.0 + pitch - total_torso_p + recoil_kick * 85.0 - reload_dip * 38.0
        self.arm_r_pivot.setHpr(-4.0, aim_p, -4.0)
        self.elbow_r_pivot.setP(8.0 + recoil_kick * 45.0 + reload_dip * 42.0)
        self.wrist_r_pivot.setHpr(0.0, -recoil_kick * 18.0, 25.0 * reload_dip)

        # Left Feedbacker Arm: Parry thrust, Coin Toss, Blood Ability cast, or Weapon-aware Grip
        two_handed = self.current_weapon in ("shotgun", "smg", "rail", "rocket")
        if parry_anim > 0.0:
            prog = 1.0 - max(0.0, min(1.0, parry_anim / 0.22))
            thrust = math.sin(prog * math.pi)
            self.clav_l_pivot.setH(18.0 * thrust)
            self.arm_l_pivot.setHpr(16.0 * thrust, 22.0 + 74.0 * thrust + pitch * 0.5 - total_torso_p, 6.0)
            self.elbow_l_pivot.setP(48.0 * (1.0 - thrust))
            self.wrist_l_pivot.setP(18.0 * thrust)
            self.fingers_l_pivot.setP(65.0 * (1.0 - thrust))
        elif coin_anim > 0.0:
            flick = math.sin(min(1.0, coin_anim / 0.24) * math.pi)
            self.clav_l_pivot.setH(8.0 * flick)
            self.arm_l_pivot.setHpr(10.0, 54.0 + 48.0 * flick + pitch * 0.3, 10.0)
            self.elbow_l_pivot.setP(58.0 * (1.0 - flick * 0.6))
            self.wrist_l_pivot.setP(35.0 * flick)
            self.fingers_l_pivot.setP(10.0)
        elif ability_anim > 0.0:
            cast = math.sin(min(1.0, ability_anim / 0.30) * math.pi)
            self.clav_l_pivot.setH(14.0 * cast)
            self.arm_l_pivot.setHpr(-12.0 * cast, 78.0 * cast + pitch * 0.4, 24.0 * cast)
            self.elbow_l_pivot.setP(22.0)
            self.wrist_l_pivot.setP(25.0 * cast)
            self.fingers_l_pivot.setP(12.0)
        elif two_handed:
            pump_kick = recoil_kick * 40.0 if self.current_weapon == "shotgun" else 0.0
            self.clav_l_pivot.setH(8.0)
            self.arm_l_pivot.setHpr(28.0, 48.0 + pitch * 0.65 - total_torso_p - pump_kick, 14.0)
            self.elbow_l_pivot.setP(62.0 + pump_kick)
            self.wrist_l_pivot.setP(12.0)
            self.fingers_l_pivot.setP(52.0)
        else:
            swing_l = -26.0 * math.sin(self._stride_phase) * stride_amp
            self.clav_l_pivot.setH(0.0)
            self.arm_l_pivot.setHpr(6.0, 12.0 + swing_l, 8.0)
            self.elbow_l_pivot.setP(36.0)
            self.wrist_l_pivot.setP(0.0)
            self.fingers_l_pivot.setP(38.0)

        # 8 Two-Segment Wings flare & ripple with speed, air, dash & blood frenzy
        flare = (14.0 if not grounded else 0.0) + (24.0 if dash_active > 0.0 else 0.0) - (10.0 if is_sliding else 0.0)
        flutter = math.sin(elapsed_time * (11.0 if blood_frenzy else 4.2)) * (6.0 if not grounded else 2.2)
        mid_fold = -12.0 if is_sliding else (10.0 if not grounded else 2.0)
        base_sweeps = (-14.0, -18.0, -16.0, -12.0)
        for idx, ((wl_in, wl_out), (wr_in, wr_out)) in enumerate(zip(self.wings_l, self.wings_r)):
            sw = base_sweeps[idx] - flare + flutter * (1.0 if idx % 2 == 0 else -0.8)
            wl_in.setH(-sw)
            wr_in.setH(sw)
            wl_out.setH(-mid_fold + flutter * 0.5)
            wr_out.setH(mid_fold - flutter * 0.5)

        # Blood core intensity scales with held Blood & pulses during Frenzy
        pulse = 0.85 + 0.35 * blood_frac + (0.35 * abs(math.sin(elapsed_time * 14.0)) if blood_frenzy else 0.0)
        self.blood_core_pivot.setColorScale(pulse, pulse, pulse, 1.0)


# ==============================================================================
# 7 ARTICULATED ENEMY RIGS (Centimeter-Sculpted + Exact crit_sphere Z)
# ==============================================================================

def _build_striker_rig(parent: NodePath, c: tuple[float, float, float, float]) -> tuple[NodePath, dict]:
    """Crypt Acolyte (215 cm / 84.6 in, 18 joints): fluted skirt, articulated legs/arms, hood (z=182 cm) & halo."""
    dark_iron = (0.18, 0.20, 0.27, 1.0)
    trim = (0.30, 0.34, 0.44, 1.0)
    crimson = (1.0, 0.32, 0.38, 1.0)
    gold = (1.0, 0.88, 0.30, 1.0)

    asm = RigAssembly("enemy_striker", "enemy", parent, height_cm=215.0)
    pelvis = asm.add_joint("pelvis", None, (0.0, 0.0, 78.0), role="Pelvic carriage & fluted robe")
    _attach_pair(
        asm,
        "pelvis",
        _loft_rings_cm(
            "st_skirt",
            [(-56.0, 44.0, 38.0, 0.0, 0.0), (-28.0, 38.0, 32.0, 0.0, 0.0), (6.0, 32.0, 26.0, 0.0, 0.0)],
            segments=18,
            color=(c[0] * 0.72, c[1] * 0.72, c[2] * 0.78, 1.0),
            ridge_amp=0.06,
            ridge_freq=8,
            subdiv=1,
        ),
    )

    legs = {}
    for sx, tag in ((-1.0, "l"), (1.0, "r")):
        hip = asm.add_joint(f"hip_{tag}", "pelvis", (sx * 18.0, 2.0, -2.0), dof="P", limits_deg="P:+-40", role=f"Stride hip {tag.upper()}")
        _attach_pair(asm, f"hip_{tag}", make_chamfered_limb_cm(f"st_th_{tag}", 38.0, 11.0, 9.8, 8.4, dark_iron, trim, segments=10))
        knee = asm.add_joint(f"knee_{tag}", f"hip_{tag}", (0.0, 0.0, -38.0), dof="P", limits_deg="P:-95..0", role=f"Knee hinge {tag.upper()}")
        _attach_pair(asm, f"knee_{tag}", make_joint_housing_cm(f"st_kn_{tag}", 8.4, color=trim))
        _attach_pair(asm, f"knee_{tag}", make_chamfered_limb_cm(f"st_sh_{tag}", 36.0, 9.0, 8.6, 7.2, dark_iron, trim, segments=10))
        ank = asm.add_joint(f"ankle_{tag}", f"knee_{tag}", (0.0, 0.0, -36.0), dof="P", limits_deg="P:+-35", role=f"Boot ankle {tag.upper()}")
        _attach_pair(asm, f"ankle_{tag}", make_articulated_heel_cm(f"st_hl_{tag}", 0.88, dark_iron, trim))
        _attach_pair(asm, f"ankle_{tag}", make_articulated_toe_cm(f"st_to_{tag}", 0.88, dark_iron, trim), pos_cm=(0.0, 10.0, -2.0))
        legs[f"leg_{tag}"], legs[f"knee_{tag}"], legs[f"ankle_{tag}"] = hip, knee, ank

    spine = asm.add_joint("spine", "pelvis", (0.0, 0.0, 10.0), dof="P/R", role="Lower waist flex")
    chest = asm.add_joint("chest", "spine", (0.0, 0.0, 18.0), dof="P/R", role="Acolyte armored cuirass")
    _attach_pair(asm, "chest", make_sculpted_torso_cm("st_cuirass", 56.0, 29.0, 43.0, 24.0, c, dark_iron, crimson, emissive_crest=True, segments=16, subdiv=1))
    _attach_pair(asm, "chest", _loft_rings_cm("st_collar", [(50.0, 38.0, 30.0, 0.0, -2.0), (62.0, 44.0, 34.0, 0.0, -4.0), (68.0, 36.0, 28.0, 0.0, -5.0)], segments=16, color=dark_iron))

    arms = {}
    for sx, tag in ((-1.0, "l"), (1.0, "r")):
        sh = asm.add_joint(f"shoulder_{tag}", "chest", (sx * 54.0, 0.0, 40.0), dof="H/P/R", role=f"Casting shoulder {tag.upper()}", initial_hpr=(sx * -6.0, 74.0, 0.0))
        _attach_pair(asm, f"shoulder_{tag}", make_joint_housing_cm(f"st_sh_{tag}", 15.0, color=dark_iron))
        _attach_pair(asm, f"shoulder_{tag}", make_armor_pauldron_cm(f"st_pd_{tag}", 22.0, 26.0, dark_iron, crimson, spiked=True, emissive_trim=True))
        _attach_pair(asm, f"shoulder_{tag}", make_chamfered_limb_cm(f"st_ua_{tag}", 33.0, 12.0, 10.8, 9.6, dark_iron, trim, segments=10))
        elb = asm.add_joint(f"elbow_{tag}", f"shoulder_{tag}", (0.0, 0.0, -33.0), dof="P", role=f"Forearm hinge {tag.upper()}")
        _attach_pair(asm, f"elbow_{tag}", make_chamfered_limb_cm(f"st_fa_{tag}", 30.0, 10.0, 10.5, 9.0, dark_iron, trim, segments=10))
        wr = asm.add_joint(f"wrist_{tag}", f"elbow_{tag}", (0.0, 0.0, -30.0), dof="H/P", role=f"Plasma emitter cuff {tag.upper()}")
        _attach_pair(asm, f"wrist_{tag}", _loft_rings_cm(f"st_cuff_{tag}", [(-4.0, 13.5, 13.5, 0.0, 0.0), (4.0, 13.5, 13.5, 0.0, 0.0)], segments=14, color=crimson, emissive=True))
        arms[f"arm_{tag}"], arms[f"elbow_{tag}"], arms[f"wrist_{tag}"] = sh, elb, wr

    neck = asm.add_joint("neck", "chest", (0.0, 2.0, 56.0), dof="H/P", role="Neck articulation")
    head = asm.add_joint("head", "neck", (0.0, 0.0, 20.0), dof="H/P/R", role="Head crit core (z=182 cm)")
    _attach_pair(asm, "head", make_sculpted_helm_cm("st_head", 44.0, 52.0, 48.0, gold, dark_iron, style="hooded", subdiv=1))

    halo = asm.add_joint("halo", "chest", (0.0, -6.0, 102.0), dof="H/R", role="Spinning ritual halo (z=208 cm)", initial_hpr=(0.0, -18.0, 0.0))
    _attach_pair(asm, "halo", make_ring_torus_cm("st_halo_r", 52.0, 5.2, crimson, major_seg=24, minor_seg=10))

    rig = {"_assembly": asm, "pelvis": pelvis, "spine": spine, "torso": chest, "neck": neck, "head": head, "halo": halo, **legs, **arms}
    return asm.root, rig


def _build_rusher_rig(parent: NodePath, c: tuple[float, float, float, float]) -> tuple[NodePath, dict]:
    """Blood Ghoul (178 cm / 70.1 in, 19 joints): digitigrade legs, dorsal blades, eye (z=105 cm) & jaw."""
    ember = (1.0, 0.30, 0.08, 1.0)
    gold = (1.0, 0.94, 0.45, 1.0)
    chitin = (0.26, 0.10, 0.08, 1.0)

    asm = RigAssembly("enemy_rusher", "enemy", parent, height_cm=178.0)
    pelvis = asm.add_joint("pelvis", None, (0.0, 0.0, 62.0), role="Pelvic crouch root")

    legs = {}
    for sx, tag in ((-1.0, "l"), (1.0, "r")):
        hip = asm.add_joint(f"hip_{tag}", "pelvis", (sx * 22.0, -6.0, 0.0), dof="P", role=f"Digitigrade hip {tag.upper()}")
        _attach_pair(asm, f"hip_{tag}", make_chamfered_limb_cm(f"gh_th_{tag}", 32.0, 13.0, 11.0, 8.5, chitin, c, segments=10))
        knee = asm.add_joint(f"knee_{tag}", f"hip_{tag}", (0.0, 0.0, -32.0), dof="P", role=f"Digitigrade knee {tag.upper()}")
        _attach_pair(asm, f"knee_{tag}", make_chamfered_limb_cm(f"gh_sh_{tag}", 26.0, 9.5, 8.5, 7.0, chitin, c, segments=10))
        ank = asm.add_joint(f"ankle_{tag}", f"knee_{tag}", (0.0, 0.0, -26.0), dof="P", role=f"Talon ankle {tag.upper()}")
        _attach_pair(asm, f"ankle_{tag}", make_curved_blade_cm(f"gh_tal_{tag}", [(0.0, 0.0, 0.0), (0.0, 14.0, -4.0), (0.0, 28.0, -2.0)], [(7.0, 5.0), (5.0, 4.0), (1.0, 1.0)], color=ember, emissive=True))
        legs[f"leg_{tag}"], legs[f"knee_{tag}"], legs[f"ankle_{tag}"] = hip, knee, ank

    spine = asm.add_joint("spine", "pelvis", (0.0, 4.0, 8.0), dof="P", role="Forward hunch spine", initial_hpr=(0.0, 18.0, 0.0))
    chest = asm.add_joint("chest", "spine", (0.0, 8.0, 14.0), dof="P/R", role="Ribbed demon thorax")
    _attach_pair(
        asm,
        "chest",
        make_sculpted_torso_cm("gh_body", 52.0, 24.0, 42.0, 28.0, c, chitin, gold, emissive_crest=True, segments=18, subdiv=1),
    )
    for idx in range(4):
        _attach_pair(
            asm,
            "chest",
            make_curved_blade_cm(
                f"gh_sp_{idx}",
                [(0.0, -22.0, 4.0 + idx * 12.0), (0.0, -36.0, 11.0 + idx * 12.0), (0.0, -46.0, 19.0 + idx * 12.0)],
                [(6.0, 4.0), (4.0, 2.5), (0.8, 0.6)],
                color=gold,
                emissive=True,
            ),
        )

    neck = asm.add_joint("neck", "chest", (0.0, 12.0, 14.0), dof="H/P", role="Predator neck")
    head = asm.add_joint("head", "neck", (0.0, 6.0, 7.0), dof="H/P", role="Skull & blazing eye (z=105 cm)")
    _attach_pair(asm, "head", make_sculpted_helm_cm("gh_skull", 42.0, 38.0, 46.0, chitin, gold, style="horned_skull", subdiv=1))
    _attach_pair(asm, "head", _loft_rings_cm("gh_eye", [(-16.0, 14.0, 14.0, 0.0, 0.0), (0.0, 24.0, 24.0, 0.0, 0.0), (16.0, 14.0, 14.0, 0.0, 0.0)], segments=14, color=gold, emissive=True, smooth=True, subdiv=1), pos_cm=(0.0, 24.0, 2.0))
    jaw = asm.add_joint("jaw", "head", (0.0, 10.0, -14.0), dof="P", limits_deg="P:-45..5", role="Snapping mandible")
    _attach_pair(asm, "jaw", make_beveled_plate_cm("gh_jaw", [(-12.0, -6.0), (12.0, -6.0), (8.0, 6.0), (-8.0, 6.0)], depth_cm=16.0, chamfer_cm=1.5, color=ember, emissive=True), pos_cm=(0.0, 8.0, 0.0))

    for sx in (-1.0, 1.0):
        _attach_pair(
            asm,
            "head",
            make_curved_blade_cm(
                f"gh_horn_{int(sx)}",
                [(sx * 20.0, 2.0, 12.0), (sx * 42.0, -6.0, 34.0), (sx * 56.0, 6.0, 62.0), (sx * 46.0, 20.0, 84.0)],
                [(13.0, 12.0), (8.5, 7.5), (4.5, 4.0), (1.0, 1.0)],
                color=ember,
                emissive=True,
            ),
        )

    arms = {}
    for sx, tag in ((-1.0, "l"), (1.0, "r")):
        sh = asm.add_joint(f"shoulder_{tag}", "chest", (sx * 42.0, 12.0, 28.0), dof="H/P/R", role=f"Claw shoulder {tag.upper()}", initial_hpr=(sx * -10.0, 56.0, 0.0))
        _attach_pair(asm, f"shoulder_{tag}", make_chamfered_limb_cm(f"gh_ua_{tag}", 28.0, 11.0, 9.5, 8.5, chitin, ember, segments=10))
        elb = asm.add_joint(f"elbow_{tag}", f"shoulder_{tag}", (0.0, 0.0, -28.0), dof="P", role=f"Claw elbow {tag.upper()}")
        _attach_pair(asm, f"elbow_{tag}", make_chamfered_limb_cm(f"gh_fa_{tag}", 26.0, 9.0, 8.5, 7.0, chitin, ember, segments=10))
        claw = asm.add_joint(f"claw_{tag}", f"elbow_{tag}", (0.0, 0.0, -26.0), dof="P", role=f"Scythe talon {tag.upper()}")
        _attach_pair(asm, f"claw_{tag}", make_curved_blade_cm(f"gh_cl_{tag}", [(0.0, 0.0, 0.0), (sx * 4.0, 16.0, -20.0), (sx * 2.0, 34.0, -32.0)], [(8.0, 4.0), (5.5, 2.5), (0.8, 0.6)], color=gold, emissive=True))
        arms[f"arm_{tag}"], arms[f"elbow_{tag}"], arms[f"claw_{tag}"] = sh, elb, claw

    halo = asm.add_joint("halo", None, (0.0, 0.0, 92.0), dof="H", role="Spinning ember aura ring")
    _attach_pair(asm, "halo", make_ring_torus_cm("gh_ring_m", 68.0, 5.5, (1.0, 0.65, 0.18, 0.92), major_seg=24, minor_seg=10))

    rig = {"_assembly": asm, "pelvis": pelvis, "spine": spine, "torso": chest, "neck": neck, "head": head, "jaw": jaw, "halo": halo, **legs, **arms}
    return asm.root, rig


def _build_heavy_rig(parent: NodePath, c: tuple[float, float, float, float]) -> tuple[NodePath, dict]:
    """Stone Golem (275 cm / 108.3 in, 18 joints): siege armor, cannon forearms, head (z=238 cm) & spoked halo."""
    stone_dark = (0.22, 0.19, 0.28, 1.0)
    iron = (0.28, 0.24, 0.36, 1.0)
    mag = (0.90, 0.42, 1.0, 1.0)
    gold = (1.0, 0.92, 0.25, 1.0)

    asm = RigAssembly("enemy_heavy", "enemy", parent, height_cm=275.0)
    pelvis = asm.add_joint("pelvis", None, (0.0, 0.0, 92.0), role="Heavy golem waist chassis")
    _attach_pair(asm, "pelvis", _loft_rings_cm("hv_belt", [(-14.0, 72.0, 58.0, 0.0, 0.0), (4.0, 80.0, 64.0, 0.0, 0.0), (18.0, 74.0, 58.0, 0.0, 0.0)], segments=18, color=stone_dark))

    legs = {}
    for sx, tag in ((-1.0, "l"), (1.0, "r")):
        hip = asm.add_joint(f"hip_{tag}", "pelvis", (sx * 42.0, 0.0, -5.0), dof="P", role=f"Pillar hip {tag.upper()}")
        _attach_pair(asm, f"hip_{tag}", make_chamfered_limb_cm(f"hv_th_{tag}", 44.0, 24.0, 22.0, 20.0, stone_dark, c, segments=12))
        knee = asm.add_joint(f"knee_{tag}", f"hip_{tag}", (0.0, 0.0, -44.0), dof="P", role=f"Armored knee {tag.upper()}")
        _attach_pair(asm, f"knee_{tag}", make_joint_housing_cm(f"hv_kn_{tag}", 20.0, color=iron))
        _attach_pair(asm, f"knee_{tag}", make_chamfered_limb_cm(f"hv_sh_{tag}", 41.0, 21.0, 20.0, 18.0, stone_dark, c, segments=12))
        ank = asm.add_joint(f"ankle_{tag}", f"knee_{tag}", (0.0, 0.0, -41.0), dof="P", role=f"Siege boot {tag.upper()}")
        _attach_pair(asm, f"ankle_{tag}", make_articulated_heel_cm(f"hv_hl_{tag}", 1.45, stone_dark, iron))
        _attach_pair(asm, f"ankle_{tag}", make_articulated_toe_cm(f"hv_to_{tag}", 1.45, stone_dark, iron), pos_cm=(0.0, 15.0, -3.0))
        legs[f"leg_{tag}"], legs[f"knee_{tag}"], legs[f"ankle_{tag}"] = hip, knee, ank

    spine = asm.add_joint("spine", "pelvis", (0.0, 0.0, 14.0), dof="P/R", role="Torso waist pivot")
    chest = asm.add_joint("chest", "spine", (0.0, 0.0, 24.0), dof="P/R", role="Monolith cuirass & rune core")
    _attach_pair(asm, "chest", make_sculpted_torso_cm("hv_hull", 92.0, 68.0, 88.0, 56.0, c, iron, mag, emissive_crest=True, segments=18, subdiv=1))

    arms = {}
    for sx, tag in ((-1.0, "l"), (1.0, "r")):
        sh = asm.add_joint(f"shoulder_{tag}", "chest", (sx * 102.0, 0.0, 62.0), dof="P", role=f"Heavy pauldron {tag.upper()}", initial_hpr=(0.0, 72.0, 0.0))
        _attach_pair(asm, f"shoulder_{tag}", make_joint_housing_cm(f"hv_sh_{tag}", 28.0, color=stone_dark))
        _attach_pair(asm, f"shoulder_{tag}", make_armor_pauldron_cm(f"hv_pd_{tag}", 36.0, 40.0, iron, mag, spiked=True, emissive_trim=True))
        _attach_pair(asm, f"shoulder_{tag}", make_chamfered_limb_cm(f"hv_ua_{tag}", 36.0, 20.0, 18.0, 17.0, stone_dark, iron, segments=12))
        elb = asm.add_joint(f"elbow_{tag}", f"shoulder_{tag}", (0.0, 0.0, -36.0), dof="P", role=f"Cannon mount elbow {tag.upper()}", initial_hpr=(0.0, 12.0, 0.0))
        can = asm.add_joint(f"cannon_{tag}", f"elbow_{tag}", (0.0, 0.0, -10.0), dof="P", role=f"Rotary plasma cannon {tag.upper()}")
        _attach_pair(
            asm,
            f"cannon_{tag}",
            _loft_rings_cm(f"hv_can_{tag}", [(-56.0, 22.0, 22.0, 0.0, 0.0), (-40.0, 26.0, 26.0, 0.0, 0.0), (0.0, 22.0, 22.0, 0.0, 0.0)], segments=16, color=iron, ridge_amp=0.05, ridge_freq=6),
        )
        _attach_pair(asm, f"cannon_{tag}", _loft_rings_cm(f"hv_mr_{tag}", [(-54.0, 28.0, 28.0, 0.0, 0.0), (-42.0, 28.0, 28.0, 0.0, 0.0)], segments=14, color=mag, emissive=True))
        arms[f"arm_{tag}"], arms[f"elbow_{tag}"], arms[f"cannon_{tag}"] = sh, elb, can

    neck = asm.add_joint("neck", "chest", (0.0, 4.0, 78.0), dof="H/P", role="Golem neck joint")
    head = asm.add_joint("head", "neck", (0.0, 0.0, 30.0), dof="H/P", role="Golem crowned core (z=238 cm)")
    _attach_pair(asm, "head", make_sculpted_helm_cm("hv_helm", 72.0, 68.0, 74.0, gold, stone_dark, style="golem_crest", subdiv=1))

    halo = asm.add_joint("halo", "chest", (0.0, 0.0, 12.0), dof="H", role="Spinning arcane halo")
    _attach_pair(asm, "halo", make_ring_torus_cm("hv_halo_r", 128.0, 11.0, mag, major_seg=26, minor_seg=10))
    for k in range(6):
        ang = k * (math.pi / 3.0)
        _attach_pair(
            asm,
            "halo",
            _loft_rings_cm(f"hv_hn_{k}", [(-14.0, 10.0, 10.0, 0.0, 0.0), (14.0, 10.0, 10.0, 0.0, 0.0)], segments=10, color=gold, emissive=True),
            pos_cm=(128.0 * math.cos(ang), 128.0 * math.sin(ang), 0.0),
        )

    rig = {"_assembly": asm, "pelvis": pelvis, "spine": spine, "torso": chest, "neck": neck, "head": head, "halo": halo, **legs, **arms}
    return asm.root, rig


def _build_sniper_rig(parent: NodePath, c: tuple[float, float, float, float]) -> tuple[NodePath, dict]:
    """Rail Sentinel (228 cm / 89.8 in, 20 joints): swept fins, articulated lance arm & optic head (z=195 cm)."""
    cobalt = (0.16, 0.38, 0.72, 1.0)
    steel = (0.20, 0.25, 0.34, 1.0)
    cyan = (0.30, 0.96, 1.0, 1.0)

    asm = RigAssembly("enemy_sniper", "enemy", parent, height_cm=228.0)
    pelvis = asm.add_joint("pelvis", None, (0.0, 0.0, 90.0), role="Sentinel waist assembly")

    legs = {}
    for sx, tag in ((-1.0, "l"), (1.0, "r")):
        hip = asm.add_joint(f"hip_{tag}", "pelvis", (sx * 18.0, 0.0, 0.0), dof="P", role=f"Sniper hip {tag.upper()}")
        _attach_pair(asm, f"hip_{tag}", make_chamfered_limb_cm(f"sn_th_{tag}", 44.0, 11.0, 9.2, 7.6, steel, cobalt, segments=10))
        knee = asm.add_joint(f"knee_{tag}", f"hip_{tag}", (0.0, 0.0, -44.0), dof="P", role=f"Kneeling brace knee {tag.upper()}")
        _attach_pair(asm, f"knee_{tag}", make_joint_housing_cm(f"sn_kn_{tag}", 8.0, color=cyan))
        _attach_pair(asm, f"knee_{tag}", make_chamfered_limb_cm(f"sn_sh_{tag}", 42.0, 8.8, 8.0, 6.5, steel, cobalt, segments=10))
        ank = asm.add_joint(f"ankle_{tag}", f"knee_{tag}", (0.0, 0.0, -42.0), dof="P", role=f"Stabilizer boot {tag.upper()}")
        _attach_pair(asm, f"ankle_{tag}", make_articulated_heel_cm(f"sn_hl_{tag}", 0.86, steel, cyan))
        _attach_pair(asm, f"ankle_{tag}", make_articulated_toe_cm(f"sn_to_{tag}", 0.86, steel, cyan), pos_cm=(0.0, 10.0, -2.0))
        legs[f"leg_{tag}"], legs[f"knee_{tag}"], legs[f"ankle_{tag}"] = hip, knee, ank

    spine = asm.add_joint("spine", "pelvis", (0.0, 0.0, 10.0), dof="P", role="Torso recoil spine")
    chest = asm.add_joint("chest", "spine", (0.0, 0.0, 20.0), dof="H/P", role="Stealth sniper chassis")
    _attach_pair(asm, "chest", make_sculpted_torso_cm("sn_body", 62.0, 23.0, 38.0, 21.0, cobalt, steel, cyan, emissive_crest=True, segments=16, subdiv=1))

    fins = {}
    for sx, tag in ((-1.0, "l"), (1.0, "r")):
        fj = asm.add_joint(f"fin_{tag}", "chest", (sx * 26.0, -5.0, 44.0), dof="R", role=f"Radiator wing fin {tag.upper()}")
        _attach_pair(
            asm,
            f"fin_{tag}",
            make_curved_blade_cm(f"sn_fn_{tag}", [(0.0, 0.0, 0.0), (sx * 24.0, -9.0, 30.0), (sx * 40.0, -21.0, 64.0)], [(11.0, 5.0), (7.5, 3.5), (1.2, 0.8)], color=c, emissive=True),
        )
        fins[f"fin_{tag}"] = fj

    arm_l = asm.add_joint("shoulder_l", "chest", (-36.0, 4.0, 44.0), dof="P", role="Stabilizer shoulder L", initial_hpr=(22.0, 68.0, 0.0))
    _attach_pair(asm, "shoulder_l", make_joint_housing_cm("sn_sh_l", 11.0, color=steel))
    _attach_pair(asm, "shoulder_l", make_chamfered_limb_cm("sn_ua_l", 30.0, 9.0, 8.0, 7.0, steel, cobalt, segments=10))
    elbow_l = asm.add_joint("elbow_l", "shoulder_l", (0.0, 0.0, -30.0), dof="P", role="Support elbow L")
    _attach_pair(asm, "elbow_l", make_chamfered_limb_cm("sn_fa_l", 28.0, 8.0, 7.2, 6.2, steel, cobalt, segments=10))
    wrist_l = asm.add_joint("wrist_l", "elbow_l", (0.0, 0.0, -28.0), dof="P", role="Support wrist L")
    _attach_pair(asm, "wrist_l", make_articulated_hand_cm("sn_hl_l", 0.85, cobalt, cyan))

    arm_r = asm.add_joint("shoulder_r", "chest", (32.0, 2.0, 42.0), dof="P", role="Lance aim shoulder R", initial_hpr=(0.0, 88.0, 0.0))
    _attach_pair(asm, "shoulder_r", make_joint_housing_cm("sn_sh_r", 11.0, color=steel))
    _attach_pair(asm, "shoulder_r", make_chamfered_limb_cm("sn_ua_r", 28.0, 9.0, 8.0, 7.0, steel, cobalt, segments=10))
    elbow_r = asm.add_joint("elbow_r", "shoulder_r", (0.0, 0.0, -28.0), dof="P", role="Lance elbow R")
    _attach_pair(asm, "elbow_r", make_chamfered_limb_cm("sn_fa_r", 26.0, 8.0, 7.2, 6.2, steel, cobalt, segments=10))
    wrist_r = asm.add_joint("wrist_r", "elbow_r", (0.0, 0.0, -26.0), dof="P", role="Lance trigger wrist R")
    lance = asm.add_joint("lance_barrel", "wrist_r", (0.0, 4.0, -4.0), dof="P", role="Electromagnetic rail lance barrel", initial_hpr=(0.0, -90.0, 0.0))
    _attach_pair(
        asm,
        "lance_barrel",
        _loft_rings_cm("sn_lance", [(-35.0, 8.0, 10.0, 0.0, 0.0), (10.0, 9.0, 12.0, 0.0, 0.0), (95.0, 7.0, 8.0, 0.0, 0.0), (118.0, 4.0, 5.0, 0.0, 0.0)], segments=14, color=steel),
    )
    for ry in (35.0, 65.0, 92.0):
        _attach_pair(asm, "lance_barrel", _loft_rings_cm(f"sn_lr_{int(ry)}", [(-3.0, 11.0, 11.0, 0.0, 0.0), (3.0, 11.0, 11.0, 0.0, 0.0)], segments=14, color=cyan, emissive=True), pos_cm=(0.0, ry, 0.0), hpr=(0.0, 90.0, 0.0))

    neck = asm.add_joint("neck", "chest", (0.0, 2.0, 50.0), dof="H/P", role="Optical turret neck")
    head = asm.add_joint("head", "neck", (0.0, 0.0, 25.0), dof="H/P", role="Diamond sniper optic (z=195 cm)")
    _attach_pair(asm, "head", make_sculpted_helm_cm("sn_visor", 44.0, 46.0, 50.0, cobalt, cyan, style="optic_diamond", subdiv=1))

    rig = {
        "_assembly": asm,
        "pelvis": pelvis,
        "spine": spine,
        "torso": chest,
        "neck": neck,
        "head": head,
        "arm_l": arm_l,
        "elbow_l": elbow_l,
        "wrist_l": wrist_l,
        "arm_r": arm_r,
        "elbow_r": elbow_r,
        "wrist_r": wrist_r,
        "lance": lance,
        **fins,
        **legs,
    }
    return asm.root, rig


def _build_drone_rig(parent: NodePath, c: tuple[float, float, float, float]) -> tuple[NodePath, dict]:
    """Hellfire Drone (160 cm / 63.0 in, 11 joints): central orb (z=80 cm), vectoring quad thrusters & stabilizer ring."""
    gunmetal = (0.20, 0.22, 0.28, 1.0)
    trim = (0.32, 0.34, 0.42, 1.0)
    gold = (1.0, 0.84, 0.24, 1.0)
    orange = (1.0, 0.42, 0.14, 1.0)

    asm = RigAssembly("enemy_drone", "enemy", parent, height_cm=160.0)
    chassis = asm.add_joint("chassis", None, (0.0, 0.0, 80.0), dof="H/P/R", role="Airborne drone gyro center (z=80 cm)")
    _attach_pair(
        asm,
        "chassis",
        _loft_rings_cm(
            "dr_core",
            [(-42.0, 26.0, 26.0, 0.0, 0.0), (-22.0, 48.0, 46.0, 0.0, 0.0), (0.0, 54.0, 52.0, 0.0, 0.0), (22.0, 48.0, 46.0, 0.0, 0.0), (40.0, 24.0, 24.0, 0.0, 0.0)],
            segments=20,
            color=gunmetal,
            subdiv=1,
        ),
    )

    eye = asm.add_joint("eye_gimbal", "chassis", (0.0, 38.0, 0.0), dof="H/P", role="Tracking optic eye (crit center)")
    _attach_pair(asm, "eye_gimbal", _loft_rings_cm("dr_eye", [(-22.0, 18.0, 18.0, 0.0, 0.0), (0.0, 28.0, 28.0, 0.0, 0.0), (22.0, 18.0, 18.0, 0.0, 0.0)], segments=16, color=gold, emissive=True, smooth=True, subdiv=1))

    thrusters: list[NodePath] = []
    for idx, ang_deg in enumerate((45.0, 135.0, 225.0, 315.0)):
        ar = math.radians(ang_deg)
        ca, sa = math.cos(ar), math.sin(ar)
        asm.add_joint(f"strut_{idx}", "chassis", (ca * 40.0, sa * 40.0, 2.0), dof="fixed", role=f"Outrigger pylon {idx}")
        _attach_pair(asm, f"strut_{idx}", make_curved_blade_cm(f"dr_st_{idx}", [(0.0, 0.0, 0.0), (ca * 18.0, sa * 18.0, 4.0), (ca * 24.0, sa * 24.0, -4.0)], [(7.0, 5.0), (6.0, 4.5), (6.0, 5.0)], color=trim))
        tj = asm.add_joint(f"thruster_{idx}", f"strut_{idx}", (ca * 24.0, sa * 24.0, -4.0), dof="P/R", role=f"Vectored thruster bell {idx}")
        _attach_pair(
            asm,
            f"thruster_{idx}",
            _loft_rings_cm(f"dr_pod_{idx}", [(-26.0, 15.0, 15.0, 0.0, 0.0), (-10.0, 12.0, 12.0, 0.0, 0.0), (14.0, 14.0, 14.0, 0.0, 0.0), (24.0, 8.0, 8.0, 0.0, 0.0)], segments=14, color=c, emissive=True),
        )
        thrusters.append(tj)

    halo = asm.add_joint("halo", "chassis", (0.0, 0.0, 0.0), dof="H", role="Spinning stabilizer ring")
    _attach_pair(asm, "halo", make_ring_torus_cm("dr_halo_r", 92.0, 7.0, orange, major_seg=26, minor_seg=10))

    rig = {"_assembly": asm, "torso": chassis, "head": eye, "halo": halo, "thrusters": thrusters}
    return asm.root, rig


def _build_berserker_rig(parent: NodePath, c: tuple[float, float, float, float]) -> tuple[NodePath, dict]:
    """Sawblade Brute (220 cm / 86.6 in, 20 joints): twin 18-tooth vertex sawblades & horned helm (z=185 cm)."""
    dark_red = (0.28, 0.10, 0.14, 1.0)
    bone = (0.95, 0.88, 0.68, 1.0)
    crimson = (1.0, 0.22, 0.25, 1.0)
    saw_col = (1.0, 0.62, 0.16, 1.0)

    asm = RigAssembly("enemy_berserker", "enemy", parent, height_cm=220.0)
    pelvis = asm.add_joint("pelvis", None, (0.0, 0.0, 78.0), role="Brute pelvic anchor")

    legs = {}
    for sx, tag in ((-1.0, "l"), (1.0, "r")):
        hip = asm.add_joint(f"hip_{tag}", "pelvis", (sx * 28.0, 0.0, 0.0), dof="P", role=f"Charge hip {tag.upper()}")
        _attach_pair(asm, f"hip_{tag}", make_chamfered_limb_cm(f"bz_th_{tag}", 38.0, 16.0, 14.0, 12.0, dark_red, c, segments=12))
        knee = asm.add_joint(f"knee_{tag}", f"hip_{tag}", (0.0, 0.0, -38.0), dof="P", role=f"Knee hinge {tag.upper()}")
        _attach_pair(asm, f"knee_{tag}", make_joint_housing_cm(f"bz_kn_{tag}", 12.0, color=bone))
        _attach_pair(asm, f"knee_{tag}", make_chamfered_limb_cm(f"bz_sh_{tag}", 36.0, 13.0, 12.0, 10.5, dark_red, c, segments=12))
        ank = asm.add_joint(f"ankle_{tag}", f"knee_{tag}", (0.0, 0.0, -36.0), dof="P", role=f"Heavy boot {tag.upper()}")
        _attach_pair(asm, f"ankle_{tag}", make_articulated_heel_cm(f"bz_hl_{tag}", 1.15, dark_red, bone))
        _attach_pair(asm, f"ankle_{tag}", make_articulated_toe_cm(f"bz_to_{tag}", 1.15, dark_red, bone), pos_cm=(0.0, 13.0, -2.5))
        legs[f"leg_{tag}"], legs[f"knee_{tag}"], legs[f"ankle_{tag}"] = hip, knee, ank

    spine = asm.add_joint("spine", "pelvis", (0.0, 0.0, 10.0), dof="P", role="Forward lunge spine")
    chest = asm.add_joint("chest", "spine", (0.0, 0.0, 18.0), dof="P/R", role="Armored gore cuirass")
    _attach_pair(asm, "chest", make_sculpted_torso_cm("bz_cuirass", 66.0, 42.0, 62.0, 36.0, c, dark_red, bone, segments=18, subdiv=1))

    arms = {}
    for sx, tag in ((-1.0, "l"), (1.0, "r")):
        sh = asm.add_joint(f"shoulder_{tag}", "chest", (sx * 68.0, 4.0, 48.0), dof="P", role=f"Saw shoulder {tag.upper()}", initial_hpr=(0.0, 68.0, 0.0))
        _attach_pair(asm, f"shoulder_{tag}", make_joint_housing_cm(f"bz_sh_{tag}", 20.0, color=dark_red))
        _attach_pair(asm, f"shoulder_{tag}", make_armor_pauldron_cm(f"bz_pd_{tag}", 28.0, 30.0, dark_red, bone, spiked=True))
        _attach_pair(asm, f"shoulder_{tag}", make_chamfered_limb_cm(f"bz_ua_{tag}", 30.0, 15.0, 13.0, 11.5, dark_red, c, segments=10))
        elb = asm.add_joint(f"elbow_{tag}", f"shoulder_{tag}", (0.0, 0.0, -30.0), dof="P", role=f"Saw forearm hinge {tag.upper()}")
        _attach_pair(asm, f"elbow_{tag}", make_chamfered_limb_cm(f"bz_fa_{tag}", 28.0, 13.0, 12.0, 10.5, dark_red, c, segments=10))
        wr = asm.add_joint(f"wrist_{tag}", f"elbow_{tag}", (0.0, 0.0, -28.0), dof="H/P", role=f"Saw mount wrist {tag.upper()}")
        saw = asm.add_joint(f"saw_{tag}", f"wrist_{tag}", (sx * 8.0, 2.0, -8.0), dof="P", role=f"18-tooth circular sawblade {tag.upper()}")
        _attach_pair(asm, f"saw_{tag}", make_serrated_sawblade_cm(f"bz_saw_{tag}", outer_r_cm=45.0, inner_r_cm=33.0, teeth=18, color=saw_col))
        arms[f"arm_{tag}"], arms[f"elbow_{tag}"], arms[f"wrist_{tag}"], arms[f"saw_{tag}"] = sh, elb, wr, saw

    neck = asm.add_joint("neck", "chest", (0.0, 4.0, 52.0), dof="H/P", role="Brute neck")
    head = asm.add_joint("head", "neck", (0.0, 0.0, 27.0), dof="H/P", role="Horned helm (z=185 cm)")
    _attach_pair(asm, "head", make_sculpted_helm_cm("bz_helm", 56.0, 48.0, 58.0, crimson, bone, style="brute_helm", subdiv=1))
    for sx in (-1.0, 1.0):
        _attach_pair(asm, "head", make_curved_blade_cm(f"bz_horn_{int(sx)}", [(sx * 22.0, 2.0, 14.0), (sx * 38.0, 8.0, 42.0), (sx * 32.0, 18.0, 70.0)], [(11.0, 10.0), (6.0, 5.5), (1.2, 1.2)], color=bone))

    rig = {"_assembly": asm, "pelvis": pelvis, "spine": spine, "torso": chest, "neck": neck, "head": head, **legs, **arms}
    return asm.root, rig


def _build_bomber_rig(parent: NodePath, c: tuple[float, float, float, float]) -> tuple[NodePath, dict]:
    """Blight Mortar (230 cm / 90.6 in, 20 joints): pulsing blight tank, gimballed mortar barrel & head (z=195 cm)."""
    olive = (0.24, 0.28, 0.22, 1.0)
    iron = (0.32, 0.36, 0.28, 1.0)
    visor = (1.0, 0.95, 0.35, 1.0)

    asm = RigAssembly("enemy_bomber", "enemy", parent, height_cm=230.0)
    pelvis = asm.add_joint("pelvis", None, (0.0, 0.0, 80.0), role="Mortar carrier hips")

    legs = {}
    for sx, tag in ((-1.0, "l"), (1.0, "r")):
        hip = asm.add_joint(f"hip_{tag}", "pelvis", (sx * 30.0, 0.0, 0.0), dof="P", role=f"Stout hip {tag.upper()}")
        _attach_pair(asm, f"hip_{tag}", make_chamfered_limb_cm(f"bm_th_{tag}", 39.0, 17.0, 15.0, 13.0, olive, iron, segments=12))
        knee = asm.add_joint(f"knee_{tag}", f"hip_{tag}", (0.0, 0.0, -39.0), dof="P", role=f"Brace knee {tag.upper()}")
        _attach_pair(asm, f"knee_{tag}", make_joint_housing_cm(f"bm_kn_{tag}", 13.0, color=iron))
        _attach_pair(asm, f"knee_{tag}", make_chamfered_limb_cm(f"bm_sh_{tag}", 37.0, 14.0, 13.0, 11.5, olive, iron, segments=12))
        ank = asm.add_joint(f"ankle_{tag}", f"knee_{tag}", (0.0, 0.0, -37.0), dof="P", role=f"Siege boot {tag.upper()}")
        _attach_pair(asm, f"ankle_{tag}", make_articulated_heel_cm(f"bm_hl_{tag}", 1.15, olive, iron))
        _attach_pair(asm, f"ankle_{tag}", make_articulated_toe_cm(f"bm_to_{tag}", 1.15, olive, iron), pos_cm=(0.0, 13.0, -2.5))
        legs[f"leg_{tag}"], legs[f"knee_{tag}"], legs[f"ankle_{tag}"] = hip, knee, ank

    spine = asm.add_joint("spine", "pelvis", (0.0, 0.0, 10.0), dof="P", role="Mortar torso spine")
    chest = asm.add_joint("chest", "spine", (0.0, 0.0, 18.0), dof="P/R", role="Armored carapace")
    _attach_pair(asm, "chest", make_sculpted_torso_cm("bm_cara", 78.0, 48.0, 60.0, 42.0, olive, iron, c, emissive_crest=True, segments=18, subdiv=1))

    tank = asm.add_joint("tank", "chest", (0.0, -44.0, 38.0), dof="scale", role="Volatile glowing blight vat")
    _attach_pair(asm, "tank", _loft_rings_cm("bm_tank_m", [(-46.0, 36.0, 36.0, 0.0, 0.0), (-20.0, 50.0, 50.0, 0.0, 0.0), (18.0, 50.0, 50.0, 0.0, 0.0), (46.0, 36.0, 36.0, 0.0, 0.0)], segments=18, color=c, emissive=True, smooth=True, subdiv=1))

    turret = asm.add_joint("mortar_turret", "chest", (0.0, 14.0, 74.0), dof="H", role="Dorsal mortar azimuth")
    barrel = asm.add_joint("mortar_barrel", "mortar_turret", (0.0, 4.0, 6.0), dof="P", role="Mortar elevation tube", initial_hpr=(0.0, -38.0, 0.0))
    _attach_pair(asm, "mortar_barrel", _loft_rings_cm("bm_tube", [(-42.0, 28.0, 28.0, 0.0, 0.0), (0.0, 25.0, 25.0, 0.0, 0.0), (32.0, 30.0, 30.0, 0.0, 0.0), (44.0, 34.0, 34.0, 0.0, 0.0)], segments=16, color=iron, ridge_amp=0.04, ridge_freq=8))

    arms = {}
    for sx, tag in ((-1.0, "l"), (1.0, "r")):
        sh = asm.add_joint(f"shoulder_{tag}", "chest", (sx * 60.0, 4.0, 48.0), dof="P", role=f"Arm shoulder {tag.upper()}", initial_hpr=(sx * -8.0, 32.0, 0.0))
        _attach_pair(asm, f"shoulder_{tag}", make_joint_housing_cm(f"bm_sh_{tag}", 17.0, color=iron))
        _attach_pair(asm, f"shoulder_{tag}", make_chamfered_limb_cm(f"bm_ua_{tag}", 30.0, 13.0, 11.0, 9.5, olive, iron, segments=10))
        elb = asm.add_joint(f"elbow_{tag}", f"shoulder_{tag}", (0.0, 0.0, -30.0), dof="P", role=f"Forearm hinge {tag.upper()}")
        _attach_pair(asm, f"elbow_{tag}", make_chamfered_limb_cm(f"bm_fa_{tag}", 28.0, 11.0, 10.0, 9.0, olive, iron, segments=10))
        wr = asm.add_joint(f"wrist_{tag}", f"elbow_{tag}", (0.0, 0.0, -28.0), dof="P", role=f"Clamped fist {tag.upper()}")
        _attach_pair(asm, f"wrist_{tag}", make_articulated_hand_cm(f"bm_hd_{tag}", 1.1, olive, iron, emissive_accent=False))
        arms[f"arm_{tag}"], arms[f"elbow_{tag}"], arms[f"wrist_{tag}"] = sh, elb, wr

    neck = asm.add_joint("neck", "chest", (0.0, 14.0, 60.0), dof="H/P", role="Head turret neck")
    head = asm.add_joint("head", "neck", (0.0, 0.0, 27.0), dof="H/P", role="Glowing mortar optic dome (z=195 cm)")
    _attach_pair(asm, "head", make_sculpted_helm_cm("bm_dome", 58.0, 44.0, 58.0, visor, c, style="mortar_dome", subdiv=1))

    rig = {"_assembly": asm, "pelvis": pelvis, "spine": spine, "torso": chest, "neck": neck, "head": head, "tank": tank, "turret": turret, "tube": barrel, **legs, **arms}
    return asm.root, rig


def build_enemy_rig(kind: str, base_color: tuple[float, float, float, float]) -> tuple[NodePath, dict]:
    builders = {
        "striker": _build_striker_rig,
        "rusher": _build_rusher_rig,
        "heavy": _build_heavy_rig,
        "sniper": _build_sniper_rig,
        "drone": _build_drone_rig,
        "berserker": _build_berserker_rig,
        "bomber": _build_bomber_rig,
    }
    return builders.get(kind, _build_striker_rig)(NodePath(f"wrap_{kind}"), base_color)


def animate_enemy_rig(
    kind: str,
    rig: dict,
    age: float,
    move_speed: float,
    charge_timer: float = 0.0,
    lunge_timer: float = 0.0,
) -> None:
    stride = min(1.0, move_speed / 8.0)
    phase = age * (9.5 if kind in ("rusher", "berserker") else 6.8)
    s = math.sin(phase)
    c = math.cos(phase)

    if "leg_l" in rig and "leg_r" in rig:
        amp = 36.0 if kind in ("rusher", "berserker") else 24.0
        rig["leg_l"].setP(amp * s * stride)
        rig["leg_r"].setP(-amp * s * stride)
        if "knee_l" in rig and "knee_r" in rig:
            rig["knee_l"].setP(-max(0.0, -c) * 32.0 * stride)
            rig["knee_r"].setP(-max(0.0, c) * 32.0 * stride)
        if "ankle_l" in rig and "ankle_r" in rig:
            rig["ankle_l"].setP(-amp * 0.35 * s * stride)
            rig["ankle_r"].setP(amp * 0.35 * s * stride)

    if kind == "striker":
        rig["torso"].setP(-4.0 * stride + math.sin(age * 3.0) * 2.0)
        rig["arm_l"].setP(72.0 + 8.0 * math.sin(age * 4.0))
        rig["arm_r"].setP(72.0 - 8.0 * math.sin(age * 4.0))
        rig["elbow_l"].setP(18.0 + 6.0 * math.cos(age * 4.0))
        rig["elbow_r"].setP(18.0 - 6.0 * math.cos(age * 4.0))
        rig["halo"].setR(age * 70.0)
    elif kind == "rusher":
        rig["torso"].setP(-22.0 - (14.0 if lunge_timer > 0 else 4.0 * stride))
        rig["arm_l"].setP(56.0 + 28.0 * math.sin(age * 11.0))
        rig["arm_r"].setP(56.0 - 28.0 * math.sin(age * 11.0))
        rig["elbow_l"].setP(22.0 + 16.0 * math.cos(age * 11.0))
        rig["elbow_r"].setP(22.0 - 16.0 * math.cos(age * 11.0))
        if "jaw" in rig:
            rig["jaw"].setP(-22.0 * abs(math.sin(age * 7.0)))
        rig["halo"].setH(age * 240.0)
    elif kind == "heavy":
        rig["torso"].setR(3.5 * s * stride)
        rig["arm_l"].setP(72.0 + 6.0 * math.sin(age * 3.2))
        rig["arm_r"].setP(72.0 - 6.0 * math.sin(age * 3.2))
        rig["cannon_l"].setP(4.0 * math.cos(age * 3.2))
        rig["cannon_r"].setP(-4.0 * math.cos(age * 3.2))
        rig["halo"].setH(age * 95.0)
    elif kind == "sniper":
        brace = 12.0 if charge_timer > 0.0 else 0.0
        rig["pelvis"].setZ(0.84 if brace > 0 else 0.90)
        rig["torso"].setP(brace)
        rig["arm_r"].setP(88.0 + brace * 0.35)
        rig["arm_l"].setP(68.0 + brace * 0.35)
        if "fin_l" in rig:
            flap = 8.0 if brace > 0 else 2.5 * math.sin(age * 3.0)
            rig["fin_l"].setR(-flap)
            rig["fin_r"].setR(flap)
    elif kind == "drone":
        rig["torso"].setR(10.0 * math.sin(age * 2.2) * max(0.3, stride))
        rig["halo"].setH(age * 150.0)
        for idx, tj in enumerate(rig.get("thrusters", [])):
            tj.setP(8.0 * math.sin(age * 5.0 + idx))
    elif kind == "berserker":
        lean = -22.0 if lunge_timer > 0.0 else -8.0 * stride
        rig["torso"].setP(lean)
        spin = age * 540.0
        rig["saw_l"].setP(spin)
        rig["saw_r"].setP(-spin)
        rig["arm_l"].setP(68.0 + 18.0 * s * stride)
        rig["arm_r"].setP(68.0 - 18.0 * s * stride)
        rig["elbow_l"].setP(18.0 + 12.0 * abs(s))
        rig["elbow_r"].setP(18.0 + 12.0 * abs(c))
    elif kind == "bomber":
        rig["torso"].setP(-4.0 * stride + math.sin(age * 3.4) * 2.5)
        pulse = 0.90 + 0.14 * math.sin(age * 6.5)
        rig["tank"].setScale(pulse, pulse, pulse)
        rig["tube"].setP(-38.0 + 6.0 * math.sin(age * 3.5))


# ==============================================================================
# 6 ARTICULATED BOSS RIGS (Centimeter-Sculpted + Exact crit_sphere Z)
# ==============================================================================

def _build_iron_warden_rig(parent: NodePath, c: tuple[float, float, float, float]) -> tuple[NodePath, dict]:
    """Iron Warden (460 cm / 181.1 in, 21 joints): siege colossus, dual mortars & core (z=415 cm)."""
    iron = (0.24, 0.22, 0.28, 1.0)
    steel = (0.34, 0.30, 0.38, 1.0)
    gold = (1.0, 0.90, 0.28, 1.0)
    flame = (1.0, 0.35, 0.25, 1.0)

    asm = RigAssembly("boss_iron_warden", "boss", parent, height_cm=460.0)
    pelvis = asm.add_joint("pelvis", None, (0.0, 0.0, 165.0), role="Colossus pelvic carriage")

    legs = {}
    for sx, tag in ((-1.0, "l"), (1.0, "r")):
        hip = asm.add_joint(f"hip_{tag}", "pelvis", (sx * 82.0, 0.0, 0.0), dof="P", role=f"Titan hip {tag.upper()}")
        _attach_pair(asm, f"hip_{tag}", make_chamfered_limb_cm(f"bw_th_{tag}", 82.0, 44.0, 40.0, 36.0, iron, steel, segments=14))
        knee = asm.add_joint(f"knee_{tag}", f"hip_{tag}", (0.0, 0.0, -82.0), dof="P", role=f"Siege knee {tag.upper()}")
        _attach_pair(asm, f"knee_{tag}", make_joint_housing_cm(f"bw_kn_{tag}", 36.0, color=steel))
        _attach_pair(asm, f"knee_{tag}", make_chamfered_limb_cm(f"bw_sh_{tag}", 76.0, 38.0, 36.0, 32.0, iron, steel, segments=14))
        ank = asm.add_joint(f"ankle_{tag}", f"knee_{tag}", (0.0, 0.0, -76.0), dof="P", role=f"Siege boot {tag.upper()}")
        _attach_pair(asm, f"ankle_{tag}", make_articulated_heel_cm(f"bw_hl_{tag}", 2.4, iron, c))
        _attach_pair(asm, f"ankle_{tag}", make_articulated_toe_cm(f"bw_to_{tag}", 2.4, iron, c), pos_cm=(0.0, 26.0, -5.0))
        legs[f"leg_{tag}"], legs[f"knee_{tag}"], legs[f"ankle_{tag}"] = hip, knee, ank

    spine = asm.add_joint("spine", "pelvis", (0.0, 0.0, 22.0), dof="P", role="Heavy torso waist")
    chest = asm.add_joint("chest", "spine", (0.0, 0.0, 45.0), dof="P/R", role="Vaulted siege furnace torso")
    _attach_pair(asm, "chest", make_sculpted_torso_cm("bw_cuirass", 140.0, 98.0, 144.0, 88.0, c, steel, flame, emissive_crest=True, segments=20, subdiv=1))

    arms = {}
    for sx, tag in ((-1.0, "l"), (1.0, "r")):
        sh = asm.add_joint(f"shoulder_{tag}", "chest", (sx * 168.0, 0.0, 102.0), dof="P", role=f"Heavy pauldron {tag.upper()}", initial_hpr=(0.0, 22.0, 0.0))
        _attach_pair(asm, f"shoulder_{tag}", make_joint_housing_cm(f"bw_sh_{tag}", 48.0, color=steel))
        _attach_pair(asm, f"shoulder_{tag}", make_armor_pauldron_cm(f"bw_pd_{tag}", 65.0, 72.0, steel, c, spiked=True))
        _attach_pair(asm, f"shoulder_{tag}", make_chamfered_limb_cm(f"bw_ua_{tag}", 74.0, 34.0, 30.0, 26.0, iron, steel, segments=12))
        mortar = asm.add_joint(f"mortar_{tag}", f"shoulder_{tag}", (0.0, -10.0, 68.0), dof="P", role=f"Shoulder siege mortar {tag.upper()}", initial_hpr=(0.0, 35.0, 0.0))
        _attach_pair(asm, f"mortar_{tag}", _loft_rings_cm(f"bw_mort_{tag}", [(-55.0, 30.0, 30.0, 0.0, 0.0), (55.0, 38.0, 38.0, 0.0, 0.0)], segments=16, color=iron))
        elb = asm.add_joint(f"elbow_{tag}", f"shoulder_{tag}", (0.0, 0.0, -74.0), dof="P", role=f"Siege elbow {tag.upper()}")
        _attach_pair(asm, f"elbow_{tag}", make_chamfered_limb_cm(f"bw_fa_{tag}", 68.0, 28.0, 26.0, 22.0, iron, steel, segments=12))
        wr = asm.add_joint(f"wrist_{tag}", f"elbow_{tag}", (0.0, 0.0, -68.0), dof="P", role=f"Crusher fist {tag.upper()}")
        _attach_pair(asm, f"wrist_{tag}", make_articulated_hand_cm(f"bw_hd_{tag}", 2.2, iron, flame, emissive_accent=True))
        arms[f"arm_{tag}"], arms[f"elbow_{tag}"], arms[f"wrist_{tag}"], arms[f"mortar_{tag}"] = sh, elb, wr, mortar

    neck = asm.add_joint("neck", "chest", (0.0, 0.0, 128.0), dof="H/P", role="Colossus neck collar")
    head = asm.add_joint("head", "neck", (0.0, 0.0, 55.0), dof="H/P", role="Reactor core head (z=415 cm)")
    _attach_pair(asm, "head", make_sculpted_helm_cm("bw_core", 120.0, 108.0, 120.0, gold, flame, style="titan_crown", subdiv=1))
    crown = asm.add_joint("crown", "head", (0.0, 0.0, 32.0), dof="H", role="Spinning iron crown")
    _attach_pair(asm, "crown", make_ring_torus_cm("bw_crown_r", 86.0, 10.0, flame, major_seg=24, minor_seg=10))

    rig = {"_assembly": asm, "pelvis": pelvis, "spine": spine, "torso": chest, "neck": neck, "head": head, "crown": crown, **legs, **arms}
    return asm.root, rig


def _build_chrono_lich_rig(parent: NodePath, c: tuple[float, float, float, float]) -> tuple[NodePath, dict]:
    """Chrono Lich (430 cm / 169.3 in, 19 joints): arcane robe flaps, dual orb wrists, skull (z=355 cm) & astrolabes."""
    robe_col = (0.22, 0.14, 0.36, 1.0)
    gold = (1.0, 0.85, 0.25, 1.0)
    cyan = (0.35, 0.95, 1.0, 1.0)
    violet = (0.72, 0.34, 1.0, 1.0)

    asm = RigAssembly("boss_chrono_lich", "boss", parent, height_cm=430.0)
    pelvis = asm.add_joint("pelvis", None, (0.0, 0.0, 150.0), role="Hovering lich base")
    for tag, pos_cm in (("robe_f", (0.0, 55.0, -10.0)), ("robe_b", (0.0, -55.0, -10.0)), ("robe_l", (-55.0, 0.0, -10.0)), ("robe_r", (55.0, 0.0, -10.0))):
        asm.add_joint(tag, "pelvis", pos_cm, dof="P/R", role=f"Swaying robe hem ({tag})")
        _attach_pair(asm, tag, make_beveled_plate_cm(f"cl_{tag}", [(-44.0, -125.0), (44.0, -125.0), (30.0, 0.0), (-30.0, 0.0)], depth_cm=14.0, chamfer_cm=2.5, color=robe_col))

    spine = asm.add_joint("spine", "pelvis", (0.0, 0.0, 25.0), dof="P", role="Arcane waist")
    chest = asm.add_joint("chest", "spine", (0.0, 0.0, 45.0), dof="P/R", role="Fluted arcane cuirass")
    _attach_pair(asm, "chest", make_sculpted_torso_cm("cl_robe_top", 92.0, 72.0, 62.0, 52.0, robe_col, violet, cyan, emissive_crest=True, segments=20, subdiv=1))
    collar = asm.add_joint("collar", "chest", (0.0, -4.0, 82.0), dof="P", role="High mystic collar")
    _attach_pair(asm, "collar", _loft_rings_cm("cl_col_m", [(0.0, 68.0, 56.0, 0.0, -5.0), (28.0, 86.0, 68.0, 0.0, -10.0), (42.0, 74.0, 58.0, 0.0, -12.0)], segments=20, color=violet, emissive=True))

    arms = {}
    for sx, tag in ((-1.0, "l"), (1.0, "r")):
        sh = asm.add_joint(f"shoulder_{tag}", "chest", (sx * 82.0, 5.0, 62.0), dof="H/P/R", role=f"Caster shoulder {tag.upper()}", initial_hpr=(sx * -14.0, 52.0, 0.0))
        _attach_pair(asm, f"shoulder_{tag}", make_armor_pauldron_cm(f"cl_pd_{tag}", 36.0, 42.0, robe_col, violet, spiked=True, emissive_trim=True))
        _attach_pair(asm, f"shoulder_{tag}", make_chamfered_limb_cm(f"cl_ua_{tag}", 58.0, 18.0, 16.0, 14.0, robe_col, violet, segments=12))
        elb = asm.add_joint(f"elbow_{tag}", f"shoulder_{tag}", (0.0, 0.0, -58.0), dof="P", role=f"Spell elbow {tag.upper()}")
        _attach_pair(asm, f"elbow_{tag}", make_chamfered_limb_cm(f"cl_fa_{tag}", 54.0, 15.0, 14.0, 12.0, robe_col, violet, segments=12))
        wr = asm.add_joint(f"wrist_{tag}", f"elbow_{tag}", (0.0, 0.0, -54.0), dof="H/P", role=f"Mana wrist {tag.upper()}")
        _attach_pair(asm, f"wrist_{tag}", make_articulated_hand_cm(f"cl_hd_{tag}", 1.5, robe_col, cyan, emissive_accent=True))
        orb = asm.add_joint(f"orb_{tag}", f"wrist_{tag}", (0.0, 0.0, -20.0), dof="H", role=f"Orbiting focus orb {tag.upper()}")
        _attach_pair(asm, f"orb_{tag}", _loft_rings_cm(f"cl_orb_{tag}", [(-18.0, 16.0, 16.0, 0.0, 0.0), (0.0, 22.0, 22.0, 0.0, 0.0), (18.0, 16.0, 16.0, 0.0, 0.0)], segments=14, color=cyan, emissive=True, smooth=True))
        arms[f"arm_{tag}"], arms[f"elbow_{tag}"], arms[f"wrist_{tag}"], arms[f"orb_{tag}"] = sh, elb, wr, orb

    neck = asm.add_joint("neck", "chest", (0.0, 0.0, 85.0), dof="H/P", role="Floating neck tether")
    head = asm.add_joint("head", "neck", (0.0, 0.0, 50.0), dof="H/P", role="Lich skull crown (z=355 cm)")
    _attach_pair(asm, "head", make_sculpted_helm_cm("cl_core", 112.0, 108.0, 114.0, gold, violet, style="lich_skull", subdiv=1))

    ring_1 = asm.add_joint("ring_1", "chest", (0.0, 0.0, 12.0), dof="H", role="Outer chrono astrolabe ring")
    _attach_pair(asm, "ring_1", make_ring_torus_cm("cl_r1_m", 200.0, 15.0, violet, major_seg=30, minor_seg=10))
    for k in range(4):
        ang = k * math.pi * 0.5
        _attach_pair(asm, "ring_1", _loft_rings_cm(f"cl_o_{k}", [(-24.0, 22.0, 22.0, 0.0, 0.0), (0.0, 28.0, 28.0, 0.0, 0.0), (24.0, 22.0, 22.0, 0.0, 0.0)], segments=12, color=cyan, emissive=True, smooth=True), pos_cm=(200.0 * math.cos(ang), 200.0 * math.sin(ang), 0.0))

    ring_2 = asm.add_joint("ring_2", "chest", (0.0, 0.0, 12.0), dof="H/P", role="Inner chrono ring", initial_hpr=(0.0, 65.0, 0.0))
    _attach_pair(asm, "ring_2", make_ring_torus_cm("cl_r2_m", 165.0, 12.0, cyan, major_seg=26, minor_seg=10))

    rig = {"_assembly": asm, "pelvis": pelvis, "spine": spine, "torso": chest, "neck": neck, "head": head, "ring_1": ring_1, "ring_2": ring_2, **arms}
    return asm.root, rig


def _build_crimson_seraph_rig(parent: NodePath, c: tuple[float, float, float, float]) -> tuple[NodePath, dict]:
    """Crimson Seraph (420 cm / 165.4 in, 34 joints): 12 two-segment wings, helm (z=365 cm) & celestial halo."""
    gold = (1.0, 0.90, 0.30, 1.0)
    ivory = (1.0, 0.96, 0.72, 1.0)

    asm = RigAssembly("boss_crimson_seraph", "boss", parent, height_cm=420.0)
    pelvis = asm.add_joint("pelvis", None, (0.0, 0.0, 165.0), role="Hovering seraph pelvis")
    _attach_pair(asm, "pelvis", _loft_rings_cm("cs_greaves", [(-95.0, 28.0, 24.0, 0.0, 0.0), (-25.0, 48.0, 40.0, 0.0, 0.0), (15.0, 52.0, 42.0, 0.0, 0.0)], segments=18, color=c, emissive=True))

    spine = asm.add_joint("spine", "pelvis", (0.0, 0.0, 25.0), dof="P", role="Celestial spine")
    chest = asm.add_joint("chest", "spine", (0.0, 0.0, 45.0), dof="P/R", role="Radiant seraph cuirass")
    _attach_pair(asm, "chest", make_sculpted_torso_cm("cs_body", 102.0, 62.0, 86.0, 56.0, c, gold, ivory, emissive_crest=True, segments=20, subdiv=1))

    wings_l: list[tuple[NodePath, NodePath]] = []
    wings_r: list[tuple[NodePath, NodePath]] = []
    for side, lst, tag in ((-1.0, wings_l, "l"), (1.0, wings_r, "r")):
        for f_idx in range(6):
            inner_cm = 128.0 - f_idx * 9.0
            outer_cm = 132.0 - f_idx * 10.0
            fcol = (1.0, min(1.0, 0.28 + f_idx * 0.11), 0.22, 1.0)
            wi = asm.add_joint(f"wing_{tag}_{f_idx}", "chest", (side * 65.0, -25.0, 72.0 - f_idx * 22.0), dof="R", role=f"Inner wing pinion {f_idx}", initial_hpr=(side * -14.0, 0.0, side * (22.0 - f_idx * 8.0)))
            _attach_pair(asm, f"wing_{tag}_{f_idx}", make_wing_segment_cm(f"cs_wi_{tag}_{f_idx}", side, inner_cm, 24.0, fcol, gold))
            wo = asm.add_joint(f"wing_{tag}_{f_idx}_tip", f"wing_{tag}_{f_idx}", (side * inner_cm, -6.0, 3.0), dof="R", role=f"Outer feather vane {f_idx}")
            _attach_pair(asm, f"wing_{tag}_{f_idx}_tip", make_wing_segment_cm(f"cs_wo_{tag}_{f_idx}", side, outer_cm, 20.0, ivory, gold))
            lst.append((wi, wo))

    arms = {}
    for sx, tag in ((-1.0, "l"), (1.0, "r")):
        sh = asm.add_joint(f"shoulder_{tag}", "chest", (sx * 95.0, 6.0, 66.0), dof="P", role=f"Seraph shoulder {tag.upper()}", initial_hpr=(sx * -12.0, 48.0, 0.0))
        _attach_pair(asm, f"shoulder_{tag}", make_armor_pauldron_cm(f"cs_pd_{tag}", 36.0, 42.0, c, gold, spiked=True, emissive_trim=True))
        _attach_pair(asm, f"shoulder_{tag}", make_chamfered_limb_cm(f"cs_ua_{tag}", 58.0, 20.0, 17.0, 14.0, c, gold, segments=12))
        elb = asm.add_joint(f"elbow_{tag}", f"shoulder_{tag}", (0.0, 0.0, -58.0), dof="P", role=f"Seraph elbow {tag.upper()}")
        _attach_pair(asm, f"elbow_{tag}", make_chamfered_limb_cm(f"cs_fa_{tag}", 54.0, 16.0, 15.0, 12.0, c, gold, segments=12))
        wr = asm.add_joint(f"wrist_{tag}", f"elbow_{tag}", (0.0, 0.0, -54.0), dof="P", role=f"Seraph gauntlet {tag.upper()}")
        _attach_pair(asm, f"wrist_{tag}", make_articulated_hand_cm(f"cs_hd_{tag}", 1.5, c, gold, emissive_accent=True))
        arms[f"arm_{tag}"], arms[f"elbow_{tag}"], arms[f"wrist_{tag}"] = sh, elb, wr

    neck = asm.add_joint("neck", "chest", (0.0, 0.0, 85.0), dof="H/P", role="Seraph neck")
    head = asm.add_joint("head", "neck", (0.0, 0.0, 45.0), dof="H/P", role="Radiant helm (z=365 cm)")
    _attach_pair(asm, "head", make_sculpted_helm_cm("cs_head", 98.0, 96.0, 102.0, ivory, gold, style="seraph_helm", subdiv=1))
    halo = asm.add_joint("halo", "head", (0.0, -5.0, 68.0), dof="H/R", role="Solar angel halo (z=433 cm)")
    _attach_pair(asm, "halo", make_ring_torus_cm("cs_halo_r", 96.0, 10.0, gold, major_seg=28, minor_seg=10))

    rig = {"_assembly": asm, "pelvis": pelvis, "spine": spine, "torso": chest, "neck": neck, "head": head, "halo": halo, "wings_l": wings_l, "wings_r": wings_r, **arms}
    return asm.root, rig


def _build_void_reaper_rig(parent: NodePath, c: tuple[float, float, float, float]) -> tuple[NodePath, dict]:
    """Void Reaper (430 cm / 169.3 in, 18 joints): tattered shroud, twin crescent scythes, mask (z=365 cm) & void rings."""
    void_dark = (0.14, 0.08, 0.22, 1.0)
    void_mid = (0.24, 0.12, 0.36, 1.0)
    magenta = (1.0, 0.32, 0.92, 1.0)
    cyan = (0.38, 0.92, 1.0, 1.0)

    asm = RigAssembly("boss_void_reaper", "boss", parent, height_cm=430.0)
    pelvis = asm.add_joint("pelvis", None, (0.0, 0.0, 145.0), role="Void shroud base")
    for sx, tag in ((-1.0, "shroud_l"), (1.0, "shroud_r")):
        asm.add_joint(tag, "pelvis", (sx * 48.0, -10.0, 0.0), dof="R", role=f"Void cloak skirt {tag[-1].upper()}")
        _attach_pair(asm, tag, make_beveled_plate_cm(f"vr_{tag}", [(-38.0, -135.0), (38.0, -135.0), (26.0, 0.0), (-26.0, 0.0)], depth_cm=14.0, chamfer_cm=2.5, color=void_dark))

    spine = asm.add_joint("spine", "pelvis", (0.0, 0.0, 25.0), dof="P", role="Phantom spine")
    chest = asm.add_joint("chest", "spine", (0.0, 0.0, 45.0), dof="P/R", role="Reaper armored shroud")
    _attach_pair(asm, "chest", make_sculpted_torso_cm("vr_shroud", 96.0, 74.0, 58.0, 48.0, void_dark, void_mid, magenta, emissive_crest=True, segments=20, subdiv=1))

    arms = {}
    for sx, tag in ((-1.0, "l"), (1.0, "r")):
        sh = asm.add_joint(f"shoulder_{tag}", "chest", (sx * 86.0, 8.0, 68.0), dof="H/P/R", role=f"Scythe shoulder {tag.upper()}", initial_hpr=(sx * -12.0, 55.0, 0.0))
        _attach_pair(asm, f"shoulder_{tag}", make_armor_pauldron_cm(f"vr_pd_{tag}", 36.0, 46.0, void_mid, magenta, spiked=True, emissive_trim=True))
        _attach_pair(asm, f"shoulder_{tag}", make_chamfered_limb_cm(f"vr_ua_{tag}", 58.0, 17.0, 15.0, 13.0, void_mid, void_dark, segments=12))
        elb = asm.add_joint(f"elbow_{tag}", f"shoulder_{tag}", (0.0, 0.0, -58.0), dof="P", role=f"Scythe elbow {tag.upper()}")
        _attach_pair(asm, f"elbow_{tag}", make_chamfered_limb_cm(f"vr_fa_{tag}", 56.0, 15.0, 13.5, 11.5, void_mid, void_dark, segments=12))
        wr = asm.add_joint(f"wrist_{tag}", f"elbow_{tag}", (0.0, 0.0, -56.0), dof="H/P/R", role=f"Scythe grip wrist {tag.upper()}")
        sc = asm.add_joint(f"scythe_{tag}", f"wrist_{tag}", (0.0, 0.0, -8.0), dof="P/R", role=f"Crescent void scythe {tag.upper()}")
        _attach_pair(
            asm,
            f"scythe_{tag}",
            make_curved_blade_cm(
                f"vr_sc_{tag}",
                [(0.0, 0.0, -25.0), (sx * 25.0, 55.0, 25.0), (sx * 48.0, 95.0, 95.0), (sx * 28.0, 125.0, 165.0), (sx * 5.0, 138.0, 210.0)],
                [(9.0, 6.0), (14.0, 5.0), (18.0, 4.5), (12.0, 3.0), (1.2, 0.8)],
                color=c,
                emissive=True,
            ),
        )
        arms[f"arm_{tag}"], arms[f"elbow_{tag}"], arms[f"wrist_{tag}"], arms[f"scythe_{tag}"] = sh, elb, wr, sc

    neck = asm.add_joint("neck", "chest", (0.0, 0.0, 95.0), dof="H/P", role="Phantom neck")
    head = asm.add_joint("head", "neck", (0.0, 0.0, 55.0), dof="H/P", role="Spectral skull mask (z=365 cm)")
    _attach_pair(asm, "head", make_sculpted_helm_cm("vr_head", 96.0, 98.0, 102.0, magenta, void_dark, style="reaper_mask", subdiv=1))
    crown = asm.add_joint("crown", "head", (0.0, -5.0, 58.0), dof="H", role="Void reaper halo crown")
    _attach_pair(asm, "crown", make_ring_torus_cm("vr_crown_m", 64.0, 7.5, cyan, major_seg=22, minor_seg=8))

    ring_1 = asm.add_joint("ring_1", "chest", (0.0, 0.0, 32.0), dof="H", role="Outer void vortex ring", initial_hpr=(0.0, 35.0, 0.0))
    _attach_pair(asm, "ring_1", make_ring_torus_cm("vr_r1_m", 175.0, 11.0, (0.82, 0.30, 1.0, 0.96), major_seg=28, minor_seg=10))
    ring_2 = asm.add_joint("ring_2", "chest", (0.0, 0.0, 32.0), dof="H", role="Inner cyan rift ring", initial_hpr=(0.0, -45.0, 0.0))
    _attach_pair(asm, "ring_2", make_ring_torus_cm("vr_r2_m", 135.0, 9.5, cyan, major_seg=24, minor_seg=10))

    rig = {"_assembly": asm, "pelvis": pelvis, "spine": spine, "torso": chest, "neck": neck, "head": head, "crown": crown, "ring_1": ring_1, "ring_2": ring_2, **arms}
    return asm.root, rig


def _build_doom_architect_rig(parent: NodePath, c: tuple[float, float, float, float]) -> tuple[NodePath, dict]:
    """Doom Architect (520 cm / 204.7 in, 24 joints): quad mortar pods, chest core (z=425 cm) & huge astrolabe."""
    iron = (0.24, 0.18, 0.20, 1.0)
    gold = (0.94, 0.72, 0.20, 1.0)
    core_col = (1.0, 0.82, 0.22, 1.0)

    asm = RigAssembly("boss_doom_architect", "boss", parent, height_cm=520.0)
    pelvis = asm.add_joint("pelvis", None, (0.0, 0.0, 185.0), role="Architect colossus pelvis")

    legs = {}
    for sx, tag in ((-1.0, "l"), (1.0, "r")):
        hip = asm.add_joint(f"hip_{tag}", "pelvis", (sx * 98.0, 0.0, 0.0), dof="P", role=f"Colossus hip {tag.upper()}")
        _attach_pair(asm, f"hip_{tag}", make_chamfered_limb_cm(f"da_th_{tag}", 92.0, 50.0, 45.0, 40.0, iron, gold, segments=14))
        knee = asm.add_joint(f"knee_{tag}", f"hip_{tag}", (0.0, 0.0, -92.0), dof="P", role=f"Colossus knee {tag.upper()}")
        _attach_pair(asm, f"knee_{tag}", make_joint_housing_cm(f"da_kn_{tag}", 40.0, color=gold))
        _attach_pair(asm, f"knee_{tag}", make_chamfered_limb_cm(f"da_sh_{tag}", 86.0, 42.0, 38.0, 34.0, iron, gold, segments=14))
        ank = asm.add_joint(f"ankle_{tag}", f"knee_{tag}", (0.0, 0.0, -86.0), dof="P", role=f"Siege foot {tag.upper()}")
        _attach_pair(asm, f"ankle_{tag}", make_articulated_heel_cm(f"da_hl_{tag}", 2.6, iron, c))
        _attach_pair(asm, f"ankle_{tag}", make_articulated_toe_cm(f"da_to_{tag}", 2.6, iron, c), pos_cm=(0.0, 28.0, -5.0))
        legs[f"leg_{tag}"], legs[f"knee_{tag}"], legs[f"ankle_{tag}"] = hip, knee, ank

    spine = asm.add_joint("spine", "pelvis", (0.0, 0.0, 25.0), dof="P", role="Fortress waist")
    chest = asm.add_joint("chest", "spine", (0.0, 0.0, 50.0), dof="P/R", role="Armored siege citadel torso")
    _attach_pair(asm, "chest", make_sculpted_torso_cm("da_torso", 160.0, 115.0, 165.0, 98.0, c, iron, core_col, emissive_crest=True, segments=22, subdiv=1))

    arms = {}
    pods = []
    for sx, tag in ((-1.0, "l"), (1.0, "r")):
        sh = asm.add_joint(f"shoulder_{tag}", "chest", (sx * 190.0, 0.0, 128.0), dof="P", role=f"Titan shoulder {tag.upper()}", initial_hpr=(0.0, 28.0, 0.0))
        _attach_pair(asm, f"shoulder_{tag}", make_joint_housing_cm(f"da_sh_{tag}", 56.0, color=gold))
        _attach_pair(asm, f"shoulder_{tag}", make_armor_pauldron_cm(f"da_pd_{tag}", 72.0, 78.0, gold, c, spiked=True))
        _attach_pair(asm, f"shoulder_{tag}", make_chamfered_limb_cm(f"da_ua_{tag}", 84.0, 38.0, 34.0, 30.0, iron, gold, segments=12))
        elb = asm.add_joint(f"elbow_{tag}", f"shoulder_{tag}", (0.0, 0.0, -84.0), dof="P", role=f"Titan elbow {tag.upper()}")
        _attach_pair(asm, f"elbow_{tag}", make_chamfered_limb_cm(f"da_fa_{tag}", 78.0, 32.0, 30.0, 26.0, iron, gold, segments=12))
        wr = asm.add_joint(f"wrist_{tag}", f"elbow_{tag}", (0.0, 0.0, -78.0), dof="P", role=f"Siege hammer fist {tag.upper()}")
        _attach_pair(asm, f"wrist_{tag}", make_articulated_hand_cm(f"da_hd_{tag}", 2.5, iron, core_col, emissive_accent=True))
        arms[f"arm_{tag}"], arms[f"elbow_{tag}"], arms[f"wrist_{tag}"] = sh, elb, wr

        for p_idx, dz in enumerate((45.0, 95.0)):
            pj = asm.add_joint(f"pod_{tag}_{p_idx}", f"shoulder_{tag}", (0.0, 15.0, dz), dof="P", role=f"Shoulder mortar pod {tag.upper()}{p_idx}", initial_hpr=(0.0, 50.0, 0.0))
            _attach_pair(asm, f"pod_{tag}_{p_idx}", _loft_rings_cm(f"da_pod_{tag}_{p_idx}", [(-52.0, 24.0, 24.0, 0.0, 0.0), (52.0, 28.0, 28.0, 0.0, 0.0)], segments=14, color=iron))
            pods.append(pj)

    neck = asm.add_joint("neck", "chest", (0.0, 22.0, 110.0), dof="H/P", role="Reactor neck")
    head = asm.add_joint("head", "neck", (0.0, 18.0, 55.0), dof="H/P", role="Doom Architect core (z=425 cm)")
    _attach_pair(asm, "head", make_sculpted_helm_cm("da_core", 128.0, 118.0, 130.0, core_col, gold, style="titan_crown", subdiv=1))

    ring_1 = asm.add_joint("ring_1", "chest", (0.0, -45.0, 95.0), dof="R", role="Giant vertical gold astrolabe", initial_hpr=(0.0, 90.0, 0.0))
    _attach_pair(asm, "ring_1", make_ring_torus_cm("da_astro_m", 255.0, 17.0, gold, major_seg=32, minor_seg=12))

    rig = {"_assembly": asm, "pelvis": pelvis, "spine": spine, "torso": chest, "neck": neck, "head": head, "ring_1": ring_1, "pods": pods, **legs, **arms}
    return asm.root, rig


def _build_solar_archon_rig(parent: NodePath, c: tuple[float, float, float, float]) -> tuple[NodePath, dict]:
    """Solar Archon (450 cm / 177.2 in, 18 joints): sun core, 3 gyro rings, 6 articulating spears & head (z=375 cm)."""
    gold_bright = (1.0, 0.96, 0.68, 1.0)
    solar_orange = (1.0, 0.56, 0.16, 1.0)
    gold_deep = (0.86, 0.64, 0.14, 1.0)

    asm = RigAssembly("boss_solar_archon", "boss", parent, height_cm=450.0)
    torso = asm.add_joint("torso", None, (0.0, 0.0, 235.0), role="Hovering solar sun-core")
    _attach_pair(asm, "torso", _loft_rings_cm("sa_core", [(-78.0, 62.0, 62.0, 0.0, 0.0), (0.0, 94.0, 94.0, 0.0, 0.0), (78.0, 62.0, 62.0, 0.0, 0.0)], segments=22, color=c, emissive=True, smooth=True, subdiv=1))
    chest = asm.add_joint("chest", "torso", (0.0, 0.0, 35.0), dof="P/R", role="Solar chestplate mount")
    _attach_pair(asm, "chest", make_beveled_plate_cm("sa_plate", [(-52.0, -55.0), (52.0, -55.0), (68.0, 25.0), (0.0, 72.0), (-68.0, 25.0)], depth_cm=18.0, chamfer_cm=4.0, curve_x=0.3, color=gold_deep), pos_cm=(0.0, 62.0, -35.0))

    arms = {}
    for sx, tag in ((-1.0, "l"), (1.0, "r")):
        sh = asm.add_joint(f"shoulder_{tag}", "chest", (sx * 116.0, 5.0, 25.0), dof="H/P/R", role=f"Archon shoulder {tag.upper()}", initial_hpr=(sx * -10.0, 48.0, 0.0))
        _attach_pair(asm, f"shoulder_{tag}", make_armor_pauldron_cm(f"sa_pd_{tag}", 42.0, 46.0, gold_deep, gold_bright, spiked=True, emissive_trim=True))
        _attach_pair(asm, f"shoulder_{tag}", make_chamfered_limb_cm(f"sa_ua_{tag}", 60.0, 20.0, 17.0, 14.0, gold_deep, c, segments=12))
        elb = asm.add_joint(f"elbow_{tag}", f"shoulder_{tag}", (0.0, 0.0, -60.0), dof="P", role=f"Archon elbow {tag.upper()}")
        _attach_pair(asm, f"elbow_{tag}", make_chamfered_limb_cm(f"sa_fa_{tag}", 58.0, 17.0, 15.0, 13.0, gold_deep, c, segments=12))
        wr = asm.add_joint(f"wrist_{tag}", f"elbow_{tag}", (0.0, 0.0, -58.0), dof="H/P", role=f"Solar hand {tag.upper()}")
        _attach_pair(asm, f"wrist_{tag}", make_articulated_hand_cm(f"sa_hd_{tag}", 1.6, gold_deep, gold_bright, emissive_accent=True))
        arms[f"arm_{tag}"], arms[f"elbow_{tag}"], arms[f"wrist_{tag}"] = sh, elb, wr

    neck = asm.add_joint("neck", "chest", (0.0, 0.0, 60.0), dof="H/P", role="Archon neck glow")
    head = asm.add_joint("head", "neck", (0.0, 0.0, 45.0), dof="H/P", role="Radiant archon crown (z=375 cm)")
    _attach_pair(asm, "head", make_sculpted_helm_cm("sa_head", 96.0, 96.0, 100.0, gold_bright, c, style="archon_crown", subdiv=1))

    ring_1 = asm.add_joint("ring_1", "torso", (0.0, 0.0, 0.0), dof="H", role="Outer golden gyro ring")
    _attach_pair(asm, "ring_1", make_ring_torus_cm("sa_r1_m", 215.0, 13.0, c, major_seg=30, minor_seg=10))
    ring_2 = asm.add_joint("ring_2", "torso", (0.0, 0.0, 0.0), dof="P", role="Mid orange gyro ring", initial_hpr=(0.0, 58.0, 0.0))
    _attach_pair(asm, "ring_2", make_ring_torus_cm("sa_r2_m", 170.0, 11.0, solar_orange, major_seg=26, minor_seg=10))
    ring_3 = asm.add_joint("ring_3", "torso", (0.0, 0.0, 0.0), dof="R", role="Inner bright gyro ring", initial_hpr=(0.0, 0.0, 62.0))
    _attach_pair(asm, "ring_3", make_ring_torus_cm("sa_r3_m", 130.0, 9.0, gold_bright, major_seg=24, minor_seg=10))

    spears: list[NodePath] = []
    for k in range(6):
        ang = k * (math.pi / 3.0)
        ca, sa = math.cos(ang), math.sin(ang)
        sp_j = asm.add_joint(f"spear_{k}", "torso", (ca * 95.0, -35.0, sa * 95.0), dof="P/R", role=f"Radial solar spear {k}")
        _attach_pair(asm, f"spear_{k}", make_curved_blade_cm(f"sa_sp_{k}", [(0.0, 0.0, 0.0), (ca * 70.0, -3.0, sa * 70.0), (ca * 150.0, 5.0, sa * 150.0)], [(13.0, 7.0), (9.0, 5.0), (1.2, 0.8)], color=gold_bright, emissive=True))
        spears.append(sp_j)

    rig = {"_assembly": asm, "torso": torso, "chest": chest, "neck": neck, "head": head, "ring_1": ring_1, "ring_2": ring_2, "ring_3": ring_3, "spears": spears, **arms}
    return asm.root, rig


def build_boss_rig(boss_class: str, base_color: tuple[float, float, float, float]) -> tuple[NodePath, dict]:
    builders = {
        "iron_warden": _build_iron_warden_rig,
        "chrono_lich": _build_chrono_lich_rig,
        "crimson_seraph": _build_crimson_seraph_rig,
        "void_reaper": _build_void_reaper_rig,
        "doom_architect": _build_doom_architect_rig,
        "solar_archon": _build_solar_archon_rig,
    }
    return builders.get(boss_class, _build_solar_archon_rig)(NodePath(f"wrap_{boss_class}"), base_color)


def animate_boss_rig(
    boss_class: str,
    rig: dict,
    age: float,
    move_speed: float,
    stomp_windup: float = 0.0,
    dive_timer: float = 0.0,
    enraged: bool = False,
) -> None:
    stride = min(1.0, move_speed / 5.5)
    s = math.sin(age * 4.8)
    c = math.cos(age * 4.8)

    if "leg_l" in rig and "leg_r" in rig:
        rig["leg_l"].setP(22.0 * s * stride)
        rig["leg_r"].setP(-22.0 * s * stride)
        if "knee_l" in rig and "knee_r" in rig:
            wind = -35.0 if stomp_windup > 0.0 else 0.0
            rig["knee_l"].setP(wind - max(0.0, -c) * 26.0 * stride)
            rig["knee_r"].setP(wind - max(0.0, c) * 26.0 * stride)
        if "ankle_l" in rig and "ankle_r" in rig:
            rig["ankle_l"].setP(-10.0 * s * stride)
            rig["ankle_r"].setP(10.0 * s * stride)

    if boss_class == "iron_warden":
        lift = 55.0 if stomp_windup > 0.0 else 0.0
        rig["arm_l"].setP(22.0 + lift + 10.0 * s)
        rig["arm_r"].setP(22.0 + lift - 10.0 * s)
        rig["elbow_l"].setP(18.0 + 14.0 * abs(s))
        rig["elbow_r"].setP(18.0 + 14.0 * abs(c))
        if "mortar_l" in rig:
            rig["mortar_l"].setP(35.0 + 10.0 * math.sin(age * 3.0))
            rig["mortar_r"].setP(35.0 - 10.0 * math.sin(age * 3.0))
        if "crown" in rig:
            rig["crown"].setH(age * 60.0)
    elif boss_class == "chrono_lich":
        rig["ring_1"].setH(age * 120.0)
        rig["ring_2"].setH(-age * 145.0)
        rig["arm_l"].setP(52.0 + 16.0 * math.sin(age * 4.5))
        rig["arm_r"].setP(52.0 - 16.0 * math.sin(age * 4.5))
        rig["elbow_l"].setP(24.0 + 10.0 * math.cos(age * 4.5))
        rig["elbow_r"].setP(24.0 - 10.0 * math.cos(age * 4.5))
        rig["orb_l"].setH(age * 200.0)
        rig["orb_r"].setH(-age * 200.0)
    elif boss_class == "crimson_seraph":
        flap = 16.0 * math.sin(age * 6.8) if dive_timer <= 0.0 else -24.0
        for idx, (wi, wo) in enumerate(rig.get("wings_l", [])):
            wi.setR(flap * (1.0 - idx * 0.08))
            wo.setR(flap * 0.45 * math.cos(age * 6.8 + idx * 0.4))
        for idx, (wi, wo) in enumerate(rig.get("wings_r", [])):
            wi.setR(-flap * (1.0 - idx * 0.08))
            wo.setR(-flap * 0.45 * math.cos(age * 6.8 + idx * 0.4))
        rig["torso"].setP(-24.0 if dive_timer > 0.0 else -6.0)
        if "halo" in rig:
            rig["halo"].setH(age * 80.0)
    elif boss_class == "void_reaper":
        rig["ring_1"].setH(age * 155.0)
        rig["ring_2"].setH(-age * 185.0)
        if "crown" in rig:
            rig["crown"].setH(-age * 90.0)
        rig["arm_l"].setP(55.0 + 22.0 * math.sin(age * 5.2))
        rig["arm_r"].setP(55.0 - 22.0 * math.sin(age * 5.2))
        rig["wrist_l"].setR(22.0 * math.sin(age * 4.0))
        rig["wrist_r"].setR(-22.0 * math.sin(age * 4.0))
    elif boss_class == "doom_architect":
        spin = 135.0 if enraged else 70.0
        rig["ring_1"].setR(age * spin)
        rig["arm_l"].setP(28.0 + 14.0 * s)
        rig["arm_r"].setP(28.0 - 14.0 * s)
        rig["elbow_l"].setP(20.0 + 12.0 * c)
        rig["elbow_r"].setP(20.0 - 12.0 * c)
        for idx, pj in enumerate(rig.get("pods", [])):
            pj.setP(50.0 + (12.0 if enraged else 5.0) * math.sin(age * 5.0 + idx))
    elif boss_class == "solar_archon":
        rig["ring_1"].setH(age * 115.0)
        rig["ring_2"].setP(58.0 + age * 140.0)
        rig["ring_3"].setR(62.0 - age * 165.0)
        rig["arm_l"].setP(48.0 + 14.0 * math.sin(age * 4.2))
        rig["arm_r"].setP(48.0 - 14.0 * math.sin(age * 4.2))
        for idx, sp_j in enumerate(rig.get("spears", [])):
            sp_j.setP(10.0 * math.sin(age * 3.8 + idx * 1.05))


# ==============================================================================
# BLUEPRINT EXPORTER (Every Joint in cm & inches + Vertex/Quad/Tri Audits)
# ==============================================================================

def get_all_rig_blueprints(parent: NodePath | None = None) -> list[RigAssembly]:
    """Instantiate all 14 models into a scratch NodePath and return their RigAssembly blueprints."""
    root = parent if parent is not None else NodePath("blueprint_scratch")
    assemblies: list[RigAssembly] = []

    pm = PlayerModel(root)
    assemblies.append(pm.rig_assembly)

    enemy_colors = {
        "striker": (0.95, 0.22, 0.35, 1.0),
        "rusher": (1.0, 0.58, 0.12, 1.0),
        "heavy": (0.72, 0.28, 1.0, 1.0),
        "sniper": (0.22, 0.78, 1.0, 1.0),
        "drone": (1.0, 0.36, 0.16, 1.0),
        "berserker": (0.95, 0.14, 0.24, 1.0),
        "bomber": (0.82, 0.88, 0.18, 1.0),
    }
    for kind, col in enemy_colors.items():
        en_root, en_rig = build_enemy_rig(kind, col)
        en_root.reparentTo(root)
        assemblies.append(en_rig["_assembly"])

    boss_colors = {
        "iron_warden": (0.82, 0.20, 0.25, 1.0),
        "chrono_lich": (0.58, 0.24, 1.0, 1.0),
        "crimson_seraph": (1.0, 0.68, 0.16, 1.0),
        "void_reaper": (0.72, 0.20, 1.0, 1.0),
        "doom_architect": (0.92, 0.14, 0.22, 1.0),
        "solar_archon": (1.0, 0.84, 0.20, 1.0),
    }
    for bclass, col in boss_colors.items():
        b_root, b_rig = build_boss_rig(bclass, col)
        b_root.reparentTo(root)
        assemblies.append(b_rig["_assembly"])

    return assemblies


def export_rig_blueprint(output_path: Path | None = None) -> str:
    """Build and format complete vertex/quad/triangle/joint specifications for all 14 models."""
    scratch = NodePath("blueprint_export")
    assemblies = get_all_rig_blueprints(scratch)
    total_joints = sum(len(a.joint_specs) for a in assemblies)
    total_verts = sum(a.summary()["vertices"] for a in assemblies)
    total_quads = sum(a.summary()["quads"] for a in assemblies)
    total_tris = sum(a.summary()["triangles"] for a in assemblies)

    sections = [
        "# NEON PULSE: ULTRA CRYPT — Centimeter & Inch Rig Blueprint",
        "",
        f"Generated across **{len(assemblies)} models** (1 Player, 7 Enemies, 6 Bosses) — **{total_joints} articulated joints**, **{total_verts} vertices**, **{total_quads} quads**, **{total_tris} triangles**.",
        "",
        "| Model | Category | Height (cm) | Height (in) | Joints | Vertices | Quads | Triangles |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for asm in assemblies:
        s = asm.summary()
        sections.append(
            f"| `{s['model_name']}` | `{s['category']}` | {s['height_cm']:.1f} | {s['height_in']:.1f} | "
            f"{s['joint_count']} | {s['vertices']} | {s['quads']} | {s['triangles']} |"
        )
    sections.append("")
    for asm in assemblies:
        sections.append(asm.format_markdown())

    content = "\n".join(sections)
    scratch.removeNode()
    if output_path is not None:
        output_path.write_text(content, encoding="utf-8")
    return content


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Export NEON PULSE character rig blueprint.")
    parser.add_argument("--export-blueprint", action="store_true", help="Write RIG_BLUEPRINT.md")
    args = parser.parse_args()
    if args.export_blueprint:
        out = Path(__file__).resolve().parent / "RIG_BLUEPRINT.md"
        export_rig_blueprint(out)
        for asm in get_all_rig_blueprints():
            s = asm.summary()
            print(
                f"{s['model_name']}: {s['height_cm']} cm ({s['height_in']} in), "
                f"{s['joint_count']} joints, {s['vertices']} verts, {s['quads']} quads, {s['triangles']} tris"
            )
