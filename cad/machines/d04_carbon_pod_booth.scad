// D04 — Enclosed Carbon-Pod Walk & Relief Booth (Track 1 / Tier B Conditional Home)
// Deployed footprint target: 1560 x 750 x 1280 mm | Floor at Z = 0
use <../lib/common.scad>;
use <../lib/dog_envelope.scad>;
use <../lib/subsystems.scad>;

part = "assembly";
dog_size = "medium";
exploded = 0;

L = 1560;
W = 750;
H = 1280;
DECK_Z = 220;
INNER_W = 580;

module d04_frame() {
    // 4 heavy-duty lockable caster pads touching Z = 0
    for (sx = [-1, 1], sy = [-1, 1]) {
        foot_pad([sx * (L / 2 - 80), sy * (W / 2 - 55)], 30, 28);
    }
    // Heavy lower base chassis & sloped internal basin (X = -780..+780, Y = ±375)
    translate([0, 0, 122])
        difference() {
            cube([L, W, 192], center = true);
            translate([-20, 0, 24])
                cube([L - 120, INNER_W + 24, 172], center = true);
        }
    // Front gentle step-in ramp lip at +X
    translate([L / 2 - 40, 0, 88])
        cube([80, INNER_W, 130], center = true);

    // Semi-enclosed acoustic shell arch (open +X walk-in doorway, big side viewing cutouts)
    translate([0, 0, DECK_Z]) {
        difference() {
            // Outer pod walls & roof up to Z = 1130 mm (leaving room for roof carbon turret to 1280)
            translate([0, 0, 455])
                cube([L - 20, W, 910], center = true);
            // Hollow dog interior chamber (940 mm headroom above deck)
            translate([35, 0, 445])
                cube([L - 110, W - 76, 860], center = true);
            // Wide front walk-in portal (+X) so dog never feels trapped
            translate([L / 2 - 20, 0, 420])
                cube([140, W - 110, 810], center = true);
            // Large panoramic side viewing cutouts on both ±Y sides
            translate([120, 0, 470])
                cube([820, W + 40, 560], center = true);
            // Rear top duct aperture into carbon turret
            translate([-410, 0, 890])
                cylinder(h = 90, r = 120, center = true);
        }
    }
}

module d04_belt() {
    translate([170, 0, 0])
        slat_mill_deck(len_x = 920, wid_y = INNER_W, z_top = DECK_Z, curve_rise = 18);
}

module d04_potty_gate() {
    translate([-410, 0, 0])
        rotary_odor_gate(len_x = 340, wid_y = INNER_W - 14, z_center = 155, grate_z_offset = 58);
}

module d04_waste_drawer() {
    translate([-410, 0, 0])
        sealed_waste_drawer(len_x = 340, wid_y = INNER_W - 32, height_z = 104, z_bottom = 26);
}

module d04_wash_bar() {
    translate([-410, 0, 0])
        wash_and_airknife_bar(wid_y = INNER_W - 22, z_center = 210);
}

module d04_odor_fan() {
    // Roof-mounted dual-stage HEPA + 2.5 kg carbon turret (Z = 1110..1280 mm)
    translate([-410, 0, 1185])
        rotate([0, 90, 0])
            carbon_plenum_blower(box_x = 170, box_y = 420, box_z = 360, include_impeller = true);
}

module d04_safety_guard() {
    // Clear polycarbonate viewing panes filling the side window cutouts + high rear splash liner
    for (sy = [-1, 1]) {
        translate([120, sy * (W / 2 - 18), DECK_Z + 190])
            splash_shield_panel(len_x = 810, wall_h = 560, thick = 10);
        translate([-460, sy * (INNER_W / 2 + 12), DECK_Z])
            splash_shield_panel(len_x = 440, wall_h = 760, thick = 10);
    }
}

module d04_dog_proxy() {
    translate([170, 0, DECK_Z])
        dog_proxy_model(dog_size);
}

if (part == "frame") d04_frame();
else if (part == "belt") d04_belt();
else if (part == "potty_gate") d04_potty_gate();
else if (part == "waste_drawer") d04_waste_drawer();
else if (part == "wash_bar") d04_wash_bar();
else if (part == "odor_fan") d04_odor_fan();
else if (part == "safety_guard") d04_safety_guard();
else if (part == "dog_proxy") d04_dog_proxy();
else if (part == "assembly") {
    color([0.86, 0.88, 0.90]) d04_frame();
    color([0.14, 0.16, 0.18]) translate([0, 0, 150 * exploded]) d04_belt();
    color([0.64, 0.70, 0.75]) translate([-140 * exploded, 0, 60 * exploded]) d04_potty_gate();
    color([0.22, 0.56, 0.52]) translate([0, -340 * exploded, 0]) d04_waste_drawer();
    color([0.16, 0.62, 0.86]) translate([0, 220 * exploded, 0]) d04_wash_bar();
    color([0.88, 0.52, 0.18]) translate([0, 0, 240 * exploded]) d04_odor_fan();
    color([0.76, 0.56, 0.36]) translate([0, 0, 340 * exploded]) d04_dog_proxy();
    color([0.72, 0.88, 0.96, 0.28]) translate([0, 0, 260 * exploded]) d04_safety_guard();
}
