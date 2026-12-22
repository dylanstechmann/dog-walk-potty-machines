// D02 — Under-Deck Washdown Belt (Track 1 Automated Home / Tier A Flagship)
// Deployed footprint target: 1380 x 720 x 920 mm | Floor at Z = 0 | 0.00 kg overhead moving mass
use <../lib/common.scad>;
use <../lib/dog_envelope.scad>;
use <../lib/subsystems.scad>;

part = "assembly";
dog_size = "medium";
exploded = 0;

L = 1380;
W = 720;
DECK_Z = 260;
INNER_W = 560;

module d02_frame() {
    // 4 wide anti-slip leveling feet at Z = 0
    for (sx = [-1, 1], sy = [-1, 1]) {
        foot_pad([sx * (L / 2 - 65), sy * (W / 2 - 42)], 28, 24);
    }
    // Sleek enclosed lower chassis skirt enclosing the under-deck washdown sump
    for (sy = [-1, 1]) {
        translate([0, sy * (W / 2 - 24), 140])
            cube([L - 30, 48, 232], center = true);
    }
    // Sloped stainless washdown pan floor inside chassis
    translate([30, 0, 32])
        cube([L - 120, W - 72, 18], center = true);

    // Front entry nose apron (covers front belt roller completely — anti paw-pinch)
    translate([L / 2 - 42, 0, 148])
        cube([84, W - 16, 224], center = true);
    // Rear carbon plenum bulkhead + ASTM-style anti-tip rear bracket tabs
    translate([-L / 2 + 22, 0, 200])
        cube([44, W - 16, 352], center = true);
    for (sy = [-1, 1]) {
        translate([-L / 2 + 12, sy * 220, 460])
            cube([24, 48, 80], center = true);
    }

    // Perimeter stationary corner stanchions & upper side rails (Z up to 920 mm, 0 kg moving)
    for (sy = [-1, 1]) {
        for (px = [-645, -180, 645]) {
            translate([px, sy * (W / 2 - 22), DECK_Z])
                extrusion_beam_z(920 - DECK_Z - 16, 28);
        }
        translate([0, sy * (W / 2 - 22), 906])
            cube([L - 60, 28, 28], center = true);
    }
    // Rear top tie bar at Z = 920 mm (open overhead above dog)
    translate([-645, 0, 906])
        cube([28, W - 20, 28], center = true);
}

module d02_belt() {
    translate([40, 0, 0])
        perforated_drain_belt(len_x = 1140, wid_y = INNER_W, z_top = DECK_Z);
}

module d02_potty_gate() {
    // Under-deck stainless solid-waste scraper blade + diversion flap below rear belt roller
    translate([-320, 0, 145]) {
        rotate([0, 24, 0])
            cube([150, INNER_W - 24, 14], center = true);
        rotate([90, 0, 0])
            cylinder(h = INNER_W + 24, r = 14, center = true);
        // Side diversion chute cheeks
        for (sy = [-1, 1]) {
            translate([0, sy * (INNER_W / 2 - 14), -22])
                cube([180, 12, 68], center = true);
        }
    }
}

module d02_waste_drawer() {
    translate([-320, 0, 0])
        sealed_waste_drawer(len_x = 340, wid_y = INNER_W - 28, height_z = 104, z_bottom = 26);
}

module d02_wash_bar() {
    // Under-deck warm rinse manifold & air-knife cleaning the underside of the belt
    translate([60, 0, 0])
        wash_and_airknife_bar(wid_y = INNER_W - 18, z_center = 130);
    // Secondary rear squeegee wiper bar
    translate([240, 0, 132])
        cube([22, INNER_W - 16, 26], center = true);
}

module d02_odor_fan() {
    translate([-610, 0, 290])
        carbon_plenum_blower(box_x = 140, box_y = 380, box_z = 260, include_impeller = true);
}

module d02_safety_guard() {
    // 600 mm polycarbonate splash guards over rear/mid potty zone + low 280 mm pinch guards forward
    for (sy = [-1, 1]) {
        translate([-240, sy * (W / 2 - 22), DECK_Z])
            splash_shield_panel(len_x = 800, wall_h = 600, thick = 10);
        translate([375, sy * (W / 2 - 22), DECK_Z])
            splash_shield_panel(len_x = 430, wall_h = 260, thick = 10);
    }
    translate([-645, 0, DECK_Z + 300])
        cube([10, W - 44, 600], center = true);
}

module d02_dog_proxy() {
    translate([80, 0, DECK_Z])
        dog_proxy_model(dog_size);
}

if (part == "frame") d02_frame();
else if (part == "belt") d02_belt();
else if (part == "potty_gate") d02_potty_gate();
else if (part == "waste_drawer") d02_waste_drawer();
else if (part == "wash_bar") d02_wash_bar();
else if (part == "odor_fan") d02_odor_fan();
else if (part == "safety_guard") d02_safety_guard();
else if (part == "dog_proxy") d02_dog_proxy();
else if (part == "assembly") {
    color([0.28, 0.32, 0.37]) d02_frame();
    color([0.14, 0.16, 0.18]) translate([0, 0, 160 * exploded]) d02_belt();
    color([0.64, 0.70, 0.75]) translate([-140 * exploded, 0, 60 * exploded]) d02_potty_gate();
    color([0.22, 0.56, 0.52]) translate([0, -320 * exploded, 0]) d02_waste_drawer();
    color([0.16, 0.62, 0.86]) translate([0, 240 * exploded, -60 * exploded]) d02_wash_bar();
    color([0.88, 0.52, 0.18]) translate([-200 * exploded, 0, 180 * exploded]) d02_odor_fan();
    color([0.72, 0.88, 0.96, 0.45]) translate([0, 0, 260 * exploded]) d02_safety_guard();
    color([0.76, 0.56, 0.36]) translate([0, 0, 360 * exploded]) d02_dog_proxy();
}
