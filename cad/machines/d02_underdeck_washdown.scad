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
    for (sx = [-1, 1], sy = [-1, 1]) {
        foot_pad([sx * (L / 2 - 65), sy * (W / 2 - 42)], 28, 24);
    }
    for (sy = [-1, 1]) {
        translate([0, sy * (W / 2 - 24), 140])
            cube([L - 30, 48, 232], center = true);
    }
    // Rev C: bottom sump pan Z = 24..34 mm (matches 10 mm DXF sill, leaving +2.0 mm clearance below Z = 36..116 drawer)
    translate([30, 0, 29])
        cube([L - 120, W - 72, 10], center = true);
    // Wave 19: Front anti-pinch roller apron hood (vertical wall X = 664..690 clears Ø72 mm front roller X = 588..660
    // by +4.0 mm, eliminating the 6.0 mm solid overlap; top overhang hood X = 622.5..664.0 at Z = 255.5..260.0 clears
    // roller top Z = 253.0 by +2.5 mm and leaves 8.0 mm gap to front slat X = 614.5, blocking Ø12 mm probe)
    translate([L / 2 - 13, 0, 148])
        cube([26, W - 16, 224], center = true);
    translate([643.25, 0, 257.75])
        cube([41.5, INNER_W - 4, 4.5], center = true);
    // Wave 19: Rear anti-pinch roller apron hood (vertical skirt X = -540..-534 clears rear roller X = -530..-458 by
    // +4.0 mm; top overhang hood X = -540.0..-492.5 at Z = 255.5..260.0 leaves 8.0 mm gap to rear slat X = -484.5)
    translate([-537, 0, 220.5])
        cube([6, 624, 79], center = true);
    translate([-516.25, 0, 257.75])
        cube([47.5, INNER_W - 4, 4.5], center = true);
    // Rear bulkhead with unobstructed 382 x 262 mm carbon-plenum window + stationary negative-pressure carbon plenum
    difference() {
        translate([-L / 2 + 22, 0, 200])
            cube([44, W - 16, 352], center = true);
        translate([-L / 2 + 22, 0, 290])
            cube([50, 382, 262], center = true);
    }
    translate([-610, 0, 290])
        carbon_plenum_housing(box_x = 140, box_y = 380, box_z = 260, port_r = 94);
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
    translate([-645, 0, 906])
        cube([28, W - 20, 28], center = true);
    // Rev B: twin longitudinal 304 SS / UHMW under-belt glide rails (186.7 mm clear span)
    for (sy = [-1, 1]) {
        translate([65, sy * 93.35, 235.5])
            cube([990, 20, 19], center = true);
    }
    for (px = [-420, 550]) {
        // Rev C: tie rail crossbars cleanly across INNER_W (Y = +/-280 mm), clearing d02_belt side rails (|Y| = 282..298 mm)
        translate([px, 0, 234])
            cube([18, INNER_W, 16], center = true);
    }
    // Rev B: under-deck stainless suction baffle masking forward walking slats (X > -120 mm)
    translate([217.5, 0, 224])
        cube([675, INNER_W - 12, 4], center = true);
}

module d02_belt() {
    // 1190 mm perforated drainage belt (clears large_38kg 1180 mm stride requirement!)
    translate([65, 0, 0])
        perforated_drain_belt(len_x = 1190, wid_y = INNER_W, z_top = DECK_Z);
}

module d02_potty_gate() {
    // Compact under-deck stainless solid-waste scraper blade & diversion pivot (Z = 122..166)
    translate([-340, 0, 146]) {
        rotate([0, 18, 0])
            cube([120, INNER_W - 24, 12], center = true);
        rotate([90, 0, 0])
            cylinder(h = INNER_W + 20, r = 12, center = true);
    }
}

module d02_waste_drawer() {
    // Rev C: 80 mm HDPE drawer at Z = 36..116 mm (exact 2 mm top/bottom clearance in DXF bay Z = 34..118 mm)
    translate([-340, 0, 0])
        sealed_waste_drawer(len_x = 320, wid_y = INNER_W - 28, height_z = 80, z_bottom = 36);
}

module d02_wash_bar() {
    // Under-deck warm rinse manifold & air-knife bar cleanly forward of scraper & drawer (Z = 124..156)
    translate([120, 0, 0])
        wash_and_airknife_bar(wid_y = INNER_W - 18, z_center = 140);
}

module d02_odor_fan() {
    translate([-682, 0, 290])
        carbon_fan_impeller(fan_r = 88);
}

module d02_safety_guard() {
    for (sy = [-1, 1]) {
        translate([-240, sy * (W / 2 - 22), DECK_Z])
            splash_shield_panel(len_x = 800, wall_h = 600, thick = 10);
        translate([375, sy * (W / 2 - 22), DECK_Z])
            splash_shield_panel(len_x = 430, wall_h = 260, thick = 10);
    }
    // Wave 19: Rear splash guard seated at X = -538..-528 (+2.0 mm forward of carbon plenum X = -680..-540,
    // keeping carbon filter hatch dry/accessible and preserving D02 guard_check side window X = -479..609)
    translate([-533, 0, DECK_Z + 300])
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
    color([0.76, 0.56, 0.36]) translate([0, 0, 360 * exploded]) d02_dog_proxy();
    color([0.72, 0.88, 0.96, 0.35]) translate([0, 0, 260 * exploded]) d02_safety_guard();
} else {
    assert(false, str("Unknown part for D02: ", part));
}
