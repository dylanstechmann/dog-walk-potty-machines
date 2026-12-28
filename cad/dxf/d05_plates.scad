// D05 Zero-Electronics Passive Gravity-Slat Unit — 6 Parametric 2D CNC/Laser Plates (mm)
// Status boundary: simulation_only=true, manufacturing_release=false (concept study)
$fn = 24;

plate = "d05_birch_side_cheek";

module rounded_rect(w, h, r = 8) {
    offset(r = r) offset(delta = -r) square([w, h], center = true);
}

module d05_birch_side_cheek() {
    // Rev B: 1460 x 196 mm, 18 mm marine-sealed Baltic birch side frame cheek (qty 2, 13 loops)
    difference() {
        rounded_rect(1460, 196, 12);
        // Sculptural weight-saving central cutout
        translate([190, -10]) rounded_rect(540, 88, 14);
        // Rev B: Ø42 mm bores accepting flanged steel ISO 286 H7 sleeves for 6202-2RS bearings
        // Reconciled to exact 3D d05_belt() roller centers (X = -176, +596 -> 772 mm spacing; Y = +49 -> Z = 169 mm)
        translate([596, 49]) circle(d = 42);
        translate([-176, 49]) circle(d = 42);
        // Rev B: rear rotary odor trapdoor shaft bore (Ø28 mm at Y = +32 -> Z = 152 mm)
        translate([-440, 32]) circle(d = 28);
        // Crossbar barrel-bolt holes (clean >= 44 mm birch web from rear Ø42 bore)
        for (px = [-690, -240, 240, 690], py = [-68, 68]) {
            translate([px, py]) circle(d = 6.5);
        }
    }
}

module d05_eddy_flywheel_disc() {
    // 190 x 190 mm, 6 mm C110 copper passive magnetic eddy-current brake flywheel
    difference() {
        circle(d = 190);
        // Central Ø20 mm roller shaft bore
        circle(d = 20);
        // 4 hub mounting bolt holes
        for (a = [0, 90, 180, 270]) {
            translate([24 * cos(a), 24 * sin(a)]) circle(d = 5.5);
        }
        // 6 radial convective cooling cutouts (inside magnet sweep radius)
        for (a = [0 : 60 : 300]) {
            rotate([0, 0, a]) translate([52, 0]) rounded_rect(26, 12, 4);
        }
    }
}

module d05_pedal_crank_arm() {
    // 160 x 44 mm, 8 mm 6061-T6 mechanical foot-pedal crank arm
    difference() {
        rounded_rect(160, 44, 14);
        // Rotary trapdoor shaft bore on left end
        translate([-58, 0]) circle(d = 18);
        // Torsion return spring anchor pin hole
        translate([-12, 10]) circle(d = 5.5);
        // Foot-treadle clevis pivot bores on right end
        translate([56, 0]) circle(d = 10);
        translate([34, -8]) circle(d = 6.2);
    }
}

module d05_weight_interlock_latch() {
    // Rev C: 140 x 80 mm, 10 mm CNC POM-C latch cam with r=4 outer corner keeping >= 12 mm hook lip right to Y=-40 (3 loops)
    difference() {
        rounded_rect(140, 80, 4);
        // Hooked locking notch leaves 16 mm reinforced outer neck (X = 54..70 mm) & exits Y = -40 cleanly at 90 deg
        translate([42, -26]) rounded_rect(24, 44, 5);
        // Main pivot bushing bore
        translate([-44, 0]) circle(d = 14);
        // Deck-weight plunger guide slot
        translate([-6, 16]) rounded_rect(44, 12, 5);
    }
}

module d05_grate_support_frame() {
    // 526 x 300 mm, 3 mm 304 stainless rear slotted relief grate
    difference() {
        rounded_rect(526, 300, 6);
        // 6 parallel drainage & waste-drop slots
        for (py = [-105, -63, -21, 21, 63, 105]) {
            translate([0, py]) rounded_rect(470, 24, 6);
        }
        // 4 corner alignment dowel holes
        for (sx = [-1, 1], sy = [-1, 1]) {
            translate([sx * 248, sy * 135]) circle(d = 6.2);
        }
    }
}

module d05_splash_guard_panel() {
    // 348 x 590 mm, 6 mm clear polycarbonate rear leg-lift splash panel matching Wave 19 3D d05_safety_guard (X = -598..-250)
    difference() {
        rounded_rect(348, 590, 14);
        // Bottom drip-curb mounting slots
        for (px = [-115, 0, 115]) {
            translate([px, -270]) rounded_rect(24, 8, 3);
        }
        // Rear corner-bracket fastener holes
        for (py = [-120, 80, 240]) {
            translate([-153, py]) circle(d = 6.5);
        }
    }
}

if (plate == "d05_birch_side_cheek") d05_birch_side_cheek();
else if (plate == "d05_eddy_flywheel_disc") d05_eddy_flywheel_disc();
else if (plate == "d05_pedal_crank_arm") d05_pedal_crank_arm();
else if (plate == "d05_weight_interlock_latch") d05_weight_interlock_latch();
else if (plate == "d05_grate_support_frame") d05_grate_support_frame();
else if (plate == "d05_splash_guard_panel") d05_splash_guard_panel();
else {
    assert(false, str("Unknown D05 DXF plate: ", plate));
}
