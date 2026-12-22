// D06 — Commercial Multi-Dog Washdown Tunnel (Commercial Benchmark / Tier C)
// Deployed footprint target: 2100 x 940 x 1340 mm | Floor at Z = 0
// Intentionally exceeds 760 mm residential doorway width (940 mm) as honest Tier C baseline
use <../lib/common.scad>;
use <../lib/dog_envelope.scad>;
use <../lib/subsystems.scad>;

part = "assembly";
dog_size = "medium";
exploded = 0;

L = 2100;
W = 940;
H = 1340;
DECK_Z = 280;
INNER_W = 720;

module d06_frame() {
    for (px = [-960, 0, 960], sy = [-1, 1]) {
        foot_pad([px, sy * (W / 2 - 55)], 38, 28);
    }
    translate([0, 0, 152])
        difference() {
            cube([L, W, 248], center = true);
            translate([0, 0, 32])
                cube([L - 120, INNER_W + 30, 220], center = true);
        }
    for (px = [-980, -490, 0, 490, 980]) {
        for (sy = [-1, 1]) {
            translate([px, sy * (W / 2 - 26), DECK_Z])
                extrusion_beam_z(880, 46);
        }
        translate([px, 0, DECK_Z + 860])
            cube([46, W, 44], center = true);
    }
    for (sy = [-1, 1]) {
        translate([0, sy * (W / 2 - 26), DECK_Z + 860])
            cube([L - 40, 44, 44], center = true);
        translate([0, sy * (W / 2 - 24), DECK_Z + 120])
            cube([L - 40, 36, 240], center = true);
    }
    translate([-490, 0, DECK_Z + 876])
        cube([1020, W - 20, 24], center = true);
    translate([-620, 0, 16])
        cylinder(h = 32, r = 56, center = true);
    // Stationary slotted commercial relief grate & stationary roof exhaust bank housing
    translate([-620, 0, 0])
        potty_relief_grate(len_x = 420, wid_y = INNER_W - 18, z_center = DECK_Z - 6);
    translate([-520, 0, 1255])
        rotate([0, 90, 0])
            carbon_plenum_housing(box_x = 150, box_y = 520, box_z = 420, port_r = 142);
}

module d06_belt() {
    // Perforated conveyor slat deck X = -390..+910 (clearly separated from wash_bar & potty_gate)
    translate([260, 0, 0])
        perforated_drain_belt(len_x = 1300, wid_y = INNER_W, z_top = DECK_Z, slat_pitch = 42);
}

module d06_potty_gate() {
    translate([-620, 0, 0])
        rotary_odor_drum(wid_y = INNER_W - 18, z_center = 178, drum_r = 38);
}

module d06_waste_drawer() {
    translate([-620, 0, 0])
        sealed_waste_drawer(len_x = 400, wid_y = INNER_W - 40, height_z = 100, z_bottom = 24);
}

module d06_wash_bar() {
    // High-flow hot-rinse manifold cleanly between potty_gate (-578) and belt (-390) + overhead UV-C hood
    translate([-460, 0, 0])
        wash_and_airknife_bar(wid_y = INNER_W - 24, z_center = 232);
    translate([-460, 0, DECK_Z + 780])
        cube([96, INNER_W - 40, 64], center = true);
}

module d06_odor_fan() {
    // Spinning horizontal commercial roof impeller ONLY (max span 270 mm <= 320 mm)
    translate([-520, 0, 1332])
        rotate([0, 90, 0])
            carbon_fan_impeller(fan_r = 135);
}

module d06_safety_guard() {
    for (sy = [-1, 1]) {
        translate([0, sy * (W / 2 - 26), DECK_Z + 240])
            splash_shield_panel(len_x = L - 140, wall_h = 560, thick = 12);
    }
}

module d06_dog_proxy() {
    translate([220, 0, DECK_Z])
        dog_proxy_model(dog_size);
}

if (part == "frame") d06_frame();
else if (part == "belt") d06_belt();
else if (part == "potty_gate") d06_potty_gate();
else if (part == "waste_drawer") d06_waste_drawer();
else if (part == "wash_bar") d06_wash_bar();
else if (part == "odor_fan") d06_odor_fan();
else if (part == "safety_guard") d06_safety_guard();
else if (part == "dog_proxy") d06_dog_proxy();
else if (part == "assembly") {
    color([0.70, 0.74, 0.78]) d06_frame();
    color([0.14, 0.16, 0.18]) translate([0, 0, 160 * exploded]) d06_belt();
    color([0.64, 0.70, 0.75]) translate([-180 * exploded, 0, 70 * exploded]) d06_potty_gate();
    color([0.22, 0.56, 0.52]) translate([0, -400 * exploded, 0]) d06_waste_drawer();
    color([0.16, 0.62, 0.86]) translate([0, 280 * exploded, 0]) d06_wash_bar();
    color([0.88, 0.52, 0.18]) translate([0, 0, 260 * exploded]) d06_odor_fan();
    color([0.76, 0.56, 0.36]) translate([0, 0, 380 * exploded]) d06_dog_proxy();
    color([0.72, 0.88, 0.96, 0.28]) translate([0, 0, 280 * exploded]) d06_safety_guard();
} else {
    assert(false, str("Unknown part for D06: ", part));
}
