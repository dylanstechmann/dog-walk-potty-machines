// D02 — Under-Deck Washdown Belt (Track 1 Automated Home / Tier B Flagship)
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
    // Wave 19: Above-slat anti-pinch roller apron hoods clearing the full moving rigid-slat corner envelope
    // (Ø72 mm rollers r=36, R_outer=43.0 mm, R_corner=hypot(43.0, 17.5)=46.42 mm) by +2.08 mm while leaving
    // a 5.50 mm vertical entry clearance above DECK_Z = 260 (blocking the Ø12 mm probe rod with zero belt jamming)
    // Front apron (front roller center X=624, Z=217; R_corner X=670.42, Z=263.42; wall X=672.5..690.0)
    translate([681.25, 0, 152.5])
        cube([17.5, W - 16, 233], center = true);
    translate([652.25, 0, 267.25])
        cube([75.5, 628, 3.5], center = true);
    // Rear apron (rear roller center X=-494, Z=217; R_corner X=-540.42, Z=263.42; skirt X=-546.0..-542.5)
    translate([-544.25, 0, 225.0])
        cube([3.5, 628, 88], center = true);
    translate([-515.25, 0, 267.25])
        cube([61.5, 628, 3.5], center = true);
    // Rear bulkhead with unobstructed 382 x 262 mm carbon-plenum window + stationary negative-pressure carbon plenum
    // (X = -680..-548 -> +2.0 mm clear of rear apron skirt & rear splash guard; -X port face stays at X = -680)
    difference() {
        translate([-L / 2 + 22, 0, 200])
            cube([44, W - 16, 352], center = true);
        translate([-L / 2 + 22, 0, 290])
            cube([50, 382, 262], center = true);
    }
    translate([-614, 0, 290])
        carbon_plenum_housing(box_x = 132, box_y = 380, box_z = 260, port_r = 94);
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
    // Wave 19: Rear side panels start flush at X = -546 (eliminating cantilevered flaps past rear guard and
    // clearing rear corner stanchions at X = -659..-631 while preserving D02 guard_check window X = -479..609)
    for (sy = [-1, 1]) {
        translate([-193, sy * (W / 2 - 22), DECK_Z])
            splash_shield_panel(len_x = 706, wall_h = 600, thick = 10);
        translate([375, sy * (W / 2 - 22), DECK_Z])
            splash_shield_panel(len_x = 430, wall_h = 260, thick = 10);
    }
    // Rear splash guard seated cleanly atop rear apron hood (Z = 269..860) at X = -546..-536 (+2.0 mm ahead of plenum X = -680..-548)
    translate([-541, 0, 564.5])
        cube([10, W - 44, 591], center = true);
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
