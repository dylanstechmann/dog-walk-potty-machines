// D03 — Wall-Mount Fold-Away Apartment Station (Track 1 Automated Home / Tier A Compact)
// Deployed footprint target: 1280 x 660 x 1280 mm | Folded: 757 mm from the wall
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

// Deck hinge. Everything on the deck behind the hinge stays inside NOSE_R, so it can turn past the fixed parts.
HINGE = [-58, 152];
NOSE_R = 37.8;
// Pull-type lift springs (|Y| = 320 mm): cabinet pin and deck pin.
SPRING_CABINET = [-280, 550];
SPRING_DECK = [78, 174];

// Points on a circle about the hinge, from angle a0 to a1.
function about_hinge(r, a0, a1, n = 22) =
    [for (i = [0 : n]) let (a = a0 + (a1 - a0) * i / n) HINGE + r * [cos(a), sin(a)]];

module d03_frame() {
    // Stationary rear wall-mount French-cleat cabinet (X = -640..-360, 280 mm deep)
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

    // Stationary rear potty-dock side rails (X = -360..-96). The deck rails' rounded ends swing out to X = -94.
    for (sy = [-1, 1]) {
        translate([-228, sy * (W / 2 - 28), DECK_Z - 38])
            cube([264, 44, 72], center = true);
        // Rear dock support legs under stationary hinge gusset (X = -112)
        foot_pad([-112, sy * (W / 2 - 40)], 22, 24);
        translate([-112, sy * (W / 2 - 36), 24])
            extrusion_beam_z(DECK_Z - 60, 28);
        // Hinge bracket on the outside of the fixed rail. It carries the deck shaft in a Ø12.5 mm hole and stands
        // 0.5 mm off the deck rail.
        translate([-123, sy * 326.5, HINGE[1]])
            cube([54, 7, 44], center = true);
        translate([HINGE[0], sy * 327.25, HINGE[1]])
            rotate([90, 0, 0])
                linear_extrude(height = 5.5, center = true)
                    difference() {
                        hull() {
                            circle(r = 20);
                            translate([-42, 0]) square([8, 40], center = true);
                        }
                        circle(d = 12.5);
                    }
        // Bracket that carries the lift spring's upper pin 80 mm ahead of the cabinet, outboard of the splash wings
        translate([-317, sy * 320, SPRING_CABINET[1]])
            cube([88, 14, 24], center = true);
    }

    // Stationary rear slotted relief grate clearly forward of cabinet face (X = -340..-140)
    // Wave 19: 1:1 with d03_relief_grate_compact.dxf (6x 16x412x3 mm slots on 26 mm pitch)
    translate([-240, 0, 0])
        potty_relief_grate(
            len_x = 200, wid_y = INNER_W - 16, z_center = DECK_Z - 1.5,
            slot_count = 6, slot_w = 16, slot_span = 412, slot_pitch = 26, thick = 3
        );
    // Fixed cowl behind the deck's rounded nose: 2.7 mm from it at every fold angle, and 1.0 mm clear of the wash bar
    // (X_max = -117). Side tabs (|Y| = 269..285) tie it into the fixed rails.
    translate([-99.75, 0, 153])
        cube([2.5, 544, 74], center = true);
    translate([-107.25, 0, 188.75])
        cube([17.5, 544, 2.5], center = true);
    for (sy = [-1, 1]) {
        translate([-99.75, sy * 277.0, 152.0])
            cube([2.5, 16.0, 72.0], center = true);
    }
}

module d03_belt() {
    // Hinged 726 mm fold-away walking deck (X = -86..+640), turning about X = -58, Z = 152 mm (28 mm from the rail's rear
    // edge, as in d03_fold_deck_side_rail.dxf) from 0 to 88 deg.
    for (sy = [-1, 1]) {
        // 726 x 72 mm deck side rail. Its rear end is rounded to R36 about the hinge.
        translate([0, sy * (W / 2 - 28), 0])
            rotate([90, 0, 0])
                linear_extrude(height = 44, center = true)
                    intersection() {
                        translate([277, DECK_Z - 38]) square([726, 72], center = true);
                        union() {
                            translate(HINGE) circle(r = 36, $fn = 96);
                            translate([HINGE[0], 0]) square([800, 400]);
                        }
                    }
        // Lower pin of the lift spring, outboard of the splash wings
        translate([SPRING_DECK[0], sy * 320, SPRING_DECK[1]])
            cube([16, 14, 20], center = true);
        // Front flip-down support legs & feet that fold cleanly upright with the deck
        foot_pad([590, sy * (W / 2 - 40)], 24, 24);
        translate([590, sy * (W / 2 - 36), 24])
            extrusion_beam_z(DECK_Z - 60, 32);
    }
    // Ø12 mm hardened hinge shaft, running through both deck rails and both fixed hinge brackets
    translate([HINGE[0], 0, HINGE[1]])
        rotate([90, 0, 0])
            cylinder(h = W, r = 6, center = true);
    // Front deck crossbar bumper recessed to X = 614..640 (+7.4 mm clear of the front slats' corners at X = 606.6)
    translate([627, 0, DECK_Z - 38])
        cube([26, W - 16, 72], center = true);
    // Roller hoods that ride with the deck. Their faces all slope, because belt_preview reads any flat face at or above
    // DECK_Z as a slat. They clear the moving slats' corners (R = 44.6 mm about the roller) by >= 1.8 mm.
    // Rear hood: 3 mm sheet with a nose rolled about the hinge, so its gap to the fixed cowl never changes. It runs forward
    // under DECK_Z, then rises over the roller to a lip 6.5 mm above the rear slat's edge.
    rotate([90, 0, 0])
        linear_extrude(height = 560, center = true)
            polygon(points = concat(
                about_hinge(NOSE_R, 205, 92),
                [[-12.7, 189.2], [7.26, 198.57], [26.85, 199.5], [26.85, 196.5], [8, 195.6], [-12, 186.2]],
                about_hinge(NOSE_R - 3, 90, 205)
            ));
    // Cheek plates (|Y| = 274..280) close the hood's ends. Bosses (|Y| = 272.5..288) weld them to the deck rails.
    for (sy = [-1, 1]) {
        translate([0, sy * 277.0, 0])
            rotate([90, 0, 0])
                linear_extrude(height = 6.0, center = true)
                    polygon(points = concat(
                        about_hinge(NOSE_R, 205, 92),
                        [[-12.7, 189.2], [7.26, 198.57], [26.85, 199.5], [26.85, 144]]
                    ));
        translate([-54.0, sy * 280.25, 152.0])
            cube([24.0, 15.5, 16.0], center = true);
    }
    // Front hood: lip 4.4 mm above the front slat (Z = 200.09), joined to the bumper at X = 614..640
    rotate([90, 0, 0])
        linear_extrude(height = 560, center = true)
            polygon(points = [
                [557.15, 204.5],
                [557.15, 207.5],
                [640.0, 199.0],
                [640.0, 188.0],
                [614.0, 188.0],
                [614.0, 196.0]
            ]);
    // Compact dog-paced slat-mill deck. Rollers at X = 22 and 562, as in d03_fold_deck_side_rail.dxf, so 34 slats on a
    // 38.1 mm pitch close the loop with 1.8 mm of slack.
    translate([292, 0, 0])
        slat_mill_deck(len_x = 608, wid_y = INNER_W, z_top = DECK_Z, slat_pitch = 38.1, slat_gap = 3.1, curve_rise = 16);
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
    // Recessed 30 mm rearward (X = -183..-117) so hinged belt clears wash_bar by >= 13 mm across 0..88 deg sweep
    translate([-150, 0, 0])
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
    // Pull-type lift springs with the deck down: Ø19 mm cylinder at the cabinet, Ø6 mm rod at the deck
    color([0.18, 0.22, 0.27])
        for (sy = [-1, 1]) {
            top = [SPRING_CABINET[0], sy * 320, SPRING_CABINET[1]];
            low = [SPRING_DECK[0], sy * 320, SPRING_DECK[1]];
            mid = top + (low - top) * 294 / norm(low - top);
            capsule(top, mid, 9.5);
            capsule(mid, low, 3);
        }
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
