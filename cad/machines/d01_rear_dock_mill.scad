// D01 — Rear Potty-Dock Slat-Mill (Track 1 Automated Home / Tier A)
// Deployed footprint target: 1520 x 700 x 960 mm | Floor at Z = 0
use <../lib/common.scad>;
use <../lib/dog_envelope.scad>;
use <../lib/subsystems.scad>;

part = "assembly";
dog_size = "medium";
exploded = 0;

L = 1520;
W = 700;
DECK_Z = 220;
INNER_W = 560;

module d01_frame() {
    // 4 rubber leveling feet touching Z = 0
    for (sx = [-1, 1], sy = [-1, 1]) {
        foot_pad([sx * (L / 2 - 70), sy * (W / 2 - 42)], 26, 24);
    }
    // Main longitudinal aluminum base rails (X = -760..+760, Y = ±325)
    for (sy = [-1, 1]) {
        translate([0, sy * (W / 2 - 25), 42])
            cube([L - 36, 50, 36], center = true);
        // Upper deck side rails supporting belt + rear dock
        translate([80, sy * (W / 2 - 22), DECK_Z - 32])
            cube([L - 160, 44, 64], center = true);
        // Vertical stanchions
        for (px = [-720, -250, 260, 720]) {
            translate([px, sy * (W / 2 - 22), 24])
                extrusion_beam_z(DECK_Z - 24, 34);
        }
    }
    // Cross members & front beveled entry threshold ramp (X = +660..+760)
    for (px = [-735, -250, 260, 720]) {
        translate([px, 0, 42])
            cube([36, W - 40, 36], center = true);
    }
    translate([715, 0, 90])
        hull() {
            translate([45, 0, -68]) cube([10, INNER_W, 18], center = true);
            translate([-45, 0, 120]) cube([10, INNER_W, 20], center = true);
        }
    // Stationary front harness-tether arch & guide rail frame (Z up to 960 mm, 0 kg moving)
    for (sy = [-1, 1]) {
        translate([690, sy * (W / 2 - 24), DECK_Z])
            extrusion_beam_z(960 - DECK_Z - 24, 30);
        // Waist-high side guide rail along walking deck
        translate([220, sy * (W / 2 - 24), 760])
            cube([960, 26, 26], center = true);
        translate([-250, sy * (W / 2 - 24), DECK_Z])
            extrusion_beam_z(555, 28);
    }
    // Top stationary arch crossbar at exact Z = 960 mm
    translate([690, 0, 945])
        cube([30, W - 18, 30], center = true);
    // Sloped rear drip-sump funnel cheeks beneath potty dock
    for (sy = [-1, 1]) {
        translate([-460, sy * (INNER_W / 2 - 8), 115])
            cube([340, 16, 150], center = true);
    }
    // Rear carbon fan mounting bulkhead at X = -748
    translate([-745, 0, 220])
        cube([30, W - 40, 360], center = true);
}

module d01_belt() {
    translate([180, 0, 0])
        slat_mill_deck(len_x = 900, wid_y = INNER_W, z_top = DECK_Z, curve_rise = 20);
}

module d01_potty_gate() {
    translate([-460, 0, 0])
        rotary_odor_gate(len_x = 340, wid_y = INNER_W - 12, z_center = 155, grate_z_offset = 58);
}

module d01_waste_drawer() {
    translate([-460, 0, 0])
        sealed_waste_drawer(len_x = 320, wid_y = INNER_W - 40, height_z = 115, z_bottom = 26);
}

module d01_wash_bar() {
    translate([-460, 0, 0])
        wash_and_airknife_bar(wid_y = INNER_W - 24, z_center = 195);
    // Exit paw-rinse grate lip at X = -270
    translate([-270, 0, DECK_Z - 8])
        cube([52, INNER_W - 20, 16], center = true);
}

module d01_odor_fan() {
    translate([-680, 0, 260])
        carbon_plenum_blower(box_x = 130, box_y = 320, box_z = 260, include_impeller = true);
}

module d01_safety_guard() {
    // Removable 600 mm polycarbonate side splash shields around rear potty dock + rear baffle
    for (sy = [-1, 1]) {
        translate([-455, sy * (W / 2 - 20), DECK_Z])
            splash_shield_panel(len_x = 460, wall_h = 600, thick = 10);
    }
    translate([-685, 0, DECK_Z + 300])
        cube([10, W - 40, 600], center = true);
}

module d01_dog_proxy() {
    translate([180, 0, DECK_Z])
        dog_proxy_model(dog_size);
}

if (part == "frame") d01_frame();
else if (part == "belt") d01_belt();
else if (part == "potty_gate") d01_potty_gate();
else if (part == "waste_drawer") d01_waste_drawer();
else if (part == "wash_bar") d01_wash_bar();
else if (part == "odor_fan") d01_odor_fan();
else if (part == "safety_guard") d01_safety_guard();
else if (part == "dog_proxy") d01_dog_proxy();
else if (part == "assembly") {
    color([0.28, 0.32, 0.37]) d01_frame();
    color([0.14, 0.16, 0.18]) translate([0, 0, 160 * exploded]) d01_belt();
    color([0.64, 0.70, 0.75]) translate([-140 * exploded, 0, 80 * exploded]) d01_potty_gate();
    color([0.22, 0.56, 0.52]) translate([0, -320 * exploded, 0]) d01_waste_drawer();
    color([0.16, 0.62, 0.86]) translate([0, 220 * exploded, 0]) d01_wash_bar();
    color([0.88, 0.52, 0.18]) translate([-200 * exploded, 0, 180 * exploded]) d01_odor_fan();
    color([0.72, 0.88, 0.96, 0.45]) translate([0, 0, 260 * exploded]) d01_safety_guard();
    color([0.76, 0.56, 0.36]) translate([0, 0, 340 * exploded]) d01_dog_proxy();
}
