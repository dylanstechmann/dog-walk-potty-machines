// D04 Enclosed Carbon-Pod Walk & Relief Booth — 6 Parametric 2D CNC/Laser Plates (mm)
// Status boundary: simulation_only=true, manufacturing_release=false (concept study, Tier B Conditional Home)
$fn = 24;

plate = "d04_base_plinth_side_plate";

module rounded_rect(w, h, r = 8) {
    offset(r = r) offset(delta = -r) square([w, h], center = true);
}

module d04_base_plinth_side_plate() {
    // 1560 x 192 mm, 6 mm 6061-T6 lower base plinth side plate (qty 2, 13 loops)
    // Centered at Z = 122 mm (Z = 26..218): Ø35 mm H7 drum bores at X = -186 & +606 (792 mm centers, Z = 179 -> Y = +57),
    // rear rotary drum bore at X = -430 (Z = 152 -> Y = +30), and 310 x 84 mm drawer bay at X = -430, Y = -48 (Z = 32..116)
    difference() {
        rounded_rect(1560, 192, 10);
        // Twin Ø35 mm unilateral ISO 286 H7 6202-2RS slat-mill drum roller bearing bores (792 mm centers)
        translate([-186, 57]) circle(d = 35);
        translate([606, 57]) circle(d = 35);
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
else if (plate == "d04_acoustic_arch_side_frame") d04_acoustic_arch_side_frame();
else if (plate == "d04_booth_relief_grate") d04_booth_relief_grate();
else if (plate == "d04_rooftop_turret_baffle") d04_rooftop_turret_baffle();
else if (plate == "d04_tpe_birch_slat_core") d04_tpe_birch_slat_core();
else if (plate == "d04_interior_splash_liner") d04_interior_splash_liner();
else {
    assert(false, str("Unknown D04 DXF plate: ", plate));
}
