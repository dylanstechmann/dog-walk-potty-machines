// Desktop-FDM 3D-Printable Prototype Parts Kit (D02 & D05, 8 Single-Body Parts)
// Every part sits flat at Z = 0, is a single connected manifold body, and fits within 250 x 210 x 210 mm.
// Status boundary: simulation_only=true, manufacturing_release=false, hardware_status=unmeasured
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

// 2. D02 Under-Belt Glide Rail Saddle Clip (160 x 36 x 28 mm, POM-C / PETG-CF)
module d02_underbelt_glide_rail_clip() {
    difference() {
        union() {
            rounded_box_z0(160, 36, 8, 4);
            // Central slide-rail spine (Z = 7..28) supporting 186.7 mm span UHMW wear strip
            translate([0, 0, 7])
                rounded_box_z0(136, 22, 21, 3);
        }
        // Top longitudinal UHMW insert channel (12 mm wide x 6 mm deep, breaking cleanly through Z = 28)
        translate([0, 0, 25])
            cube([142, 12, 8], center = true);
        // 4 flanged M5 mounting bores
        for (sx = [-64, 64], sy = [-10, 10]) {
            translate([sx, sy, -1]) cylinder(h = 12, d = 5.4);
        }
        // Central drainage lightening pass-through
        translate([0, 0, 14])
            rotate([90, 0, 0])
                cylinder(h = 40, d = 10, center = true);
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
        // 3 vertical jet nozzle bores into water gallery
        for (px = [-42, 0, 42]) {
            translate([px, -8, 12]) cylinder(h = 26, d = 5.2);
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

// 4. D02 Load-Cell & OCC1 Interlock Switch Isolation Mount (92 x 64 x 28 mm, PETG-CF)
module d02_load_cell_isolation_mount() {
    difference() {
        union() {
            rounded_box_z0(92, 64, 10, 5);
            translate([0, 0, 9])
                rounded_box_z0(62, 46, 19, 4);
        }
        // Inner waterproof sensor recess
        translate([0, 0, 10])
            rounded_box_z0(48, 32, 20, 3);
        // Side cable-gland exit notch
        translate([28, 0, 18])
            cube([20, 14, 12], center = true);
        // 4 corner M5 chassis mounting holes
        for (sx = [-36, 36], sy = [-22, 22]) {
            translate([sx, sy, -1]) cylinder(h = 14, d = 5.4);
        }
        // 2 inner M4 load-cell anchor bores
        for (sx = [-14, 14]) {
            translate([sx, 0, -1]) cylinder(h = 14, d = 4.3);
        }
    }
}

// 5. D05 Rev B Reinforced 14 mm POM-C / PETG-CF Deck-Weight Interlock Latch Cam (140 x 80 x 14 mm)
module d05_weight_interlock_latch_14mm() {
    linear_extrude(height = 14)
        difference() {
            offset(r = 10) offset(delta = -10) square([140, 80], center = true);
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

// 6. D05 Curved Under-Slat Glide Rail Segment (190 x 34 x 32 mm, POM-C / PETG-CF)
module d05_curved_glide_rail_segment() {
    difference() {
        union() {
            rounded_box_z0(190, 34, 8, 4);
            // Parabolic contoured support rib matching D05 curved slat deck (180 mm clear span)
            for (i = [0 : 7]) {
                x0 = -82 + i * 20;
                x1 = x0 + 20;
                z0 = 18 + 14 * pow(i / 8.0, 2);
                z1 = 18 + 14 * pow((i + 1) / 8.0, 2);
                hull() {
                    translate([x0, 0, 7]) cube([8, 18, z0 - 7], center = false);
                    translate([x1, 0, 7]) cube([8, 18, z1 - 7], center = false);
                }
            }
            // Centered spine reinforcement rib
            translate([-82, -9, 7]) cube([168, 18, 11]);
        }
        // Center alignment weight-saving slots & 4 M5 base bores
        for (px = [-78, -26, 26, 78]) {
            translate([px, -11, -1]) cylinder(h = 12, d = 5.4);
            translate([px,  11, -1]) cylinder(h = 12, d = 5.4);
        }
    }
}

// 7. D05 Eddy-Brake Dual-Halbach Magnet Caliper Carrier (112 x 68 x 46 mm, PETG-CF)
module d05_eddy_caliper_magnet_carrier() {
    difference() {
        union() {
            // Slotted adjustment base (Z = 0..10)
            rounded_box_z0(112, 68, 10, 5);
            // Twin vertical U-caliper jaws straddling 6 mm C110 copper flywheel (14 mm air-gap channel)
            for (sy = [-16, 16]) {
                translate([0, sy, 9])
                    rounded_box_z0(64, 18, 37, 3);
            }
            // Top bridge linking both jaws cleanly into one rigid single-body U-yoke (Z = 38..46)
            translate([0, 0, 38])
                rounded_box_z0(64, 50, 8, 3);
        }
        // 14 mm central copper-disc air-gap pass-through channel (Z = 10..38)
        translate([0, 0, 24])
            cube([70, 14, 28], center = true);
        // Twin opposing 25 x 12 x 6 mm neodymium magnet pockets opening into central disc channel
        for (sy = [-9.5, 9.5]) {
            translate([0, sy, 24])
                cube([26, 7, 14], center = true);
        }
        // Top M8 adjustment thumb-screw bore
        translate([0, 0, 36]) cylinder(h = 14, d = 8.4);
        // 2 base radial adjustment slots
        for (sx = [-38, 38]) {
            translate([sx, 0, -1])
                linear_extrude(height = 14)
                    offset(r = 3) offset(delta = -3) square([16, 36], center = true);
        }
    }
}

// 8. D05 Tool-Free Passive 0.9 kg Charcoal Chimney Cassette (120 x 180 x 140 mm, PETG-CF)
module d05_charcoal_chimney_cartridge() {
    difference() {
        union() {
            // Perimeter gasket flange seated flat at Z = 0..8
            rounded_box_z0(120, 180, 8, 6);
            // Main charcoal cassette walls (Z = 6..126, 7 mm perimeter rim at Y = +/-77..+/-84)
            translate([0, 0, 6])
                rounded_box_z0(108, 168, 120, 5);
            // Integrated top pull-handle arch anchored cleanly onto the solid Y = +/-80.5 rim walls (Z = 122..140)
            for (sy = [-80.5, 80.5]) {
                translate([0, sy, 122])
                    rounded_box_z0(24, 7, 18, 2);
            }
            translate([0, 0, 132])
                rounded_box_z0(24, 168, 8, 3);
        }
        // Hollow interior media chamber (5 mm X walls, 7 mm Y walls: stays strictly inside Y = +/-77)
        translate([0, 0, 8])
            rounded_box_z0(98, 154, 122, 4);
        // Passive louvered airflow slots on front & rear faces (retains 4 mm charcoal pellets via mesh screen)
        for (pz = [24, 48, 72, 96]) {
            translate([0, 0, pz])
                cube([122, 124, 10], center = true);
        }
        // 4 corner flange alignment bores
        for (sx = [-52, 52], sy = [-82, 82]) {
            translate([sx, sy, -1]) cylinder(h = 12, d = 5.4);
        }
    }
}

module printables_assembly_kit() {
    // 2x4 arranged studio build-plate preview (all Z = 0, zero overlap)
    color([0.16, 0.62, 0.86]) translate([-260, -135, 0]) d02_radial_impeller_176mm();
    color([0.24, 0.72, 0.56]) translate([ -40, -135, 0]) d02_underbelt_glide_rail_clip();
    color([0.20, 0.54, 0.78]) translate([ 145, -135, 0]) d02_wash_nozzle_manifold_block();
    color([0.36, 0.44, 0.54]) translate([ 295, -135, 0]) d02_load_cell_isolation_mount();

    color([0.88, 0.54, 0.18]) translate([-245,  135, 0]) d05_weight_interlock_latch_14mm();
    color([0.78, 0.62, 0.36]) translate([ -45,  135, 0]) d05_curved_glide_rail_segment();
    color([0.62, 0.44, 0.78]) translate([ 135,  135, 0]) d05_eddy_caliper_magnet_carrier();
    color([0.46, 0.52, 0.58]) translate([ 290,  135, 0]) d05_charcoal_chimney_cartridge();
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
