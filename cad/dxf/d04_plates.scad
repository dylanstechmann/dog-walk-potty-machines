// D04 Enclosed Carbon-Pod Walk & Relief Booth — 8 Parametric 2D CNC/Laser Plates (mm)
// Status boundary: simulation_only=true, manufacturing_release=false (concept study, Tier B Conditional Home)
$fn = 24;

plate = "d04_base_plinth_side_plate";

module rounded_rect(w, h, r = 8) {
    offset(r = r) offset(delta = -r) square([w, h], center = true);
}

module d04_base_plinth_side_plate() {
    // 1560 x 192 mm, 6 mm 6061-T6 lower base plinth side plate (qty 2, 19 loops)
    // Centered at Z = 122 mm (Z = 26..218): rear rotary drum bore at X = -430 (Z = 152 -> Y = +30), and 310 x 84 mm drawer
    // bay at X = -430, Y = -48 (Z = 32..116). The belt's rollers run in d04_belt_side_plate instead.
    difference() {
        rounded_rect(1560, 192, 10);
        // M5 pairs for the angles under the deck switches: the potty dock's (3D Z = 169) and the belt's (Z = 101)
        for (at = [[-668, 47], [-322, 47], [-125, -21], [545, -21]], dx = [-6, 6]) {
            translate(at + [dx, 0]) circle(d = 5.5);
        }
        // Rear Ø35 mm 6202-2RS rotary odor-drum bearing bore (3D X = -430, Z = 152 mm)
        translate([-430, 30]) circle(d = 35);
        // Rear sealed waste cassette & graywater tank drawer cutout (310 x 84 mm, Z = 32..116 matching 3D drawer Z = 34..114)
        translate([-430, -48]) rounded_rect(310, 84, 10);
        // 8x M6 plinth crossbar & caster-frame mounting bores
        for (px = [-730, -240, 260, 730], py = [-74, 74]) {
            translate([px, py]) circle(d = 6.5);
        }
    }
}

module d04_belt_side_plate() {
    // 892 x 68 mm, 6 mm 6061-T6 side plate of the sprung belt (qty 2, 13 loops), drawn about X = 210, Z = 180 mm
    // It carries both rollers, the tie-bars under the slats and both hoods. Its lower edge rests on two deck switches.
    difference() {
        union() {
            rounded_rect(836, 68, 4);
            translate([0, 10]) rounded_rect(892, 40, 4);
        }
        for (sx = [-1, 1]) {
            // Ø35 mm unilateral ISO 286 H7 bores for the rollers' 6202-2RS bearings, 792 mm apart (3D X = -186 & 606, Z = 179)
            translate([sx * 396, -1]) circle(d = 35);
            // M6 into the ends of the tie-bars (3D X = -125 & 545, Z = 184)
            translate([sx * 335, 4]) circle(d = 6.5);
            // M5 for the hoods
            for (py = [0, 20]) translate([sx * 432, py]) circle(d = 5.5);
        }
        // M5 for the 8 mm POM-C track on its inner face
        for (px = [-240, -80, 80, 240]) translate([px, 24]) circle(d = 5.5);
    }
}

module d04_dock_tray() {
    // 612 x 449 mm, 3 mm 304 stainless tray that carries the relief grate (qty 1, 7 loops), drawn about X = -463.5 mm
    // It fills the plinth from the rear wall to the belt and rests on four deck switches.
    difference() {
        rounded_rect(612, 449, 6);
        // Window under the grate's slots (3D X = -576..-284) and slot for the spray (3D X = -270..-258)
        translate([0, 33.5]) rounded_rect(518, 292, 10);
        translate([0, 199.5]) rounded_rect(518, 12, 4);
        // M6 for the grate's four dowels
        for (sx = [-1, 1], py = [-110.5, 177.5]) translate([sx * 267, py]) circle(d = 6.2);
    }
}

module d04_acoustic_arch_side_frame() {
    // 1540 x 960 mm, 6 mm 5052-H32 semi-enclosed acoustic arch shell side panel (qty 2, 10 loops)
    // Includes 820 x 580 mm panoramic side viewing window cutout matching 3D d04_frame
    difference() {
        rounded_rect(1540, 960, 14);
        // Large panoramic side viewing window opening (820 x 580 mm)
        translate([120, 20]) rounded_rect(820, 580, 18);
        // 8x perimeter M6 arch-rib & washable acoustic liner flange bores
        for (px = [-730, -240, 240, 730], py = [-448, 448]) {
            translate([px, py]) circle(d = 6.5);
        }
    }
}

module d04_booth_relief_grate() {
    // 566 x 320 mm, 3 mm 304 stainless self-rinsing rear booth relief grate (qty 1, 11 loops)
    // 6 parallel 502 x 24 mm slots (~0.0721 m^2 open area -> 0.524 m/s inward capture velocity at 80 CFM)
    difference() {
        rounded_rect(566, 320, 8);
        for (py = [-105, -63, -21, 21, 63, 105]) {
            translate([0, py]) rounded_rect(502, 24, 6);
        }
        // 4x corner M6 alignment dowel bores
        for (sx = [-1, 1], sy = [-1, 1]) {
            translate([sx * 267, sy * 144]) circle(d = 6.2);
        }
    }
}

module d04_rooftop_turret_baffle() {
    // 400 x 340 mm, 3 mm 5052-H32 rooftop dual-stage HEPA + 2.5 kg carbon turret bulkhead baffle (qty 1, 10 loops)
    difference() {
        rounded_rect(400, 340, 8);
        // Central Ø224 mm 80 CFM radial impeller intake port (matches 3D port_r = 112 mm)
        circle(d = 224);
        // 4x M5 blower flange mounting bores on Ø252 mm BCD
        for (a = [45, 135, 225, 315]) {
            translate([126 * cos(a), 126 * sin(a)]) circle(d = 5.5);
        }
        // 4x corner M6 turret bulkhead gasket bolt bores
        for (sx = [-1, 1], sy = [-1, 1]) {
            translate([sx * 184, sy * 154]) circle(d = 6.5);
        }
    }
}

module d04_tpe_birch_slat_core() {
    // 580 x 38.5 mm, 12 mm marine-sealed Baltic birch core for booth walking slats (qty 44 full continuous loop, 5 loops)
    // 42.0 mm chain pitch - 38.5 mm slat width = 3.5 mm nominal anti-claw gap (<= 4.0 mm WC)
    difference() {
        rounded_rect(580, 38.5, 4);
        // 4x M5 belt-cleat counterbore mounting holes
        for (px = [-256, -104, 104, 256]) {
            translate([px, 0]) circle(d = 5.4);
        }
    }
}

module d04_interior_splash_liner() {
    // 440 x 760 mm, 6 mm clear polycarbonate washable interior rear leg-lift splash panel (qty 2, 7 loops)
    // Width 440 mm along rear potty zone (X), height 760 mm vertical splash wall (Y) matching 3D d04_safety_guard
    difference() {
        rounded_rect(440, 760, 12);
        // 4x bottom drip-curb mounting slots along 440 mm horizontal base edge
        for (px = [-156, -52, 52, 156]) {
            translate([px, -356]) rounded_rect(22, 8, 3);
        }
        // 2x rear quick-release latch bores along 760 mm vertical edge
        for (py = [-160, 160]) {
            translate([-194, py]) circle(d = 8.4);
        }
    }
}

if (plate == "d04_base_plinth_side_plate") d04_base_plinth_side_plate();
else if (plate == "d04_belt_side_plate") d04_belt_side_plate();
else if (plate == "d04_dock_tray") d04_dock_tray();
else if (plate == "d04_acoustic_arch_side_frame") d04_acoustic_arch_side_frame();
else if (plate == "d04_booth_relief_grate") d04_booth_relief_grate();
else if (plate == "d04_rooftop_turret_baffle") d04_rooftop_turret_baffle();
else if (plate == "d04_tpe_birch_slat_core") d04_tpe_birch_slat_core();
else if (plate == "d04_interior_splash_liner") d04_interior_splash_liner();
else {
    assert(false, str("Unknown D04 DXF plate: ", plate));
}
