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
SPRING_DECK = [78, 177];

// Splash panels. Each side is one 740 x 500 x 6 mm sheet with a 3 mm slot at the hinge pin. The rear pane stays put.
// The front wing swings in between the cabinet and the deck, so the deck can fold.
WING_PIN = [-135, 279.5];           // X and |Y| of the vertical hinge pin
WING_FACE = 283;                    // |Y| of the panels' inner face
PANEL_X = [-357.5, 382.5];
PANEL_Z = [190, 690];
WING_BOTTOM = 204;                  // clears the hoods and slats as the wing swings over them
WING_TAB = [115, 191.5];            // near the hinge the wing reaches lower, down to 3.5 mm above the fixed rail
FOLD_DEG = 88;                      // the deck rails land on rubber buffers at this angle
BUFFER = [-75.6, 690];              // middle of a buffer's face

// Points on a circle about the hinge, from angle a0 to a1.
function about_hinge(r, a0, a1, n = 22) =
    [for (i = [0 : n]) let (a = a0 + (a1 - a0) * i / n) HINGE + r * [cos(a), sin(a)]];

module d03_frame(flap = true) {
    d03_fixed_frame();
    d03_sprung_dock(flap);
}

module d03_fixed_frame() {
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
        // Bracket that carries the lift spring's upper pin 80 mm ahead of the cabinet, outboard of the splash panels
        translate([-317, sy * 320, SPRING_CABINET[1]])
            cube([88, 14, 24], center = true);
        // Welded 30 x 15 x 1.5 mm stainless frame (|Y| = 290..305) that holds the fixed splash pane and the wing's hinge.
        // Its post goes 70 mm down into the fixed rail, and its top rail is screwed to the cabinet. The lift spring passes
        // 5.5 mm outside it.
        translate([-262, sy * 297.5, 202.9])
            cube([190, 15, 30.2], center = true);
        translate([-152, sy * 297.5, 411.5])
            cube([30, 15, 587], center = true);
        translate([-232.4, sy * 297.5, BUFFER[1]])
            cube([255.2, 15, 30], center = true);
        translate([-358.5, sy * 309, BUFFER[1]])
            cube([3, 38, 40], center = true);
        // Rubber buffer (32 x 26 mm, M8) on the end of the top rail. The deck rail lands on it at FOLD_DEG.
        translate([BUFFER[0] - 27.5, sy * 306.5, BUFFER[1]])
            cube([3.2, 33, 30], center = true);
        translate([BUFFER[0] - 26, sy * 306.5, BUFFER[1]])
            rotate([0, 90, 0])
                cylinder(h = 26, d1 = 32, d2 = 21);
    }

    // Four switches under the potty dock
    for (px = [-335, -145], sy = [-1, 1])
        deck_switch(px, sy * 267, DECK_Z - 6, wall = 280);
}

// Potty dock: the grate in its tray, the cowl and the flap. It rests on the four switches above and nothing else.
module d03_sprung_dock(flap = true) {
    // Slotted relief grate clearly forward of cabinet face (X = -340..-140)
    // Wave 19: 1:1 with d03_relief_grate_compact.dxf (6x 16x412x3 mm slots on 26 mm pitch)
    translate([-240, 0, 0])
        potty_relief_grate(
            len_x = 200, wid_y = INNER_W - 16, z_center = DECK_Z - 1.5,
            slot_count = 6, slot_w = 16, slot_span = 412, slot_pitch = 26, thick = 3
        );
    // The tray ends 4 mm from the cabinet and the side rails, and leaves 12 mm open in front of the grate for the spray.
    dock_tray(x = [-356, -124], half_y = 276, top = DECK_Z - 3, window = [-326, -154], window_y = 214,
              spray = [-140, -128], spray_y = 244, rib_y = 254, bars = 6, bar_h = 12, low = -182);
    // Cowl behind the deck's rounded nose: 2.7 mm from it at every fold angle. Its top runs back over the wash bar to the tray.
    translate([-99.75, 0, 151.5])
        cube([2.5, 552, 71], center = true);
    translate([-113.25, 0, 185.75])
        cube([29.5, 552, 2.5], center = true);
    // Flap over the 40 mm groove between the cowl and the deck's rounded nose, level with the dock: 2 mm rubber with a 1 mm
    // stainless strip under it to carry a paw. Its tip rests on the nose. It bends up as the deck folds, but is drawn flat.
    if (flap)
        for (piece = [[-128, -96, 272], [-96, -62, 289]])
            intersection() {
                translate([0, piece[2], 0])
                    rotate([90, 0, 0])
                        linear_extrude(height = 2 * piece[2])
                            polygon(points = concat([[-62, 190], [-128, 190], [-128, 187]], about_hinge(38, 112.9, 96, 8)));
                translate([piece[0], -300, 180]) cube([piece[1] - piece[0], 600, 20]);
            }
}

module d03_belt() {
    d03_fold_deck();
    d03_sprung_belt();
}

module d03_fold_deck() {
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
        // Soft edge strip that closes the gap under the wing. Its top slopes in, so drips fall towards the deck, and its
        // rear end follows the wing's lower edge.
        intersection() {
            translate([-20, 0, 0])
                rotate([90, 0, 90])
                    linear_extrude(height = 398)
                        polygon([[sy * 286, 187.5], [sy * 292, 187.5], [sy * 292, 202.5], [sy * 286, 201]]);
            translate([0, sy * 289, 0])
                rotate([90, 0, 0])
                    linear_extrude(height = 10, center = true)
                        polygon([[-20, 187], [400, 187], [400, 205], [-3, 205]]);
        }
        // Stop for the wing's front edge: a foot with a magnet in it, and a 20 x 15 x 1.5 mm stainless upright. Touching the
        // wing at two heights keeps it from twisting. The upright passes 3 mm outside the pane frame when the deck is up.
        translate([360, 0, 0])
            rotate([90, 0, 90])
                linear_extrude(height = 20)
                    polygon([
                        [sy * 300, 187.5], [sy * 323, 187.5], [sy * 323, 418], [sy * 308, 420], [sy * 308, 227], [sy * 300, 228]
                    ]);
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
    // Four switches under the blocks on the belt's side plates
    for (px = [60, 520], sy = [-1, 1])
        deck_switch(px, sy * 269, 172, wall = 280, size = 20);
    // Clips on the bumper, 2.9 mm above the front ends of the side plates and 3.1 mm below the front hood, keep the belt in
    // while the deck folds
    for (sy = [-1, 1])
        translate([601, sy * 254, 187.65])
            cube([34, 16, 1.5], center = true);
}

// The belt and its hoods, bolted together. They rest on the four switches in the folding deck and nothing else.
module d03_sprung_belt() {
    // The outer 6 mm of the shrouds (|Y| = 251..257) are the belt's side plates (d03_belt_side_plate.dxf), which carry the
    // rollers and end 4 mm beyond the shrouds. Blocks bolted to them rest on the switches.
    for (sy = [-1, 1]) {
        for (px = [-2, 586])
            translate([px, sy * 254, 150])
                cube([4, 6, 68], center = true);
        for (px = [60, 520])
            translate([px, sy * 267, 178])
                cube([22, 22, 12], center = true);
        // A 20 x 3 mm strip on the blocks covers the slot beside the belt, up to 4 mm from the deck rail
        translate([300.5, sy * 266.5, 185.5])
            cube([549, 19.5, 3], center = true);
    }
    // Roller hoods. Their faces all slope, because belt_preview reads any flat face at or above
    // DECK_Z as a slat. They clear the moving slats' corners (R = 44.6 mm about the roller) by >= 1.8 mm.
    // Rear hood: 3 mm sheet with a nose rolled about the hinge, so its gap to the fixed cowl never changes. It runs forward
    // under DECK_Z, then rises over the roller to a lip 6.5 mm above the rear slat's edge.
    rotate([90, 0, 0])
        linear_extrude(height = 552, center = true)
            polygon(points = concat(
                about_hinge(NOSE_R, 205, 92),
                [[-12.7, 189.2], [7.26, 198.57], [26.85, 199.5], [26.85, 196.5], [8, 195.6], [-12, 186.2]],
                about_hinge(NOSE_R - 3, 90, 205)
            ));
    // Cheek plates (|Y| = 270..276) close the hood's ends, 4 mm inside the deck rails. The hinge shaft passes through them.
    // They can sink 3 mm before they touch it, but rise only 1.5 mm, which holds the belt in while the deck folds.
    // Blocks tie them to the belt's side plates, above the rear roller's bearings.
    for (sy = [-1, 1]) {
        translate([0, sy * 273.0, 0])
            rotate([90, 0, 0])
                linear_extrude(height = 6.0, center = true)
                    difference() {
                        polygon(points = concat(
                            about_hinge(NOSE_R, 205, 92),
                            [[-12.7, 189.2], [7.26, 198.57], [26.85, 199.5], [26.85, 144]]
                        ));
                        translate(HINGE + [0, 0.75]) circle(d = 16.5);
                    }
        translate([14, sy * 265.5, 176])
            cube([22, 21, 16], center = true);
    }
    // Front hood: lip 4.4 mm above the front slat (Z = 200.09) and 3.5 mm above the bumper at X = 614..640. Tabs of the
    // side plates (|Y| = 251..257) hold it and end inside its 3 mm sheet.
    rotate([90, 0, 0])
        linear_extrude(height = 552, center = true)
            polygon(points = [
                [557.15, 204.5],
                [557.15, 207.5],
                [640.0, 199.0],
                [640.0, 191.5],
                [614.0, 191.5],
                [614.0, 196.0]
            ]);
    for (sy = [-1, 1])
        translate([574, sy * 254, 192])
            cube([16, 6, 24], center = true);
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
    // Recessed 30 mm rearward (X = -183..-117) so hinged belt clears wash_bar by >= 13 mm across 0..88 deg sweep, and 4 mm
    // below the dock, which sinks 2.5 mm under a dog
    translate([-150, 0, 0])
        wash_and_airknife_bar(wid_y = INNER_W - 24, z_center = 164);
}

module d03_odor_fan() {
    // Circular spinning impeller mounted flush inside upper cabinet scrubber window
    translate([-356, 0, 980])
        rotate([0, 0, 180])
            carbon_fan_impeller(fan_r = 95);
}

// One wing in the walking position. The hinge pin is the Z axis, X runs along the wing and Y points outboard.
module d03_wing() {
    face = WING_FACE - WING_PIN[1];
    tip = PANEL_X[1] - WING_PIN[0];
    // 6 mm sheet
    translate([0, face + 6, 0])
        rotate([90, 0, 0])
            linear_extrude(height = 6)
                polygon([
                    [1.5, WING_TAB[1]], [WING_TAB[0], WING_TAB[1]], [WING_TAB[0] + 12, WING_BOTTOM], [tip, WING_BOTTOM],
                    [tip, PANEL_Z[1] - 14], [tip - 14, PANEL_Z[1]], [1.5, PANEL_Z[1]]
                ]);
    // Hinge leaf inside and 20 x 3 mm backing strip outside
    translate([3.7, face - 1.5, 205]) cube([16.3, 1.6, 450]);
    translate([3, face + 5.9, 205]) cube([20, 3.1, 450]);
    // 20 x 10 x 1.5 mm aluminium tube along the bottom and front edges, and the pad that meets the stop's upright
    translate([80, face + 5.9, WING_BOTTOM]) cube([tip - 80, 10.1, 20]);
    translate([tip - 20, face + 5.9, WING_BOTTOM]) cube([20, 10.1, 472]);
    translate([tip - 20, face + 15.9, 398]) cube([20, 8.6, 20]);
}

// Both wings, turned in by `left` (+Y) and `right` (-Y) degrees. The one that goes in first ends up behind the other.
module d03_wings(left = 0, right = 0) {
    translate([WING_PIN[0], WING_PIN[1], 0]) rotate([0, 0, -left]) d03_wing();
    mirror([0, 1, 0])
        translate([WING_PIN[0], WING_PIN[1], 0]) rotate([0, 0, -right]) d03_wing();
}

module d03_safety_guard() {
    for (sy = [-1, 1]) {
        // Fixed rear pane, 2.5 mm from the cabinet
        translate([(PANEL_X[0] + WING_PIN[0] - 1.5) / 2, sy * (WING_FACE + 3), (PANEL_Z[0] + PANEL_Z[1]) / 2])
            cube([WING_PIN[0] - 1.5 - PANEL_X[0], 6, PANEL_Z[1] - PANEL_Z[0]], center = true);
        // Continuous hinge: 7 mm knuckle and the leaf screwed through the pane into the post
        translate([WING_PIN[0], sy * WING_PIN[1], 205]) cylinder(h = 450, d = 7);
        translate([WING_PIN[0] - 11, sy * (WING_FACE - 0.7), 430]) cube([18, 1.6, 450], center = true);
    }
    d03_wings();
}

module d03_dog_proxy() {
    translate([180, 0, DECK_Z])
        dog_proxy_model(dog_size);
}

if (part == "frame") d03_frame();
else if (part == "sprung") { d03_sprung_dock(); d03_sprung_belt(); }
else if (part == "fixed") {
    d03_fixed_frame(); d03_fold_deck(); d03_potty_gate(); d03_waste_drawer(); d03_wash_bar(); d03_safety_guard();
}
else if (part == "frame_without_flap") d03_frame(flap = false);  // for the fold check: the flap bends out of the way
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
