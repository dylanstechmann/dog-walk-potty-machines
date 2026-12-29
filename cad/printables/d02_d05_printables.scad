// Desktop-FDM 3D-Printable Prototype Parts Kit (D01-D05, 20 Single-Body Parts, 4x5 Platter)
// Every part sits flat at Z = 0, is a single connected manifold body, and fits within 250 x 210 x 210 mm.
// Status boundary: simulation_only=true, manufacturing_release=false, hardware_status=unmeasured
use <d01_printables.scad>;
use <d03_printables.scad>;
use <d04_printables.scad>;
$fn = 32;

part = "assembly";

module rounded_box_z0(sx, sy, sz, r = 4) {
    linear_extrude(height = sz)
        offset(r = r) offset(delta = -r)
            square([sx, sy], center = true);
}

// 1. D02 Radial 55 CFM Blower Impeller (Ø176 x 34 mm, PETG-CF)
module d02_radial_impeller_176mm() {
    difference() {
        union() {
            // Solid backing disc (Z = 0..4)
            cylinder(h = 4, d = 176);
            // Central reinforced motor hub (Z = 0..32)
            cylinder(h = 32, d = 46);
            // 6 backward-curved radial blades fused cleanly into disc, hub, and upper shroud
            for (a = [0 : 60 : 300]) {
                rotate([0, 0, a])
                    translate([52, 0, 3])
                        rotate([0, 0, -18])
                            translate([-32, -2.5, 0])
                                cube([64, 5, 29]);
            }
            // Upper shroud intake ring (Z = 30..34) fused onto all 6 blades
            translate([0, 0, 30])
                difference() {
                    cylinder(h = 4, d = 176);
                    translate([0, 0, -1]) cylinder(h = 6, d = 104);
                }
        }
        // Ø8 mm D-shaft bore + M4 set-screw cross-bore
        translate([0, 0, -1]) cylinder(h = 36, d = 8.2);
        translate([0, 0, 18]) rotate([0, 90, 0]) cylinder(h = 30, d = 4.2);
    }
}

// 2. D02 Under-Belt Glide Rail Saddle Clip (160 x 46 x 28 mm, POM-C / PETG-CF)
module d02_underbelt_glide_rail_clip() {
    difference() {
        union() {
            rounded_box_z0(160, 46, 8, 4);
            // Central slide-rail spine (Z = 7..28, Y = -11..+11) supporting 186.7 mm span UHMW wear strip
            translate([0, 0, 7])
                rounded_box_z0(136, 22, 21, 3);
        }
        // Top longitudinal UHMW insert channel (12 mm wide x 6 mm deep, breaking cleanly through Z = 28)
        translate([0, 0, 25])
            cube([142, 12, 8], center = true);
        // 4 flanged M5 mounting bores cleanly outboard of central spine (|Y| = 14.3..19.7 > 11 mm)
        for (sx = [-64, 64], sy = [-17, 17]) {
            translate([sx, sy, -1]) cylinder(h = 12, d = 5.4);
        }
        // Central 45-deg self-supporting teardrop drainage pass-through (zero flat overhang)
        translate([0, 0, 14])
            rotate([90, 0, 0])
                linear_extrude(height = 40, center = true)
                    hull() {
                        circle(d = 9);
                        translate([0, 6.2]) square([0.8, 0.8], center = true);
                    }
    }
}

// 3. D02 Under-Deck Wash & Air-Knife Nozzle Manifold Block (140 x 44 x 36 mm, PETG-CF)
module d02_wash_nozzle_manifold_block() {
    difference() {
        union() {
            rounded_box_z0(140, 44, 24, 5);
            // 3 angled spray nozzle bosses (Z = 22..36)
            for (px = [-42, 0, 42]) {
                translate([px, -8, 22])
                    cylinder(h = 14, d1 = 18, d2 = 13);
            }
            // Rear air-knife slot plenum lip (Z = 22..34)
            translate([0, 12, 22])
                rounded_box_z0(108, 14, 12, 3);
        }
        // Main longitudinal water gallery bore
        translate([0, -8, 12])
            rotate([0, 90, 0])
                cylinder(h = 144, d = 10, center = true);
        // 3 vertical jet nozzle bores into water gallery (start at Z = 11 to avoid coplanar axis degeneracy at Z = 12)
        for (px = [-42, 0, 42]) {
            translate([px, -8, 11]) cylinder(h = 27, d = 5.2);
        }
        // Air-knife slot exit breaking cleanly through Z = 34 top plenum lip
        translate([0, 12, 29])
            cube([92, 4, 14], center = true);
        // 2 end M5 mounting bores
        for (sx = [-60, 60]) {
            translate([sx, 12, -1]) cylinder(h = 28, d = 5.4);
        }
    }
}

// 4. D02 corner foot mount (92 x 64 x 28 mm, PETG-CF). The part keeps its old name, but its recess stays empty: the deck
// switches sit under the belt.
module d02_load_cell_isolation_mount() {
    difference() {
        union() {
            rounded_box_z0(92, 64, 10, 5);
            translate([0, 0, 9])
                rounded_box_z0(62, 46, 19, 4);
        }
        // Recess, once for a load cell
        translate([0, 0, 10])
            rounded_box_z0(48, 32, 20, 3);
        // Side cable-gland exit notch
        translate([28, 0, 18])
            cube([20, 14, 12], center = true);
        // 4 corner M5 chassis mounting holes
        for (sx = [-36, 36], sy = [-22, 22]) {
            translate([sx, sy, -1]) cylinder(h = 14, d = 5.4);
        }
        // 2 inner M4 bores
        for (sx = [-14, 14]) {
            translate([sx, 0, -1]) cylinder(h = 14, d = 4.3);
        }
    }
}

// 5. D05 Rev B/C Reinforced 14 mm POM-C / PETG-CF Deck-Weight Interlock Latch Cam (140 x 80 x 14 mm, r=4 outer corner)
module d05_weight_interlock_latch_14mm() {
    linear_extrude(height = 14)
        difference() {
            offset(r = 4) offset(delta = -4) square([140, 80], center = true);
            // Hooked locking notch leaving 16 mm reinforced outer neck (>= 14 mm spec) for keyed Ø90 mm stop collar
            translate([42, -26])
                offset(r = 5) offset(delta = -5) square([24, 44], center = true);
            // Main Ø14 mm pivot bushing bore
            translate([-44, 0]) circle(d = 14);
            // Deck-weight plunger guide slot
            translate([-6, 16])
                offset(r = 5) offset(delta = -5) square([44, 12], center = true);
        }
}

// 6. D05 Curved Under-Slat Glide Rail Segment (190 x 38 x 32 mm, POM-C / PETG-CF)
module d05_curved_glide_rail_segment() {
    difference() {
        union() {
            rounded_box_z0(190, 38, 8, 4);
            // Symmetric parabolic contoured support rib (Y = -7..+7) matching D05 curved slat deck (180 mm span)
            for (i = [0 : 7]) {
                x0 = -82 + i * 20;
                x1 = x0 + 20;
                z0 = 18 + 14 * pow(i / 8.0, 2);
                z1 = 18 + 14 * pow((i + 1) / 8.0, 2);
                hull() {
                    translate([x0, -7, 7]) cube([8, 14, z0 - 7], center = false);
                    translate([x1, -7, 7]) cube([8, 14, z1 - 7], center = false);
                }
            }
            // Centered spine reinforcement rib (Y = -7..+7)
            translate([-82, -7, 7]) cube([168, 14, 11]);
        }
        // 8 flanged M5 base bores cleanly outboard of central rib (|Y| = 10.8..16.2 > 7 mm)
        for (px = [-78, -26, 26, 78]) {
            translate([px, -13.5, -1]) cylinder(h = 12, d = 5.4);
            translate([px,  13.5, -1]) cylinder(h = 12, d = 5.4);
        }
    }
}

// 7. D05 Eddy-Brake Dual-Halbach Magnet Caliper Carrier (124 x 68 x 46 mm, PETG-CF)
module d05_eddy_caliper_magnet_carrier() {
    difference() {
        union() {
            // Slotted adjustment base (Z = 0..10, X = -62..+62)
            rounded_box_z0(124, 68, 10, 5);
            // Twin vertical U-caliper jaws (X = -32..+32) straddling 6 mm C110 copper flywheel (14 mm channel)
            for (sy = [-16, 16]) {
                translate([0, sy, 9])
                    rounded_box_z0(64, 18, 37, 3);
            }
        }
        // 14 mm central copper-disc air-gap pass-through channel (open top, Z = 10..48)
        translate([0, 0, 29])
            cube([70, 14, 38], center = true);
        // Twin opposing open-top vertical drop-in neodymium magnet pockets (Z = 14..48, zero flat roof overhang)
        for (sy = [-9.5, 9.5]) {
            translate([0, sy, 31])
                cube([26, 7, 36], center = true);
        }
        // Lateral 45-deg teardrop M4 magnet-retention clamp screw bores through outer jaw walls (zero flat overhang)
        translate([0, 0, 26])
            rotate([90, 0, 0])
                linear_extrude(height = 60, center = true)
                    hull() {
                        circle(d = 4.2);
                        translate([0, 3.0]) square([0.6, 0.6], center = true);
                    }
        // 2 base radial adjustment slots cleanly outboard of caliper jaws (|X| = 42..54 > 32 mm)
        for (sx = [-48, 48]) {
            translate([sx, 0, -1])
                linear_extrude(height = 14)
                    offset(r = 3) offset(delta = -3) square([12, 36], center = true);
        }
    }
}

// 8. D05 Tool-Free Passive 0.9 kg Charcoal Chimney Cassette (128 x 192 x 134 mm, PETG-CF, zero overhangs)
module d05_charcoal_chimney_cartridge() {
    difference() {
        union() {
            // Perimeter gasket flange seated flat at Z = 0..8 (128 x 188 mm so corner M5 bores clear walls)
            rounded_box_z0(128, 188, 8, 6);
            // Main charcoal cassette walls (Z = 6..126)
            translate([0, 0, 6])
                rounded_box_z0(108, 168, 120, 5);
            // Twin 45-deg self-supporting flared top finger-grip tabs anchored inside Y=77..84 wall (zero overhang)
            for (sy = [-1, 1]) {
                hull() {
                    translate([0, sy * 80.5, 114]) cube([64, 7, 2], center = true);
                    translate([0, sy * 91, 126]) cube([64, 10, 8], center = true);
                }
                translate([0, sy * 91, 130]) cube([64, 10, 8], center = true);
            }
        }
        // Hollow interior media chamber (5 mm X walls, 7 mm Y walls)
        translate([0, 0, 8])
            rounded_box_z0(98, 154, 128, 4);
        // Vertical passive airflow louver slots with true sharp 45-deg teardrop crowns (zero flat ceilings)
        for (py = [-52, -26, 0, 26, 52]) {
            hull() {
                translate([0, py, 22]) cube([122, 10, 4], center = true);
                translate([0, py, 94]) cube([122, 10, 4], center = true);
                translate([0, py, 101]) cube([122, 0.1, 0.1], center = true);
            }
        }
        // 4 corner flange alignment bores cleanly outboard of 108 x 168 mm cassette walls (|X| > 54, |Y| > 84)
        for (sx = [-58, 58], sy = [-88, 88]) {
            translate([sx, sy, -1]) cylinder(h = 12, d = 5.4);
        }
    }
}

module printables_assembly_kit() {
    // 4x5 arranged studio build-plate preview for D01-D05 (all Z = 0, 225 mm pitch, >= 25 mm XY gaps)
    d01_printables_kit();

    color([0.16, 0.62, 0.86]) translate([-337.5, -225, 0]) d02_radial_impeller_176mm();
    color([0.24, 0.68, 0.92]) translate([-112.5, -225, 0]) d02_underbelt_glide_rail_clip();
    color([0.20, 0.54, 0.78]) translate([ 112.5, -225, 0]) d02_wash_nozzle_manifold_block();
    color([0.36, 0.44, 0.54]) translate([ 337.5, -225, 0]) d02_load_cell_isolation_mount();

    d03_printables_kit();
    d04_printables_kit();

    color([0.88, 0.54, 0.18]) translate([-337.5,  450, 0]) d05_weight_interlock_latch_14mm();
    color([0.78, 0.62, 0.36]) translate([-112.5,  450, 0]) d05_curved_glide_rail_segment();
    color([0.62, 0.44, 0.78]) translate([ 112.5,  450, 0]) d05_eddy_caliper_magnet_carrier();
    color([0.46, 0.52, 0.58]) translate([ 337.5,  450, 0]) d05_charcoal_chimney_cartridge();
}

if (part == "d02_radial_impeller_176mm") d02_radial_impeller_176mm();
else if (part == "d02_underbelt_glide_rail_clip") d02_underbelt_glide_rail_clip();
else if (part == "d02_wash_nozzle_manifold_block") d02_wash_nozzle_manifold_block();
else if (part == "d02_load_cell_isolation_mount") d02_load_cell_isolation_mount();
else if (part == "d05_weight_interlock_latch_14mm") d05_weight_interlock_latch_14mm();
else if (part == "d05_curved_glide_rail_segment") d05_curved_glide_rail_segment();
else if (part == "d05_eddy_caliper_magnet_carrier") d05_eddy_caliper_magnet_carrier();
else if (part == "d05_charcoal_chimney_cartridge") d05_charcoal_chimney_cartridge();
else if (part == "assembly") printables_assembly_kit();
else {
    assert(false, str("Unknown printable STL part: ", part));
}
