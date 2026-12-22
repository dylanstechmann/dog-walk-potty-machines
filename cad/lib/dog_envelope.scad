// Parametric canine proxy geometry (millimeters, Z-up, paws resting at Z = 0)
use <common.scad>;

function dog_body_len(size) =
    (size == "small") ? 460 :
    (size == "large") ? 840 : 660;

function dog_shoulder_h(size) =
    (size == "small") ? 320 :
    (size == "large") ? 650 : 520;

function dog_hip_w(size) =
    (size == "small") ? 190 :
    (size == "large") ? 320 : 260;

function dog_tail_len(size) =
    (size == "small") ? 150 :
    (size == "large") ? 420 : 320;

// Articulated-style sculptural dog silhouette facing +X, centered at X=0, Y=0, paws at Z=0
module dog_proxy_model(size = "medium") {
    $fn = 16;
    L = dog_body_len(size);
    H = dog_shoulder_h(size);
    W = dog_hip_w(size);
    T = dog_tail_len(size);

    torso_r = W * 0.36;
    leg_r = max(16, W * 0.11);
    torso_z = H * 0.78;
    front_x = L * 0.30;
    rear_x = -L * 0.32;
    leg_y = W * 0.28;

    // Chest & torso
    capsule([rear_x, 0, torso_z - 12], [front_x, 0, torso_z], torso_r * 0.90, torso_r * 1.05);

    // Neck & head
    neck_top = [front_x + L * 0.14, 0, H + torso_r * 0.55];
    capsule([front_x + 10, 0, torso_z + 10], neck_top, torso_r * 0.62, torso_r * 0.48);

    // Cranium & snout
    head_c = [neck_top[0] + L * 0.05, 0, neck_top[2] + torso_r * 0.15];
    snout_tip = [head_c[0] + L * 0.16, 0, head_c[2] - torso_r * 0.18];
    capsule(head_c, snout_tip, torso_r * 0.54, torso_r * 0.26);

    // Ears
    for (sy = [-1, 1]) {
        capsule(
            [head_c[0] - 18, sy * torso_r * 0.38, head_c[2] + torso_r * 0.28],
            [head_c[0] - 28, sy * torso_r * 0.58, head_c[2] - torso_r * 0.28],
            leg_r * 0.65,
            leg_r * 0.45
        );
    }

    // Four legs with slight natural walking stance and flat paw pads on Z=0
    leg_specs = [
        [front_x + 28,  leg_y, front_x + 52],
        [front_x - 8,  -leg_y, front_x - 24],
        [rear_x + 12,   leg_y, rear_x - 22],
        [rear_x - 16,  -leg_y, rear_x + 14]
    ];
    for (ls = leg_specs) {
        hip = [ls[0], ls[1], torso_z - torso_r * 0.35];
        knee = [(ls[0] + ls[2]) / 2, ls[1], torso_z * 0.42];
        paw = [ls[2], ls[1], leg_r];
        capsule(hip, knee, leg_r * 1.15, leg_r * 0.85);
        capsule(knee, paw, leg_r * 0.85, leg_r * 0.78);
        translate([ls[2] + 8, ls[1], 0])
            cylinder(h = leg_r * 1.1, r = leg_r * 1.15);
    }

    // Raised wagging tail curving cleanly behind rear
    tail_mid = [rear_x - T * 0.52, 0, torso_z + T * 0.28];
    tail_tip = [rear_x - T * 0.88, 0, torso_z + T * 0.58];
    capsule([rear_x - torso_r * 0.6, 0, torso_z + 10], tail_mid, leg_r * 0.65, leg_r * 0.48);
    capsule(tail_mid, tail_tip, leg_r * 0.48, leg_r * 0.32);
}
