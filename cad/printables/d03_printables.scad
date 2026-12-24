// D03 Wall-Mount Fold-Away Apartment Station — 4 Desktop-FDM 3D-Printable Prototype Parts (mm)
// All 4 parts fit strictly within a 250 x 210 x 210 mm desktop FDM build volume,
// sit flat at Z = 0.0 mm, compile as single connected manifold solids with 0 degenerate triangles,
// and keep < 30 mm^2 flat mid-air overhang on all support-free parts.
// Status boundary: simulation_only=true, manufacturing_release=false, hardware_status="unmeasured"
$fn = 32;

part = "assembly";

module rounded_box_2d(w, h, r = 4) {
    offset(r = r) offset(delta = -r) square([w, h], center = true);
}

module teardrop_bore_x(r, len_x) {
    // Self-supporting 45-deg FDM horizontal channel along X (zero flat mid-air roof)
    rotate([0, 90, 0])
        linear_extrude(height = len_x, center = true)
            hull() {
                circle(r = r);
                translate([-r * 1.42, 0]) polygon([[0, 0], [r * 0.72, -r * 0.72], [r * 0.72, r * 0.72]]);
            }
}

module d03_40cfm_radial_impeller_190mm() {
    // 190 x 190 x 32 mm PETG-CF 6-blade backward-curved radial blower rotor for D03 upper carbon tower
    difference() {
        union() {
            // Backplate disc (Z = 0..4)
            cylinder(h = 4, d = 190);
            // Reinforced hub boss (Z = 0..26)
            cylinder(h = 26, d = 44);
            // 6 swept backward-curved radial blades cleanly embedded in base & shroud (Z = 3..28)
            for (i = [0 : 5]) {
                rotate([0, 0, i * 60])
                    translate([20, 0, 3])
                        rotate([0, 0, -24])
                            linear_extrude(height = 25)
                                offset(r = 1.5) offset(delta = -1.5)
                                    polygon([[0, -2.5], [70, -6.5], [72, 1.5], [4, 4.0]]);
            }
            // Upper shroud intake ring (Z = 26..32, use light build-plate tree supports under ring)
            translate([0, 0, 26])
                difference() {
                    cylinder(h = 6, d = 190);
                    translate([0, 0, -1]) cylinder(h = 8, d = 114);
                }
        }
        // Central Ø8.2 mm motor shaft bore
        translate([0, 0, -1]) cylinder(h = 34, d = 8.2);
        // 4x M4 hub fastener bores on Ø28 mm BCD
        for (a = [0, 90, 180, 270]) {
            translate([14 * cos(a), 14 * sin(a), -1]) cylinder(h = 34, d = 4.4);
        }
    }
}

module d03_stow_interlock_cam_bracket() {
    // 96 x 64 x 28 mm PETG-CF positive-opening STOW1 hinge interlock cam bracket (zero supports)
    difference() {
        union() {
            // Flat build-plate base flange (Z = 0..8)
            linear_extrude(height = 8) rounded_box_2d(96, 64, 6);
            // Twin upright guide ribs seated directly on base (Z = 6..28, zero overhang)
            for (sy = [-1, 1]) {
                translate([0, sy * 15, 6])
                    linear_extrude(height = 22) rounded_box_2d(58, 12, 3);
            }
            // Progressive self-supporting positive-opening cam ramp (Z = 6..24, < 45 deg slope)
            hull() {
                translate([14, 0, 6]) linear_extrude(height = 18) rounded_box_2d(22, 18, 3);
                translate([34, 0, 6]) linear_extrude(height = 4) rounded_box_2d(20, 18, 3);
            }
        }
        // 4x M5 vertical chassis mounting bores
        for (sx = [-1, 1], sy = [-1, 1]) {
            translate([sx * 38, sy * 22, -1]) cylinder(h = 12, d = 5.4);
        }
        // 2x M3 vertical NC switch mounting bores
        for (sy = [-1, 1]) {
            translate([-12, sy * 15, -1]) cylinder(h = 32, d = 3.4);
        }
    }
}

module d03_compact_mist_nozzle_block() {
    // 120 x 40 x 32 mm PETG-CF compact mist-rinse & wipe-pad nozzle manifold (zero supports)
    difference() {
        union() {
            // Base mounting flange (Z = 0..9)
            linear_extrude(height = 9) rounded_box_2d(120, 40, 5);
            // Upper manifold plenum tapering smoothly with 45-deg self-supporting chamfers (Z = 8..32)
            hull() {
                translate([0, 0, 8]) linear_extrude(height = 16) rounded_box_2d(92, 30, 4);
                translate([0, 0, 24]) linear_extrude(height = 8) rounded_box_2d(84, 22, 4);
            }
        }
        // 4x M5 vertical mounting bores in outboard flange ears
        for (sx = [-1, 1], sy = [-1, 1]) {
            translate([sx * 51, sy * 12, -1]) cylinder(h = 14, d = 5.4);
        }
        // Internal 45-deg teardrop feed gallery along X (Z = 15 mm, zero flat overhang)
        translate([0, 0, 15]) teardrop_bore_x(r = 5.0, len_x = 96);
        // 5x vertical mist-spray nozzle ports cleanly exiting top face (Z = 14..34)
        for (px = [-32, -16, 0, 16, 32]) {
            translate([px, 0, 14]) cylinder(h = 20, d = 3.2);
        }
    }
}

module d03_fold_latch_detent_housing() {
    // 88 x 56 x 34 mm POM-C / PETG-CF positive mechanical floor-latch detent guide (zero supports)
    difference() {
        union() {
            // Flat base flange (Z = 0..8)
            linear_extrude(height = 8) rounded_box_2d(88, 56, 6);
            // Central striker housing tower seated on base (Z = 6..34)
            translate([0, 0, 6]) linear_extrude(height = 28) rounded_box_2d(48, 36, 5);
        }
        // 4x M6 vertical floor/rail mounting bores
        for (sx = [-1, 1], sy = [-1, 1]) {
            translate([sx * 34, sy * 18, -1]) cylinder(h = 12, d = 6.4);
        }
        // Open-top self-centering tapered latch throat (widens upward -> zero overhang)
        hull() {
            translate([0, 0, 12]) linear_extrude(height = 1) rounded_box_2d(14, 42, 2);
            translate([0, 0, 35]) linear_extrude(height = 1) rounded_box_2d(24, 42, 2);
        }
        // Vertical spring-detent bore cleanly into base pocket
        translate([0, 0, 4]) cylinder(h = 32, d = 10.4);
    }
}

module d03_printables_kit() {
    color([0.16, 0.78, 0.56]) translate([-337.5, 0, 0]) d03_40cfm_radial_impeller_190mm();
    color([0.22, 0.72, 0.44]) translate([-112.5, 0, 0]) d03_stow_interlock_cam_bracket();
    color([0.18, 0.66, 0.62]) translate([ 112.5, 0, 0]) d03_compact_mist_nozzle_block();
    color([0.34, 0.74, 0.50]) translate([ 337.5, 0, 0]) d03_fold_latch_detent_housing();
}

if (part == "d03_40cfm_radial_impeller_190mm") d03_40cfm_radial_impeller_190mm();
else if (part == "d03_stow_interlock_cam_bracket") d03_stow_interlock_cam_bracket();
else if (part == "d03_compact_mist_nozzle_block") d03_compact_mist_nozzle_block();
else if (part == "d03_fold_latch_detent_housing") d03_fold_latch_detent_housing();
else if (part == "assembly") d03_printables_kit();
else {
    assert(false, str("Unknown D03 printable STL part: ", part));
}
