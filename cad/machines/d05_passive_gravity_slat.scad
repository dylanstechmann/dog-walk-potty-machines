// D05 — Zero-Electronics Passive Gravity-Slat Unit (Track 2 / Tier A, 0 W)
// Deployed footprint target: 1480 x 680 x 900 mm | Floor at Z = 0 | 0 motors, 0 W
use <../lib/common.scad>;
use <../lib/dog_envelope.scad>;
use <../lib/subsystems.scad>;

part = "assembly";
dog_size = "medium";
exploded = 0;

L = 1480;
W = 680;
DECK_Z = 210;
INNER_W = 540;

module d05_frame() {
    // 4 rubber leveling feet touching Z = 0
    for (sx = [-1, 1], sy = [-1, 1]) {
        foot_pad([sx * (L / 2 - 75), sy * (W / 2 - 40)], 24, 22);
    }
    // Warm birch-plywood sculptural side walls with weight-saving cutouts (X = -740..+740)
    for (sy = [-1, 1]) {
        translate([0, sy * (W / 2 - 24), 120])
            difference() {
                cube([L - 20, 38, 196], center = true);
                translate([190, 0, -10])
                    cube([540, 60, 88], center = true);
            }
        // Timber upright guide posts + curved front hand-rail bar (up to Z = 900 mm)
        translate([660, sy * (W / 2 - 24), DECK_Z])
            extrusion_beam_z(900 - DECK_Z - 18, 32);
        translate([-220, sy * (W / 2 - 24), DECK_Z])
            extrusion_beam_z(520, 32);
        translate([220, sy * (W / 2 - 24), 720])
            cube([910, 30, 28], center = true);
    }
    // Front top timber crossbar at exact Z = 900 mm
    translate([660, 0, 884])
        cube([32, W - 20, 32], center = true);
    // Floor crossbars
    for (px = [-710, -210, 240, 710]) {
        translate([px, 0, 40])
            cube([34, W - 36, 34], center = true);
    }
    // Passive magnetic/eddy-current copper resistance flywheel disc on front right axle
    translate([580, -W / 2 + 12, 165])
        rotate([90, 0, 0])
            cylinder(h = 18, r = 95, center = true);
    // Rear timber backboard enclosing passive charcoal chimney (X = -724)
    translate([-724, 0, 210])
        cube([32, W - 36, 360], center = true);
}

module d05_belt() {
    translate([180, 0, 0])
        slat_mill_deck(len_x = 880, wid_y = INNER_W, z_top = DECK_Z, curve_rise = 28);
}

module d05_potty_gate() {
    // Airtight rotary trapdoor + visible mechanical foot-pedal crank linkage on -Y side!
    translate([-420, 0, 0])
        rotary_odor_gate(len_x = 320, wid_y = INNER_W - 14, z_center = 145, grate_z_offset = 58);
    // Foot-pedal arm + treadle pad cleanly tucked inside Y = -340 footprint
    translate([-420, -W / 2 + 22, 145]) {
        rotate([0, 32, 0])
            translate([75, 0, 0])
                cube([160, 16, 18], center = true);
        translate([138, 0, -82])
            cube([96, 38, 16], center = true);
    }
}

module d05_waste_drawer() {
    translate([-420, 0, 0])
        sealed_waste_drawer(len_x = 310, wid_y = INNER_W - 36, height_z = 104, z_bottom = 24);
}

module d05_wash_bar() {
    // Manual pull-handle squeegee & rinse wiper cassette (0 W)
    translate([-420, 0, 0])
        wash_and_airknife_bar(wid_y = INNER_W - 24, z_center = 190);
    // Manual ergonomic T-pull handle extending to +Y edge
    translate([-420, W / 2 - 22, 190])
        cube([24, 42, 68], center = true);
}

module d05_odor_fan() {
    // Passive zero-electronics charcoal vent chimney (no powered impeller!)
    translate([-640, 0, 320])
        carbon_plenum_blower(box_x = 120, box_y = 280, box_z = 340, include_impeller = false);
}

module d05_safety_guard() {
    // 590 mm splash shields around rear relief deck
    for (sy = [-1, 1]) {
        translate([-420, sy * (W / 2 - 22), DECK_Z])
            splash_shield_panel(len_x = 450, wall_h = 590, thick = 10);
    }
    translate([-645, 0, DECK_Z + 295])
        cube([10, W - 44, 590], center = true);
}

module d05_dog_proxy() {
    translate([180, 0, DECK_Z])
        dog_proxy_model(dog_size);
}

if (part == "frame") d05_frame();
else if (part == "belt") d05_belt();
else if (part == "potty_gate") d05_potty_gate();
else if (part == "waste_drawer") d05_waste_drawer();
else if (part == "wash_bar") d05_wash_bar();
else if (part == "odor_fan") d05_odor_fan();
else if (part == "safety_guard") d05_safety_guard();
else if (part == "dog_proxy") d05_dog_proxy();
else if (part == "assembly") {
    color([0.72, 0.58, 0.40]) d05_frame();
    color([0.14, 0.16, 0.18]) translate([0, 0, 150 * exploded]) d05_belt();
    color([0.64, 0.70, 0.75]) translate([-140 * exploded, 0, 70 * exploded]) d05_potty_gate();
    color([0.22, 0.56, 0.52]) translate([0, -320 * exploded, 0]) d05_waste_drawer();
    color([0.16, 0.62, 0.86]) translate([0, 220 * exploded, 0]) d05_wash_bar();
    color([0.88, 0.52, 0.18]) translate([-180 * exploded, 0, 160 * exploded]) d05_odor_fan();
    color([0.72, 0.88, 0.96, 0.45]) translate([0, 0, 250 * exploded]) d05_safety_guard();
    color([0.76, 0.56, 0.36]) translate([0, 0, 330 * exploded]) d05_dog_proxy();
}
