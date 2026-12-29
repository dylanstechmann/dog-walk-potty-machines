// D01 Rear Potty-Dock Slat-Mill — 8 Parametric 2D CNC/Laser Plates (mm)
// Status boundary: simulation_only=true, manufacturing_release=false (concept study)
$fn = 24;

plate = "d01_chassis_side_rail_plate";

module rounded_rect(w, h, r = 8) {
    offset(r = r) offset(delta = -r) square([w, h], center = true);
}

module d01_chassis_side_rail_plate() {
    // 1484 x 196 mm, 6 mm 6061-T6 side chassis rail plate (qty 2, 19 loops), drawn about Z = 122 mm
    // Rotary drum bore at X = -460 (Z = 152 -> Y = +30). The belt's rollers run in d01_belt_side_plate instead.
    difference() {
        rounded_rect(1484, 196, 10);
        // M5 pairs for the angles under the deck switches: the potty dock's (3D Z = 169) and the belt's (Z = 101)
        for (at = [[-600, 47], [-322, 47], [-125, -21], [535, -21]], dx = [-6, 6]) {
            translate(at + [dx, 0]) circle(d = 5.5);
        }
        // Rear Ø35 mm 6202-2RS rotary odor-drum bearing bore (3D X = -460, Z = 152 mm)
        translate([-460, 30]) circle(d = 35);
        // Rear twist-bagger & urine-bottle waste drawer service cutout (310 x 84 mm, Z=32..116 matching 3D drawer Z=34..114)
        translate([-460, -48]) rounded_rect(310, 84, 10);
        // 8x M6 3030 stanchion & lower crossbar mounting bores (aligned to 3D +/-720 mm stanchions)
        for (px = [-720, -250, 260, 720], py = [-74, 74]) {
            translate([px, py]) circle(d = 6.5);
        }
    }
}

module d01_belt_side_plate() {
    // 870 x 68 mm, 6 mm 6061-T6 side plate of the sprung belt (qty 2, 13 loops), drawn about X = 205, Z = 180 mm
    // It carries both rollers, the tie-bars under the slats and both hoods. Its lower edge rests on two deck switches.
    difference() {
        union() {
            rounded_rect(816, 68, 4);
            translate([0, 10]) rounded_rect(870, 40, 4);
        }
        for (sx = [-1, 1]) {
            // Ø35 mm unilateral ISO 286 H7 bores for the rollers' 6202-2RS bearings, 772 mm apart (3D X = -181 & 591, Z = 179)
            translate([sx * 386, -1]) circle(d = 35);
            // M6 into the ends of the tie-bars (3D X = -125 & 535, Z = 184)
            translate([sx * 330, 4]) circle(d = 6.5);
            // M5 for the hoods
            for (py = [0, 20]) translate([sx * 421, py]) circle(d = 5.5);
        }
        // M5 for the 8 mm POM-C track on its inner face
        for (px = [-240, -80, 80, 240]) translate([px, 24]) circle(d = 5.5);
    }
}

module d01_dock_tray() {
    // 604 x 376 mm, 3 mm 304 stainless tray that carries the relief grate (qty 1, 7 loops), drawn about X = -432 mm
    // It fills the space around the grate and rests on four deck switches.
    difference() {
        rounded_rect(604, 376, 6);
        // Window under the grate's slots (3D X = -606..-314) and slot for the spray (3D X = -300..-286)
        translate([0, -28]) rounded_rect(500, 292, 10);
        translate([0, 139]) rounded_rect(500, 14, 4);
        // M6 for the grate's four dowels
        for (sx = [-1, 1], py = [-172, 116]) translate([sx * 258, py]) circle(d = 6.2);
    }
}

module d01_rear_sump_funnel_blank() {
    // 560 x 360 mm, 2 mm 304 stainless sloped rear under-dock sump funnel blank (qty 1, 10 loops)
    difference() {
        rounded_rect(560, 360, 8);
        // Ø48 mm quick-disconnect sealed urine bottle drain port
        translate([-80, 0]) circle(d = 48);
        // 8x perimeter M6 chassis mounting bores
        for (px = [-258, -86, 86, 258], py = [-160, 160]) {
            translate([px, py]) circle(d = 6.5);
        }
    }
}

module d01_rear_potty_relief_grate() {
    // 548 x 320 mm, 3 mm 304 stainless stationary rear potty relief grate (qty 1, 11 loops)
    // 6 parallel 484 x 24 mm slots (~0.0695 m^2 open area -> 0.306 m/s inward capture draw at 45 CFM)
    difference() {
        rounded_rect(548, 320, 8);
        for (py = [-105, -63, -21, 21, 63, 105]) {
            translate([0, py]) rounded_rect(484, 24, 6);
        }
        // 4x corner M6 alignment dowel bores
        for (sx = [-1, 1], sy = [-1, 1]) {
            translate([sx * 258, sy * 144]) circle(d = 6.2);
        }
    }
}

module d01_carbon_plenum_baffle() {
    // 320 x 260 mm, 3 mm 5052-H32 rear carbon plenum baffle plate (qty 1, 10 loops)
    difference() {
        rounded_rect(320, 260, 8);
        // Central Ø180 mm 45 CFM radial impeller intake port (matches 3D port_r = 90 mm)
        circle(d = 180);
        // 4x M5 blower flange mounting bores on Ø208 mm BCD
        for (a = [45, 135, 225, 315]) {
            translate([104 * cos(a), 104 * sin(a)]) circle(d = 5.5);
        }
        // 4x corner M6 plenum bulkhead seal bolt bores
        for (sx = [-1, 1], sy = [-1, 1]) {
            translate([sx * 144, sy * 114]) circle(d = 6.5);
        }
    }
}

module d01_tpe_birch_slat_core() {
    // 560 x 38.5 mm, 12 mm marine-sealed Baltic birch core for TPE walking slats (qty 42 full continuous loop, 5 loops)
    // 42.0 mm chain pitch - 38.5 mm slat width = 3.5 mm nominal anti-claw gap (<= 4.0 mm WC)
    difference() {
        rounded_rect(560, 38.5, 4);
        // 4x M5 belt-cleat counterbore mounting holes
        for (px = [-248, -100, 100, 248]) {
            translate([px, 0]) circle(d = 5.4);
        }
    }
}

module d01_rear_splash_guard_panel() {
    // 342 x 600 mm, 6 mm clear polycarbonate removable rear leg-lift splash panel (qty 2, 7 loops)
    // Width 342 mm along rear potty-dock edge (X = -620..-278), height 600 mm vertical splash wall (Y) matching 3D d01_safety_guard
    difference() {
        rounded_rect(342, 600, 12);
        // 4x bottom drip-curb mounting slots along 342 mm horizontal base edge
        for (px = [-120, -40, 40, 120]) {
            translate([px, -276]) rounded_rect(22, 8, 3);
        }
        // 2x rear corner-post quick-release latch bores along 600 mm vertical rear edge
        for (py = [-120, 120]) {
            translate([-145, py]) circle(d = 8.4);
        }
    }
}

if (plate == "d01_chassis_side_rail_plate") d01_chassis_side_rail_plate();
else if (plate == "d01_belt_side_plate") d01_belt_side_plate();
else if (plate == "d01_dock_tray") d01_dock_tray();
else if (plate == "d01_rear_sump_funnel_blank") d01_rear_sump_funnel_blank();
else if (plate == "d01_rear_potty_relief_grate") d01_rear_potty_relief_grate();
else if (plate == "d01_carbon_plenum_baffle") d01_carbon_plenum_baffle();
else if (plate == "d01_tpe_birch_slat_core") d01_tpe_birch_slat_core();
else if (plate == "d01_rear_splash_guard_panel") d01_rear_splash_guard_panel();
else {
    assert(false, str("Unknown D01 DXF plate: ", plate));
}
