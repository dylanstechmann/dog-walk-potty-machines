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

    // Stationary rear potty-dock side rails (X = -360..-88 -> cleanly stops behind X = -86 mm rail split)
    for (sy = [-1, 1]) {
        translate([-224, sy * (W / 2 - 28), DECK_Z - 38])
            cube([272, 44, 72], center = true);
        // Rear dock support legs under stationary hinge gusset (X = -112)
        foot_pad([-112, sy * (W / 2 - 40)], 22, 24);
        translate([-112, sy * (W / 2 - 36), 24])
            extrusion_beam_z(DECK_Z - 60, 28);
        // Outboard upper cabinet gas-strut ball-stud clevis (|Y| = 320 mm, clears splash wings [292..312])
        translate([-354, sy * 320, 560])
            cube([14, 14, 24], center = true);
    }

    // Stationary rear slotted relief grate clearly forward of cabinet face (X = -340..-140)
    // Wave 19: 1:1 with d03_relief_grate_compact.dxf (6x 16x412x3 mm slots on 26 mm pitch)
    translate([-240, 0, 0])
        potty_relief_grate(
            len_x = 200, wid_y = INNER_W - 16, z_center = DECK_Z - 1.5,
            slot_count = 6, slot_w = 16, slot_span = 412, slot_pitch = 26, thick = 3
        );
    // Wave 19/20: Stationary rear anti-pinch roller apron cowl clearing d03_wash_bar (X_max = -117) by +1.0 mm
    // and clearing the entire 0..88 deg hinged d03_belt + folding top hood sweep by >= +1.65 mm.
    // Upper cowl spans |Y| <= 272 (clearing rear leg clamp zone |Y| >= 280 and splash wings |Y| >= 292),
    // with lower side mounting tabs (|Y| = 269..285, Z = 116..188) anchored solidly into the stationary rear rails.
    translate([-114.75, 0, 159.75])
        cube([2.5, 544, 87.5], center = true);
    translate([-105.25, 0, 202.0])
        cube([21.5, 544, 3.0], center = true);
    for (sy = [-1, 1]) {
        translate([-114.75, sy * 277.0, 152.0])
            cube([2.5, 16.0, 72.0], center = true);
    }
}

module d03_belt() {
    // Hinged 726 mm fold-away walking deck assembly (X = -86..+640, pivoting at X = -58, Z = 152 mm — 28 mm from rear edge matching DXF)
    // Clears wash_bar (-183..-117) across the entire 0..88 deg fold sweep with zero overlap
    for (sy = [-1, 1]) {
        // 726 x 72 mm fold-deck side rail matching d03_fold_deck_side_rail.dxf
        translate([277, sy * (W / 2 - 28), DECK_Z - 38])
            cube([726, 44, 72], center = true);
        // Outboard deck gas-strut ball-stud clevis ahead of hinge (|Y| = 320 mm, clears splash wings [292..312])
        translate([42, sy * 320, DECK_Z - 14])
            cube([16, 14, 20], center = true);
        // Front flip-down support legs & feet that fold cleanly upright with the deck
        foot_pad([590, sy * (W / 2 - 40)], 24, 24);
        translate([590, sy * (W / 2 - 36), 24])
            extrusion_beam_z(DECK_Z - 60, 32);
    }
    // Ø12 mm hardened deck hinge pivot shaft aligned 1:1 with DXF bore (28 mm from -86 rear edge -> X = -58, Z = 152 mm)
    translate([-58, 0, DECK_Z - 38])
        rotate([90, 0, 0])
            cylinder(h = W - 12, r = 6, center = true);
    // Front deck crossbar bumper recessed to X = 614..640 (+2.71 mm clear of front moving-slat R_corner = 611.29)
    translate([627, 0, DECK_Z - 38])
        cube([26, W - 16, 72], center = true);
    // Wave 19: Fold-safe above-slat anti-pinch roller apron hoods riding with d03_belt
    // Both hoods use strictly sloped upper/lower faces (zero flat horizontal face >= DECK_Z = 190 so belt_preview
    // isolates walking slats cleanly) and clear the moving rigid-slat corner envelope (R_corner = 45.29 mm) by >= +1.80 mm.
    // Rear folding top hood (X = -86.0..-32.25, 6.50 mm entry gap above DECK_Z = 190; 8.86 mm 2D seam to stationary cowl < 12 mm probe)
    // Inboard cheek plates (|Y| = 274..280, strictly inboard of stationary rear rail/leg at |Y| >= 280 and outboard of upper cowl |Y| <= 272)
    // anchor into both hinged fold-deck side rails via low-radius pivot bosses (X = -66..-42, |Y| = 272.5..288, Z = 144..160;
    // max pivot radius 17.89 mm -> min_x = -75.89 mm, clearing stationary rail X = -88 by +12.11 mm across 0..88 deg).
    rotate([90, 0, 0])
        linear_extrude(height = 560, center = true)
            polygon(points = [
                [-32.25, 196.5],
                [-32.25, 199.5],
                [-86.0, 198.0],
                [-86.0, 195.0]
            ]);
    for (sy = [-1, 1]) {
        translate([0, sy * 277.0, 0])
            rotate([90, 0, 0])
                linear_extrude(height = 6.0, center = true)
                    polygon(points = [
                        [-32.25, 144.0],
                        [-32.25, 199.5],
                        [-86.0, 198.0],
                        [-86.0, 144.0]
                    ]);
        translate([-54.0, sy * 280.25, 152.0])
            cube([24.0, 15.5, 16.0], center = true);
    }
    // Front sloped above-slat roller apron hood (4.74 mm entry gap above front slat Z = 199.76; joins bumper X = 614..640)
    rotate([90, 0, 0])
        linear_extrude(height = 560, center = true)
            polygon(points = [
                [552.25, 204.5],
                [552.25, 207.5],
                [640.0, 199.0],
                [640.0, 188.0],
                [614.0, 188.0],
                [614.0, 196.0]
            ]);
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
    // Deployed outboard damped gas struts (|Y| = 320 mm, zero splash-wing penetration)
    color([0.18, 0.22, 0.27])
        for (sy = [-1, 1]) {
            capsule([-354, sy * 320, 560], [42, sy * 320, DECK_Z - 14], 7, 5.5);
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
