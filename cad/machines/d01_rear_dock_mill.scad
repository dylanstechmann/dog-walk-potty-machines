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
    d01_fixed_frame();
    d01_sprung_frame();
}

module d01_fixed_frame() {
    for (sx = [-1, 1], sy = [-1, 1]) {
        foot_pad([sx * (L / 2 - 70), sy * (W / 2 - 42)], 26, 24);
    }
    for (sy = [-1, 1]) {
        translate([0, sy * (W / 2 - 25), 42])
            cube([L - 36, 50, 36], center = true);
        translate([70, sy * (W / 2 - 22), DECK_Z - 32])
            cube([L - 140, 44, 64], center = true);
        for (px = [-720, -250, 260, 720]) {
            translate([px, sy * (W / 2 - 22), 24])
                extrusion_beam_z(DECK_Z - 24, 34);
        }
    }
    for (px = [-735, -250, 260, 720]) {
        translate([px, 0, 42])
            cube([36, W - 40, 36], center = true);
    }
    // Front entry ramp reaching floor Z = 0, as wide as the deck: 4 mm from the side rails
    translate([715, 0, 0])
        hull() {
            translate([45, 0, 9]) cube([10, 604, 18], center = true);
            translate([-45, 0, 206]) cube([10, 604, 20], center = true);
        }
    // Stationary front harness-tether arch & guide rail frame (Z up to 960 mm, 0 kg moving)
    for (sy = [-1, 1]) {
        translate([690, sy * (W / 2 - 24), DECK_Z])
            extrusion_beam_z(960 - DECK_Z - 24, 30);
        translate([220, sy * (W / 2 - 24), 760])
            cube([960, 26, 26], center = true);
        translate([-250, sy * (W / 2 - 24), DECK_Z])
            extrusion_beam_z(555, 28);
    }
    translate([690, 0, 945])
        cube([30, W - 18, 30], center = true);
    // Rear carbon filter housing (X = -745..-623 -> +3.0 mm clear of grate rear edge at X = -620)
    translate([-684, 0, 260])
        carbon_plenum_housing(box_x = 122, box_y = 320, box_z = 260, port_r = 90);
    // Four switches under the potty dock and four under the belt's side shrouds
    for (sy = [-1, 1]) {
        for (px = [-600, -322])
            deck_switch(px, sy * 291, DECK_Z - 6, wall = 306);
        for (px = [-125, 535])
            deck_switch(px, sy * 290, 146, wall = 306, hang = 160);
    }
}

// Everything a dog stands on besides the slats. The potty dock is one piece. The hoods and glide rails are bolted to the
// belt's side shrouds, so they move with the belt as the other. Nothing but the switches holds either piece up.
module d01_sprung_frame() {
    // Slotted rear potty relief grate (1:1 with d01_rear_potty_relief_grate.dxf: 6x 24x484x3 mm, 42 mm pitch) in its tray.
    // The tray ends 4 mm from the side rails.
    translate([-460, 0, 0])
        potty_relief_grate(
            len_x = 320, wid_y = INNER_W - 12, z_center = DECK_Z - 1.5,
            slot_count = 6, slot_w = 24, slot_span = 484, slot_pitch = 42, thick = 3
        );
    dock_tray(x = [-620, -244], half_y = 302, top = DECK_Z - 3, window = [-606, -314], window_y = 250,
              spray = [-300, -286], spray_y = 250, rib_y = 278, bars = 6, bar_h = 21, low = -314);
    // Exit paw-rinse grate lip
    translate([-265, 0, DECK_Z - 6])
        cube([42, 604, 12], center = true);
    // Wave 19: Above-slat anti-pinch roller apron hoods clearing the full moving rigid-slat corner envelope
    // (R_outer = 41.0 mm, R_corner = hypot(41.0, 19.25) = 45.29 mm) by >= +1.71 mm while leaving <= 6.0 mm
    // vertical entry clearance above the walking slats (blocking the Ø12 mm probe rod with zero belt jamming)
    // Rear roller apron hood (roller center X=-181, Z=179, r=34; R_corner X=-226.29, Z=224.29; wash_bar X_max=-233)
    translate([-229.5, 0, 192.5])
        cube([3, 604, 73], center = true);
    translate([-201.125, 0, 227.5])
        cube([59.75, 604, 3], center = true);
    // Front roller apron hood (roller center X=591, Z=179, r=34; R_corner X=636.29; front slat X=581.25, Z_top=233.89)
    translate([646.75, 0, 198.75])
        cube([16.5, 604, 85.5], center = true);
    translate([618.125, 0, 240.0])
        cube([73.75, 604, 3], center = true);
    // Ends of the belt's 6 mm side plates (d01_belt_side_plate.dxf, |Y| = 291..297), bolted to the hoods. Along the
    // shrouds the plates are their outer 6 mm, and carry the rollers.
    for (px = [-216.5, 626.5], sy = [-1, 1])
        translate([px, sy * 294, 190])
            cube([27, 6, 40], center = true);
    // Rev C: twin curved under-slat POM-C glide rails (Y = +/-93.35 mm, 186.7 mm clear span)
    // supported by two transverse 6061-T6 tie-bars, bolted to the inner faces of the d01_belt side shrouds (|Y| = 283 mm)
    // above the return slats (Z <= 143.6 mm), plus front riser pedestals bridging the curved nose rise.
    for (px = [-125, 535])
        translate([px, 0, 184])
            cube([20, 566, 16], center = true);
    for (sy = [-1, 1]) {
        translate([535, sy * 93.35, 198])
            cube([20, 20, 16], center = true);
        for (i = [0 : 12]) {
            x0 = -130 + i * 52;
            x1 = x0 + 52;
            u0 = (x0 + 215) / 840;
            u1 = (x1 + 215) / 840;
            z0 = 198 + 20 * pow(max(0, (u0 - 0.55) / 0.45), 2);
            z1 = 198 + 20 * pow(max(0, (u1 - 0.55) / 0.45), 2);
            hull() {
                translate([x0, sy * 93.35, z0]) cube([10, 18, 14], center = true);
                translate([x1, sy * 93.35, z1]) cube([10, 18, 14], center = true);
            }
        }
    }
}

module d01_belt() {
    // Rollers at X = -181 and 591, so 42 slats on a 42 mm pitch close the loop with 6.4 mm of slack.
    translate([205, 0, 0])
        slat_mill_deck(len_x = 840, wid_y = INNER_W, z_top = DECK_Z, curve_rise = 20);
}

module d01_potty_gate() {
    translate([-460, 0, 0])
        rotary_odor_drum(wid_y = INNER_W - 12, z_center = 152, drum_r = 32);
}

module d01_waste_drawer() {
    // Rev C: 80 mm height at Z=34..114 mm clears Z=24 floor rails & Z=120 rotary drum and aligns to 84 mm DXF bay (Z=32..116)
    translate([-460, 0, 0])
        sealed_waste_drawer(len_x = 300, wid_y = INNER_W - 40, height_z = 80, z_bottom = 34);
}

module d01_wash_bar() {
    // The nozzles end 4 mm below the dock's lip, which sinks 2.5 mm under a dog. The end blocks stop 2 mm short of the
    // belt's rear hood, which sinks too
    translate([-265, 0, 0])
        wash_and_airknife_bar(wid_y = INNER_W - 24, z_center = 188, block_x = 64);
}

module d01_odor_fan() {
    translate([-748, 0, 260])
        carbon_fan_impeller(fan_r = 84);
}

module d01_safety_guard() {
    // Wave 19: Side panels seated squarely on upper side rails (|Y| = 328 on rail [306..350], X = -620..-278
    // covering full rear grate and clearing rear stanchion [-264..-236] by +14 mm for timer-clamp access);
    // rear panel at X = -620..-610 (+3.0 mm clear of carbon_plenum_housing X = -745..-623)
    for (sy = [-1, 1]) {
        translate([-449, sy * 328, DECK_Z])
            splash_shield_panel(len_x = 342, wall_h = 600, thick = 10);
    }
    // The rear panel stands on the side rails and clears the dock below it by 3 mm
    difference() {
        translate([-615, 0, DECK_Z + 300])
            cube([10, 666, 600], center = true);
        translate([-615, 0, DECK_Z])
            cube([12, 608, 6], center = true);
    }
}

module d01_dog_proxy() {
    translate([180, 0, DECK_Z])
        dog_proxy_model(dog_size);
}

if (part == "frame") d01_frame();
else if (part == "sprung") { d01_sprung_frame(); d01_belt(); }
else if (part == "fixed") {
    d01_fixed_frame(); d01_potty_gate(); d01_waste_drawer(); d01_wash_bar(); d01_safety_guard();
}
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
    color([0.76, 0.56, 0.36]) translate([0, 0, 340 * exploded]) d01_dog_proxy();
    color([0.72, 0.88, 0.96, 0.35]) translate([0, 0, 260 * exploded]) d01_safety_guard();
} else {
    assert(false, str("Unknown part for D01: ", part));
}
