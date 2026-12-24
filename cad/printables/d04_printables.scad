// D04 Enclosed Carbon-Pod Booth — 4 Desktop-FDM 3D-Printable Prototype Parts (mm)
// All 4 parts fit strictly within a 250 x 210 x 210 mm desktop FDM build volume,
// sit flat at Z = 0.0 mm, compile as single connected manifold solids with 0 degenerate triangles,
// and keep < 30 mm^2 flat mid-air overhang on all 3 support-free parts.
// Status boundary: simulation_only=true, manufacturing_release=false, hardware_status="unmeasured"
$fn = 32;

part = "assembly";

module d04_rounded_box_2d(w, h, r = 4) {
    offset(r = r) offset(delta = -r) square([w, h], center = true);
}

module d04_teardrop_x(r, len) {
    // Self-supporting 45-deg teardrop horizontal bore along X axis with apex pointing +Z (zero flat roof overhang)
    rotate([90, 0, 90])
        linear_extrude(height = len, center = true)
            union() {
                circle(r = r);
                polygon([[-r * 0.7071, r * 0.7071], [r * 0.7071, r * 0.7071], [0, r * 1.4142]]);
            }
}

module d04_80cfm_turret_impeller_204mm() {
    // 204 x 204 x 44 mm PETG-CF 6-blade backward-curved radial rotor for D04 rooftop HEPA+carbon turret (Ø224 mm port)
    difference() {
        union() {
            // Solid backing disc (Z = 0..5)
            cylinder(h = 5, d = 204);
            // Reinforced hub boss (Z = 0..38)
            cylinder(h = 38, d = 48);
            // 6 swept backward-curved radial blades cleanly fused into base & upper shroud (Z = 4..40)
            for (i = [0 : 5]) {
                rotate([0, 0, i * 60])
                    translate([22, 0, 4])
                        rotate([0, 0, -24])
                            linear_extrude(height = 36)
                                offset(r = 1.5) offset(delta = -1.5)
                                    polygon([[0, -3.0], [74, -6.5], [76, 1.5], [4, 4.5]]);
            }
            // Upper shroud intake ring (Z = 38..44, light build-plate tree supports under ring)
            translate([0, 0, 38])
                difference() {
                    cylinder(h = 6, d = 204);
                    translate([0, 0, -1]) cylinder(h = 8, d = 122);
                }
        }
        // Central Ø10.2 mm brushless blower shaft bore
        translate([0, 0, -1]) cylinder(h = 46, d = 10.2);
        // 4x M4 hub fastener bores on Ø30 mm BCD
        for (a = [0, 90, 180, 270]) {
            translate([15 * cos(a), 15 * sin(a), -1]) cylinder(h = 46, d = 4.4);
        }
    }
}

module d04_louver_fail_open_hinge_bracket() {
    // 96 x 48 x 32 mm PETG-CF rooftop fail-open LOUV1 damper torsion-spring hinge clevis (zero supports)
    difference() {
        union() {
            // Flat turret roof mounting sole (Z = 0..9)
            linear_extrude(height = 9) d04_rounded_box_2d(96, 48, 6);
            // Twin self-supporting vertical clevis ears rising straight from base (Z = 7..32)
            for (sx = [-1, 1]) {
                translate([sx * 20, 0, 7])
                    linear_extrude(height = 25) d04_rounded_box_2d(14, 34, 4);
            }
            // Center spring-stop saddle bridge seated solidly on base (Z = 7..16)
            translate([0, 0, 7])
                linear_extrude(height = 9) d04_rounded_box_2d(30, 24, 3);
        }
        // Self-supporting 45-deg teardrop Ø6.4 mm horizontal stainless hinge-pin bore (Z = 22)
        translate([0, 0, 22]) d04_teardrop_x(3.2, 62);
        // 4x M5 turret flange mounting bores in outboard base tabs
        for (sx = [-1, 1], sy = [-1, 1]) {
            translate([sx * 38, sy * 15, -1]) cylinder(h = 13, d = 5.4);
        }
    }
}

module d04_hepa_carbon_filter_latch() {
    // 74 x 36 x 26 mm PETG tool-free rooftop HEPA + 2.5 kg carbon turret clamp latch (zero supports)
    difference() {
        union() {
            // Flat mounting base (Z = 0..8)
            linear_extrude(height = 8) d04_rounded_box_2d(74, 36, 5);
            // Self-supporting tapered clamp boss & thumb lever narrowing smoothly upward (Z = 6..26)
            hull() {
                translate([0, 0, 6]) linear_extrude(height = 2) d04_rounded_box_2d(40, 28, 4);
                translate([0, 0, 24]) linear_extrude(height = 2) d04_rounded_box_2d(28, 18, 4);
            }
        }
        // 2x M5 turret flange mounting bores in outboard base tabs
        for (sx = [-1, 1]) {
            translate([sx * 28, 0, -1]) cylinder(h = 12, d = 5.4);
        }
        // Central open-top quarter-turn cam thumb recess (widens upward -> zero overhang)
        hull() {
            translate([0, 0, 12]) linear_extrude(height = 1) d04_rounded_box_2d(12, 10, 2);
            translate([0, 0, 27]) linear_extrude(height = 1) d04_rounded_box_2d(18, 12, 2);
        }
    }
}

module d04_open_portal_breakbeam_hood() {
    // 86 x 52 x 38 mm PETG-CF shielded optical breakbeam hood for OCC1 open walk-in portal (zero supports)
    difference() {
        union() {
            // Flat arch-frame mounting sole (Z = 0..8)
            linear_extrude(height = 8) d04_rounded_box_2d(86, 52, 6);
            // Self-supporting U-channel optical splash & ambient-light hood (Z = 6..38)
            translate([0, 0, 6])
                linear_extrude(height = 32) d04_rounded_box_2d(54, 42, 5);
        }
        // 4x M4 portal arch-frame mounting bores in outboard base tabs
        for (sx = [-1, 1], sy = [-1, 1]) {
            translate([sx * 35, sy * 17, -1]) cylinder(h = 12, d = 4.4);
        }
        // Open-top tapered sensor bay cavity (widens upward to Z=39 -> 0 mm^2 flat overhang)
        hull() {
            translate([0, 4, 10]) linear_extrude(height = 1) d04_rounded_box_2d(36, 32, 3);
            translate([0, 5, 39]) linear_extrude(height = 1) d04_rounded_box_2d(42, 36, 3);
        }
        // Rear wire exit slot exiting open top (Z = 14..39 -> zero overhang)
        translate([0, -17, 14]) linear_extrude(height = 26) d04_rounded_box_2d(12, 16, 2);
    }
}

module d04_printables_kit() {
    color([0.86, 0.42, 0.72]) translate([-337.5, 225, 0]) d04_80cfm_turret_impeller_204mm();
    color([0.82, 0.36, 0.64]) translate([-112.5, 225, 0]) d04_louver_fail_open_hinge_bracket();
    color([0.90, 0.50, 0.78]) translate([ 112.5, 225, 0]) d04_hepa_carbon_filter_latch();
    color([0.76, 0.38, 0.68]) translate([ 337.5, 225, 0]) d04_open_portal_breakbeam_hood();
}

if (part == "d04_80cfm_turret_impeller_204mm") d04_80cfm_turret_impeller_204mm();
else if (part == "d04_louver_fail_open_hinge_bracket") d04_louver_fail_open_hinge_bracket();
else if (part == "d04_hepa_carbon_filter_latch") d04_hepa_carbon_filter_latch();
else if (part == "d04_open_portal_breakbeam_hood") d04_open_portal_breakbeam_hood();
else if (part == "assembly") d04_printables_kit();
else {
    assert(false, str("Unknown D04 printable STL part: ", part));
}
