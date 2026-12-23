// D03 — Wall-Mount Fold-Away Apartment Station (Track 1 Automated Home / Tier A Compact)
// Deployed footprint target: 1280 x 660 x 1280 mm | Stowed wall depth: 280 mm
// Designed for small & medium dogs (<= 26 kg); large_38kg explicitly out of envelope
use <../lib/common.scad>;
use <../lib/dog_envelope.scad>;
use <../lib/subsystems.scad>;

part = "assembly";
dog_size = "medium";
exploded = 0;

L = 1280;
W = 660;
H = 1280;
DECK_Z = 190;
INNER_W = 480;

module d03_frame() {
    // Stationary rear wall-mount French-cleat cabinet (X = -640..-360 -> 280 mm stowed depth)
    translate([-500, 0, H / 2])
        difference() {
            cube([280, W, H], center = true);
            // Upper front (+X) recess for vertical carbon filter housing
            translate([75, 0, 340])
                cube([180, 346, 330], center = true);
        }
    // Wall French-cleat mounting bars on rear face (X = -640)
    for (pz = [320, 980]) {
        translate([-632, 0, pz])
            cube([16, W - 40, 56], center = true);
    }
    // Stationary carbon filter housing seated inside upper wall cabinet recess
    translate([-435, 0, 980])
        rotate([0, 0, 180])
            carbon_plenum_housing(box_x = 150, box_y = 330, box_z = 310, port_r = 102);

    // Stationary rear potty-dock side rails (X = -360..-88 -> cleanly stops behind X = -86 mm hinge!)
    for (sy = [-1, 1]) {
        translate([-224, sy * (W / 2 - 28), DECK_Z - 38])
            cube([272, 44, 72], center = true);
        // Rear dock support legs under stationary hinge gusset (X = -112)
        foot_pad([-112, sy * (W / 2 - 40)], 22, 24);
        translate([-112, sy * (W / 2 - 36), 24])
            extrusion_beam_z(DECK_Z - 60, 28);
        // Twin angled damped gas struts connecting cabinet to stationary hinge-gusset upper mount
        capsule([-360, sy * (W / 2 - 34), 640], [-102, sy * (W / 2 - 34), DECK_Z - 6], 11, 9);
    }

    // Stationary rear slotted relief grate clearly forward of cabinet face (X = -340..-140)
    translate([-240, 0, 0])
        potty_relief_grate(len_x = 200, wid_y = INNER_W - 16, z_center = DECK_Z - 6);
}

module d03_belt() {
    // Hinged 726 mm fold-away walking deck assembly (X = -86..+640, pivoting at X = -86, Z = 152 mm)
    // Clears wash_bar (-140..-100) and potty_gate (-268..-212) with zero overlap
    for (sy = [-1, 1]) {
        // 726 x 72 mm fold-deck side rail matching d03_fold_deck_side_rail.dxf
        translate([277, sy * (W / 2 - 28), DECK_Z - 38])
            cube([726, 44, 72], center = true);
        // Front flip-down support legs & feet that fold cleanly upright with the deck
        foot_pad([590, sy * (W / 2 - 40)], 24, 24);
        translate([590, sy * (W / 2 - 36), 24])
            extrusion_beam_z(DECK_Z - 60, 32);
    }
    // Ø12 mm hardened deck hinge pivot shaft seated flush inside the X = -86 mm rail rear face
    translate([-80, 0, DECK_Z - 38])
        rotate([90, 0, 0])
            cylinder(h = W - 12, r = 6, center = true);
    // Front deck crossbar bumper
    translate([622, 0, DECK_Z - 38])
        cube([36, W - 16, 72], center = true);
    // Compact dog-paced slat-mill deck (X = -80..+600)
    translate([260, 0, 0])
        slat_mill_deck(len_x = 680, wid_y = INNER_W, z_top = DECK_Z, curve_rise = 16);
}

module d03_potty_gate() {
    // Rotating gasketed odor drum cleanly forward of cabinet face (-360) and above drawer (102)
    translate([-240, 0, 0])
        rotary_odor_drum(wid_y = INNER_W - 16, z_center = 142, drum_r = 28);
}

module d03_waste_drawer() {
    translate([-240, 0, 0])
        sealed_waste_drawer(len_x = 200, wid_y = INNER_W - 24, height_z = 78, z_bottom = 24);
}

module d03_wash_bar() {
    translate([-120, 0, 0])
        wash_and_airknife_bar(wid_y = INNER_W - 24, z_center = 168);
}

module d03_odor_fan() {
    // Circular spinning impeller mounted flush inside upper cabinet scrubber window
    translate([-356, 0, 980])
        rotate([0, 0, 180])
            carbon_fan_impeller(fan_r = 95);
}

module d03_safety_guard() {
    for (sy = [-1, 1]) {
        translate([20, sy * (W / 2 - 28), DECK_Z])
            splash_shield_panel(len_x = 740, wall_h = 500, thick = 10);
    }
}

module d03_dog_proxy() {
    translate([180, 0, DECK_Z])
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
    color([0.64, 0.70, 0.75]) translate([-100 * exploded, 0, 60 * exploded]) d03_potty_gate();
    color([0.22, 0.56, 0.52]) translate([0, -280 * exploded, 0]) d03_waste_drawer();
    color([0.16, 0.62, 0.86]) translate([0, 200 * exploded, 0]) d03_wash_bar();
    color([0.88, 0.52, 0.18]) translate([140 * exploded, 0, 100 * exploded]) d03_odor_fan();
    color([0.76, 0.56, 0.36]) translate([0, 0, 320 * exploded]) d03_dog_proxy();
    color([0.72, 0.88, 0.96, 0.35]) translate([0, 0, 240 * exploded]) d03_safety_guard();
} else {
    assert(false, str("Unknown part for D03: ", part));
}
