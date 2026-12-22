// D03 — Wall-Mount Fold-Away Apartment Station (Track 1 Automated Home / Tier A Compact)
// Deployed footprint target: 1240 x 660 x 1280 mm | Stowed wall depth: 280 mm
// Designed for small & medium dogs (<= 26 kg); large_38kg explicitly out of envelope
use <../lib/common.scad>;
use <../lib/dog_envelope.scad>;
use <../lib/subsystems.scad>;

part = "assembly";
dog_size = "medium";
exploded = 0;

L = 1240;
W = 660;
H = 1280;
DECK_Z = 190;
INNER_W = 480;

module d03_frame() {
    // Stationary rear wall-mount French-cleat cabinet (X = -620..-340 -> 280 mm stowed depth!)
    translate([-480, 0, H / 2])
        difference() {
            cube([280, W, H], center = true);
            // Lower recess for slide-out potty drawer & grate
            translate([30, 0, -H / 2 + 125])
                cube([230, INNER_W + 24, 210], center = true);
            // Upper recess opening through front face (+X) for vertical carbon scrubber tower
            translate([80, 0, 340])
                cube([210, 360, 350], center = true);
        }
    // Wall French-cleat mounting bars on back face (X = -620)
    for (pz = [320, 980]) {
        translate([-612, 0, pz])
            cube([16, W - 40, 56], center = true);
    }

    // Fold-down hinged deck side rails (X = -340..+620) + front drop-down support feet on Z=0
    for (sy = [-1, 1]) {
        translate([140, sy * (W / 2 - 28), DECK_Z - 38])
            cube([960, 44, 72], center = true);
        // Front hinged support leg resting on floor Z = 0
        foot_pad([570, sy * (W / 2 - 40)], 24, 24);
        translate([570, sy * (W / 2 - 36), 24])
            extrusion_beam_z(DECK_Z - 60, 32);
        // Twin angled damped gas struts connecting cabinet to fold-down deck
        capsule([-360, sy * (W / 2 - 34), 680], [40, sy * (W / 2 - 34), DECK_Z - 16], 11, 9);
    }
    // Front deck end-cap crossbar (reaches X = +620)
    translate([602, 0, DECK_Z - 38])
        cube([36, W - 16, 72], center = true);
}

module d03_belt() {
    translate([140, 0, 0])
        slat_mill_deck(len_x = 840, wid_y = INNER_W, z_top = DECK_Z, curve_rise = 16);
}

module d03_potty_gate() {
    translate([-320, 0, 0])
        rotary_odor_gate(len_x = 240, wid_y = INNER_W - 16, z_center = 145, grate_z_offset = 42);
}

module d03_waste_drawer() {
    translate([-360, 0, 0])
        sealed_waste_drawer(len_x = 260, wid_y = INNER_W - 24, height_z = 98, z_bottom = 24);
}

module d03_wash_bar() {
    translate([-320, 0, 0])
        wash_and_airknife_bar(wid_y = INNER_W - 24, z_center = 180);
}

module d03_odor_fan() {
    // Vertical activated-carbon tower mounted in upper wall cabinet facing +X
    translate([-435, 0, 980])
        rotate([0, 0, 180])
            carbon_plenum_blower(box_x = 150, box_y = 330, box_z = 310, include_impeller = true);
}

module d03_safety_guard() {
    // Telescoping 500 mm splash wings along potty & mid-deck zone
    for (sy = [-1, 1]) {
        translate([-120, sy * (W / 2 - 28), DECK_Z])
            splash_shield_panel(len_x = 760, wall_h = 500, thick = 10);
    }
}

module d03_dog_proxy() {
    translate([140, 0, DECK_Z])
        dog_proxy_model(dog_size);
}

if (part == "frame") d03_frame();
else if (part == "belt") d03_belt();
else if (part == "potty_gate") d03_potty_gate();
else if (part == "waste_drawer") d03_waste_drawer();
else if (part == "wash_bar") d03_wash_bar();
else if (part == "odor_fan") d03_odor_fan();
else if (part == "safety_guard") d03_safety_guard();
else if (part == "dog_proxy") d03_dog_proxy();
else if (part == "assembly") {
    color([0.28, 0.32, 0.37]) d03_frame();
    color([0.14, 0.16, 0.18]) translate([0, 0, 150 * exploded]) d03_belt();
    color([0.64, 0.70, 0.75]) translate([-120 * exploded, 0, 60 * exploded]) d03_potty_gate();
    color([0.22, 0.56, 0.52]) translate([0, -280 * exploded, 0]) d03_waste_drawer();
    color([0.16, 0.62, 0.86]) translate([0, 200 * exploded, 0]) d03_wash_bar();
    color([0.88, 0.52, 0.18]) translate([180 * exploded, 0, 120 * exploded]) d03_odor_fan();
    color([0.72, 0.88, 0.96, 0.45]) translate([0, 0, 240 * exploded]) d03_safety_guard();
    color([0.76, 0.56, 0.36]) translate([0, 0, 320 * exploded]) d03_dog_proxy();
}
