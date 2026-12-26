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
    for (sx = [-1, 1], sy = [-1, 1]) {
        foot_pad([sx * (L / 2 - 75), sy * (W / 2 - 40)], 24, 22);
    }
    // Rev B: 18 mm marine-sealed Baltic birch cheeks inset at Y = +/-302 mm so outboard pedal & shroud stay <= 680 mm
    for (sy = [-1, 1]) {
        translate([0, sy * 302, 120])
            difference() {
                cube([L - 20, 18, 196], center = true);
                translate([190, 0, -10])
                    cube([540, 30, 88], center = true);
            }
        translate([712, sy * 298, DECK_Z])
            extrusion_beam_z(900 - DECK_Z - 18, 32);
        translate([-220, sy * 298, DECK_Z])
            extrusion_beam_z(520, 32);
        translate([246, sy * 298, 720])
            cube([964, 30, 28], center = true);
    }
    translate([712, 0, 884])
        cube([32, W - 52, 32], center = true);
    for (px = [-710, -240, 240, 710]) {
        translate([px, 0, 40])
            cube([34, W - 64, 34], center = true);
    }
    // Rev B/C: twin curved under-slat POM-C glide rails (180 mm clear span at Y = +/-90 mm)
    // supported by two transverse tie-bars (Y = +/-272 mm, clearing d05_belt side rails at |Y| = 273..287 mm)
    // strictly between lower return slats (Z <= 134) and upper slats (Z >= 196), plus front riser pedestals at X = 545
    for (px = [-125, 545]) {
        translate([px, 0, 174])
            cube([20, 544, 16], center = true);
    }
    for (sy = [-1, 1]) {
        // Front tie-bar riser pedestals bridging Z = 180..198 mm to seat rising curved rail (Z_bot = 196.6 mm at X = 545)
        translate([545, sy * 90, 189])
            cube([20, 20, 18], center = true);
    }
    for (sy = [-1, 1]) {
        for (i = [0 : 12]) {
            x0 = -130 + i * 52;
            x1 = x0 + 52;
            u0 = (x0 - 210 + 420) / 840;
            u1 = (x1 - 210 + 420) / 840;
            z0 = 188 + 26 * pow(max(0, (u0 - 0.55) / 0.45), 2);
            z1 = 188 + 26 * pow(max(0, (u1 - 0.55) / 0.45), 2);
            hull() {
                translate([x0, sy * 90, z0]) cube([10, 16, 14], center = true);
                translate([x1, sy * 90, z1]) cube([10, 16, 14], center = true);
            }
        }
    }
    // Rev B: stepped front hub (Ø15 -> Ø20), C110 copper eddy flywheel & ventilated mesh guard shroud
    // Centered on exact 3D front roller & DXF Ø42 mm sleeve bore axis (X = 596, Z = 169 mm),
    // clearing front stanchion at (712, -298) by +6.1 mm radially and +2.0 mm axially.
    translate([596, -315, 169])
        rotate([90, 0, 0])
            cylinder(h = 12, d = 32, center = true);
    translate([596, -323, 169])
        rotate([90, 0, 0])
            cylinder(h = 8, r = 95, center = true);
    // Ventilated outer protective flywheel shroud ring + slotted front face (stays inside Y >= -339 mm)
    translate([596, -327, 169])
        rotate([90, 0, 0])
            difference() {
                cylinder(h = 22, r = 102, center = true);
                cylinder(h = 24, r = 97, center = true);
                for (a = [0 : 30 : 330]) {
                    rotate([0, 0, a]) translate([99, 0, 0]) cube([14, 10, 14], center = true);
                }
            }
    translate([596, -337, 169])
        rotate([90, 0, 0])
            difference() {
                cylinder(h = 3, r = 102, center = true);
                for (a = [0 : 45 : 315]) {
                    rotate([0, 0, a]) translate([58, 0, 0]) cube([44, 16, 8], center = true);
                }
            }
    // Wave 19: Rear frame wall with unobstructed 284 x 324 mm charcoal chimney bay cutout
    // exposing the 280 x 320 mm -X exterior chimney face flush at X = -740 for CTP-05 tracer shroud
    difference() {
        translate([-724, 0, 210])
            cube([32, W - 64, 360], center = true);
        translate([-724, 0, 320])
            cube([40, 284, 324], center = true);
    }
    // Stationary slotted rear potty grate (Wave 19: 1:1 with d05_grate_support_frame.dxf: 6x 24x470x3 mm, 42 mm pitch)
    translate([-440, 0, 0])
        potty_relief_grate(
            len_x = 300, wid_y = INNER_W - 14, z_center = DECK_Z - 1.5,
            slot_count = 6, slot_w = 24, slot_span = 470, slot_pitch = 42, thick = 3
        );
    // Wave 19: Above-slat anti-pinch roller apron hoods closing D05's previously open front end and clearing
    // the full moving rigid-slat corner envelope (R_outer = 41.0 mm, R_corner = 45.29 mm) by >= +1.71 mm
    // Rear roller apron hood (roller center X=-176, Z=169; R_corner X=-221.29, Z=214.29; wash_bar X_max=-228)
    translate([-225.0, 0, 175.0])
        cube([3, 590, 70], center = true);
    translate([-225.0, 0, 214.5])
        cube([3, 560, 9], center = true);
    translate([-196.375, 0, 217.5])
        cube([60.25, 560, 3], center = true);
    // Front roller apron hood (roller center X=596, Z=169; R_corner X=641.29; front slat X=586.25, Z_top=228.06)
    translate([650.75, 0, 186.5])
        cube([14.5, 590, 99], center = true);
    translate([622.125, 0, 234.5])
        cube([71.75, 590, 3], center = true);
}

module d05_belt() {
    translate([210, 0, 0])
        slat_mill_deck(len_x = 840, wid_y = INNER_W, z_top = DECK_Z, curve_rise = 26);
}

module d05_potty_gate() {
    // Rev B: rotary odor trapdoor drum at Z = 152 mm + continuous Ø18 mm shaft through cheek + keyed Ø90 mm stop collar + outboard foot treadle
    translate([-440, 0, 0])
        rotary_odor_drum(wid_y = INNER_W - 14, z_center = 152, drum_r = 30);
    // Extended continuous Ø18 mm rotary drive shaft linking drum (Y=-278), Ø90 stop collar (Y=-280), through cheek (Y=-302) to outboard crank (Y=-330)
    translate([-440, -302, 152])
        rotate([90, 0, 0])
            cylinder(h = 64, r = 9, center = true);
    // Keyed Ø90 mm (r = 45 mm) steel stop collar for 14 mm POM-C deck-weight latch engagement (Z = 107..197)
    translate([-440, -280, 152])
        rotate([90, 0, 0])
            cylinder(h = 16, r = 45, center = true);
    // Wave 19: Mechanical foot-pedal crank arm & treadle spaced 11.0 mm outboard of -Y birch cheek (Y = -311)
    // Treadle Y = -346..-322 clears the slim 8.0 mm U-saddle wall of pedal_abuse_load_adapter even when centered
    // while keeping total D05 GLB width at exact 680.0 mm (Y = -346..+334)
    translate([-440, -330, 152]) {
        translate([42, 0, -10])
            cube([88, 8, 18], center = true);
        translate([82, -4, -18])
            cube([36, 24, 14], center = true);
    }
}

module d05_waste_drawer() {
    translate([-440, 0, 0])
        sealed_waste_drawer(len_x = 290, wid_y = INNER_W - 36, height_z = 80, z_bottom = 24);
}

module d05_wash_bar() {
    // Recessed 6 mm rearward (X = -294..-228) to clear rear moving-slat apron skirt (X = -226.5..-223.5) by +1.5 mm;
    // +Y manifold block mounted outboard of birch cheek (Y = 312..334 -> exact 680.0 mm total width, zero frame overlap)
    translate([-261, 0, 0])
        wash_and_airknife_bar(wid_y = INNER_W - 24, z_center = 186);
    translate([-261, 323, 186])
        cube([24, 22, 60], center = true);
}

module d05_odor_fan() {
    // Passive 0 W removable charcoal chimney cartridge (stays stationary in Godot)
    // Wave 19: Flush exterior -X vent face (280 x 320 mm at X = -740) clears rear frame wall cutout & splash guard
    translate([-670, 0, 320])
        carbon_plenum_housing(box_x = 140, box_y = 280, box_z = 320, port_r = 45);
}

module d05_safety_guard() {
    // Wave 19: Side panels seated squarely atop the 18 mm birch cheeks (Z = 218, |Y| = 302 -> curb [292..312],
    // X = -598..-250 clearing mid stanchion [-236..-204] by +14 mm, clearing wash_bar top Z=216 by +2 mm, and
    // leaving unobstructed foot access over the -Y pedal treadle at Y = -346..-322);
    // rear panel at X = -598..-588, Z = 218..808 (+2.0 mm clear of charcoal chimney X = -740..-600, zero cheek overlap)
    for (sy = [-1, 1]) {
        translate([-424, sy * 302, 218])
            splash_shield_panel(len_x = 348, wall_h = 590, thick = 10);
    }
    translate([-593, 0, 218 + 295])
        cube([10, 614, 590], center = true);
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
    color([0.76, 0.56, 0.36]) translate([0, 0, 330 * exploded]) d05_dog_proxy();
    color([0.72, 0.88, 0.96, 0.35]) translate([0, 0, 250 * exploded]) d05_safety_guard();
} else {
    assert(false, str("Unknown part for D05: ", part));
}
