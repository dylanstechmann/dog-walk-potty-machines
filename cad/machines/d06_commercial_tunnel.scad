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
    // 6 heavy bolted stainless commercial floor flanges touching Z = 0
    for (px = [-960, 0, 960], sy = [-1, 1]) {
        foot_pad([px, sy * (W / 2 - 55)], 38, 28);
    }
    // Deep commercial stainless washdown trough chassis (X = -1050..+1050, Y = ±470)
    translate([0, 0, 152])
        difference() {
            cube([L, W, 248], center = true);
            translate([0, 0, 32])
                cube([L - 120, INNER_W + 30, 220], center = true);
        }
    // Ribbed heavy stainless tunnel ribs & top canopy beam (Z up to 1160; exhaust reaches 1340)
    for (px = [-980, -490, 0, 490, 980]) {
        for (sy = [-1, 1]) {
            translate([px, sy * (W / 2 - 26), DECK_Z])
                extrusion_beam_z(880, 46);
        }
        translate([px, 0, DECK_Z + 860])
            cube([46, W, 44], center = true);
    }
    // Longitudinal stainless roof rails & splash lower wall skirts
    for (sy = [-1, 1]) {
        translate([0, sy * (W / 2 - 26), DECK_Z + 860])
            cube([L - 40, 44, 44], center = true);
        translate([0, sy * (W / 2 - 24), DECK_Z + 120])
            cube([L - 40, 36, 240], center = true);
    }
    // Top stainless canopy shell over rear sanitize/washdown half
    translate([-490, 0, DECK_Z + 876])
        cube([1020, W - 20, 24], center = true);
    // Plumbed sanitary drain stub protruding down toward floor drain under rear trough
    translate([-560, 0, 16])
        cylinder(h = 32, r = 56, center = true);
}

module d06_belt() {
    translate([180, 0, 0])
        perforated_drain_belt(len_x = 1480, wid_y = INNER_W, z_top = DECK_Z, slat_pitch = 42);
}

module d06_potty_gate() {
    // Heavy commercial stainless grate & flush-trough diversion baffle
    translate([-560, 0, 0])
        rotary_odor_gate(len_x = 440, wid_y = INNER_W - 18, z_center = 175, grate_z_offset = 96);
}

module d06_waste_drawer() {
    // Plumbed stainless macerator hopper & P-trap sump cassette
    translate([-560, 0, 0])
        sealed_waste_drawer(len_x = 420, wid_y = INNER_W - 40, height_z = 128, z_bottom = 26);
}

module d06_wash_bar() {
    // High-flow hot-rinse manifold + overhead interlocked UV-C hood bar
    translate([-260, 0, 0])
        wash_and_airknife_bar(wid_y = INNER_W - 24, z_center = 230);
    // Overhead UV-C shuttered hood bar (accounts for 4.2 kg overhead moving mass)
    translate([-260, 0, DECK_Z + 780])
        cube([190, INNER_W - 40, 68], center = true);
}

module d06_odor_fan() {
    // Heavy commercial 120 CFM exhaust plenum & carbon bank on roof (Z = 1150..1340 mm)
    translate([-520, 0, 1245])
        rotate([0, 90, 0])
            carbon_plenum_blower(box_x = 190, box_y = 540, box_z = 440, include_impeller = true);
}

module d06_safety_guard() {
    // Full-length industrial clear viewing & splash panels along both tunnel flanks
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
}
