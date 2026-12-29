// D04 — Enclosed Carbon-Pod Walk & Relief Booth (Track 1 / Tier B Conditional Home)
// Deployed footprint target: 1560 x 750 x 1280 mm | Floor at Z = 0 | True 940 mm interior headroom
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
    d04_fixed_frame();
    d04_sprung_frame();
}

module d04_fixed_frame() {
    for (sx = [-1, 1], sy = [-1, 1]) {
        foot_pad([sx * (L / 2 - 80), sy * (W / 2 - 55)], 30, 28);
    }
    // Lower base chassis & open recessed trough below deck (INNER_W + 40 = 620 mm clears d04_belt shrouds at |Y|<=307)
    // Plus 310 x 84 mm side pull-out drawer bay cutout at X=-430, Z=32..116 (matching d04_base_plinth_side_plate.dxf;
    // leaves 6 mm solid plinth floor at Z=26..32 and clears d04_waste_drawer at Z=34..114)
    translate([0, 0, 122])
        difference() {
            cube([L, W, 192], center = true);
            translate([-10, 0, 24])
                cube([L - 110, INNER_W + 40, 174], center = true);
            translate([-430, 0, -48])
                cube([310, W + 4, 84], center = true);
        }
    // Front step-in threshold ramp
    translate([L / 2 - 36, 0, 96])
        cube([72, INNER_W, 148], center = true);

    // Semi-enclosed acoustic shell arch (Z = 220..1180 mm)
    // Interior cutout drops cleanly to Z = 206 mm (below DECK_Z) so belt & grate are 100% open!
    // Ceiling sits at Z = 1160 mm -> exact 940 mm clear headroom above DECK_Z = 220 mm!
    difference() {
        translate([0, 0, 700])
            cube([L - 20, W, 960], center = true); // Z = 220..1180
        // Main dog interior chamber: Z = 206..1160 (940 mm headroom above Z=220)
        translate([35, 0, 683])
            cube([L - 105, W - 76, 954], center = true);
        // Wide open front walk-in portal (+X): Z = 206..1100 (880 mm clear >= 840 mm large dog)
        // Wave 19: Full interior width (W - 76 = 674 mm) leaves clean 38.0 mm vertical front portal jamb walls
        // open on +X for the 40.0 mm open-throat sto_drop_timer_mount C-clamp (240 mm jamb depth; seated 64 mm C-clamp clears viewing pane by 181 mm)
        translate([L / 2 - 20, 0, 653])
            cube([140, W - 76, 894], center = true);
        // Large panoramic side viewing cutouts on both ±Y sides
        translate([120, 0, 720])
            cube([820, W + 40, 580], center = true);
        // Rear roof exhaust duct into carbon turret
        translate([-410, 0, 1170])
            cylinder(h = 60, r = 110, center = true);
    }

    // Four switches under the potty dock and four under the belt's side shrouds, all on ledges on the plinth's inner walls
    for (sy = [-1, 1]) {
        for (px = [-668, -322])
            deck_switch(px, sy * 293, DECK_Z - 6, wall = 310);
        for (px = [-125, 545])
            deck_switch(px, sy * 298, 146, wall = 310);
    }
    // Stationary roof carbon filter turret housing
    translate([-410, 0, 1220])
        rotate([0, 90, 0])
            carbon_plenum_housing(box_x = 100, box_y = 400, box_z = 340, port_r = 112);
}

// Everything a dog stands on besides the slats. The potty dock is one piece. The hoods and glide rails are bolted to the
// belt's side shrouds, so they move with the belt as the other. Nothing but the switches holds either piece up.
module d04_sprung_frame() {
    // Rear slotted relief grate (Wave 19: 1:1 with d04_booth_relief_grate.dxf: 6x 24x502x3 mm, 42 mm pitch) in its tray.
    // The tray fills the plinth from the rear wall to the belt, 4 mm from each side, and leaves 12 mm open for the spray.
    translate([-430, 0, 0])
        potty_relief_grate(
            len_x = 320, wid_y = INNER_W - 14, z_center = DECK_Z - 1.5,
            slot_count = 6, slot_w = 24, slot_span = 502, slot_pitch = 42, thick = 3
        );
    dock_tray(x = [-688, -239], half_y = 306, top = DECK_Z - 3, window = [-576, -284], window_y = 259,
              spray = [-270, -258], spray_y = 259, rib_y = 280, bars = 7, bar_h = 21, low = -301);
    // Exit lip between the spray and the rear hood
    translate([-248.5, 0, DECK_Z - 6])
        cube([19, 580, 12], center = true);
    // Wave 19: Above-slat anti-pinch roller apron hoods clearing the full moving rigid-slat corner envelope
    // (R_outer = 41.0 mm, R_corner = 45.29 mm) by >= +1.71 mm with <= 6.0 mm vertical entry clearance above slats
    // Rear roller apron hood (roller center X=-186, Z=179; R_corner X=-231.29, Z=224.29; wash_bar X_max=-238)
    translate([-234.5, 0, 189.5])
        cube([3, 612, 79], center = true);
    translate([-201.125, 0, 227.5])
        cube([69.75, 612, 3], center = true);
    // Front roller apron hood (roller center X=606, Z=179; R_corner X=651.29; front slat X=586.25, Z_top=231.85)
    translate([660.75, 0, 195.0])
        cube([14.5, 612, 90], center = true);
    translate([627.125, 0, 238.5])
        cube([81.75, 612, 3], center = true);
    // Its cover slopes down to the doorway sill (X = 715), over a trench 47 mm wide
    rotate([90, 0, 0])
        linear_extrude(height = 612, center = true)
            polygon([[660, 237], [667, 237], [711.5, 218.5], [711.5, 221.5], [668, 240], [660, 240]]);
    // Ends of the belt's 6 mm side plates (d04_belt_side_plate.dxf, |Y| = 301..307), bolted to the hoods. Along the
    // shrouds the plates are their outer 6 mm, and carry the rollers.
    for (px = [-222, 642], sy = [-1, 1])
        translate([px, sy * 304, 190])
            cube([28, 6, 40], center = true);

    // Rev C: twin curved under-slat POM-C glide rails (Y = +/-96.65 mm, 193.3 mm clear span)
    // supported by two transverse 6061-T6 tie-bars, bolted to the inner faces of the d04_belt shrouds (|Y| = 293 mm)
    // above the return slats (Z <= 143.6 mm), plus front riser pedestals bridging the curved nose rise.
    for (px = [-125, 545])
        translate([px, 0, 184])
            cube([20, 586, 16], center = true);
    for (sy = [-1, 1]) {
        translate([545, sy * 96.65, 195])
            cube([20, 20, 22], center = true);
        for (i = [0 : 12]) {
            x0 = -130 + i * 52;
            x1 = x0 + 52;
            u0 = (x0 + 220) / 860;
            u1 = (x1 + 220) / 860;
            z0 = 198 + 18 * pow(max(0, (u0 - 0.55) / 0.45), 2);
            z1 = 198 + 18 * pow(max(0, (u1 - 0.55) / 0.45), 2);
            hull() {
                translate([x0, sy * 96.65, z0]) cube([10, 18, 14], center = true);
                translate([x1, sy * 96.65, z1]) cube([10, 18, 14], center = true);
            }
        }
    }
}

module d04_belt() {
    translate([210, 0, 0])
        slat_mill_deck(len_x = 860, wid_y = INNER_W, z_top = DECK_Z, curve_rise = 18);
}

module d04_potty_gate() {
    translate([-430, 0, 0])
        rotary_odor_drum(wid_y = INNER_W - 14, z_center = 152, drum_r = 32);
}

module d04_waste_drawer() {
    // Rev C: 80 mm height at Z=34..114 mm clears Z=28 foot pads & Z=120 rotary drum and aligns to 84 mm DXF bay (Z=32..116)
    translate([-430, 0, 0])
        sealed_waste_drawer(len_x = 300, wid_y = INNER_W - 32, height_z = 80, z_bottom = 34);
}

module d04_wash_bar() {
    // Recessed 10 mm rearward (X = -302..-238) to clear rear moving-slat apron skirt (X = -236..-233) by +2.0 mm. It lies 4 mm
    // below the dock, which sinks 2.5 mm under a dog, and its end blocks (|Y| = 255..275) fit 2 mm inside the tray's side ribs.
    translate([-270, 0, 0])
        wash_and_airknife_bar(wid_y = INNER_W - 70, z_center = 186, block_x = 64);
}

module d04_odor_fan() {
    // Spinning horizontal rooftop impeller ONLY (reaches Z = 1280 mm)
    translate([-410, 0, 1272])
        rotate([0, 90, 0])
            carbon_fan_impeller(fan_r = 105);
}

module d04_safety_guard() {
    for (sy = [-1, 1]) {
        translate([120, sy * (W / 2 - 18), 430])
            splash_shield_panel(len_x = 810, wall_h = 580, thick = 10);
        translate([-460, sy * (INNER_W / 2 + 12), DECK_Z])
            splash_shield_panel(len_x = 440, wall_h = 760, thick = 10);
    }
}

module d04_dog_proxy() {
    translate([170, 0, DECK_Z])
        dog_proxy_model(dog_size);
}

if (part == "frame") d04_frame();
else if (part == "sprung") { d04_sprung_frame(); d04_belt(); }
else if (part == "fixed") {
    d04_fixed_frame(); d04_potty_gate(); d04_waste_drawer(); d04_wash_bar(); d04_safety_guard();
}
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
} else {
    assert(false, str("Unknown part for D04: ", part));
}
