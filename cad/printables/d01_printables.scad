// D01 Rear Potty-Dock Slat-Mill — 4 Desktop-FDM 3D-Printable Prototype Parts (mm)
// All 4 parts fit strictly within a 250 x 210 x 210 mm desktop FDM build volume,
// sit flat at Z = 0.0 mm, compile as single connected manifold solids with 0 degenerate triangles,
// and keep < 30 mm^2 flat mid-air overhang on all 3 support-free parts.
// Status boundary: simulation_only=true, manufacturing_release=false, hardware_status="unmeasured"
$fn = 32;

part = "assembly";

module d01_rounded_box_2d(w, h, r = 4) {
    offset(r = r) offset(delta = -r) square([w, h], center = true);
}

module d01_45cfm_radial_impeller_168mm() {
    // 168 x 168 x 30 mm PETG-CF 6-blade backward-curved radial rotor for D01 rear carbon plenum (Ø180 mm port)
    difference() {
        union() {
            // Solid backing disc (Z = 0..4)
            cylinder(h = 4, d = 168);
            // Reinforced hub boss (Z = 0..25)
            cylinder(h = 25, d = 42);
            // 6 swept backward-curved radial blades cleanly fused into base & upper shroud (Z = 3..26)
            for (i = [0 : 5]) {
                rotate([0, 0, i * 60])
                    translate([19, 0, 3])
                        rotate([0, 0, -24])
                            linear_extrude(height = 23)
                                offset(r = 1.5) offset(delta = -1.5)
                                    polygon([[0, -2.5], [60, -6.0], [62, 1.5], [4, 4.0]]);
            }
            // Upper shroud intake ring (Z = 24..30, use light build-plate tree supports under ring)
            translate([0, 0, 24])
                difference() {
                    cylinder(h = 6, d = 168);
                    translate([0, 0, -1]) cylinder(h = 8, d = 100);
                }
        }
        // Central Ø8.2 mm motor shaft bore
        translate([0, 0, -1]) cylinder(h = 32, d = 8.2);
        // 4x M4 hub fastener bores on Ø26 mm BCD
        for (a = [0, 90, 180, 270]) {
            translate([13 * cos(a), 13 * sin(a), -1]) cylinder(h = 32, d = 4.4);
        }
    }
}

module d01_tether_breakaway_clip_15n() {
    // 84 x 46 x 26 mm PETG-CF calibrated 15 N magnetic breakaway side-rail tether clip (zero supports)
    difference() {
        union() {
            // Flat build-plate mounting flange (Z = 0..8)
            linear_extrude(height = 8) d01_rounded_box_2d(84, 46, 6);
            // Twin self-supporting breakaway magnet socket towers (Z = 6..26)
            for (sx = [-1, 1]) {
                translate([sx * 18, 0, 6])
                    linear_extrude(height = 20) d01_rounded_box_2d(24, 30, 5);
            }
            // Center connecting saddle bridge seated solidly on base (Z = 6..18)
            translate([0, 0, 6])
                linear_extrude(height = 12) d01_rounded_box_2d(36, 22, 4);
        }
        // 2x top-entry Ø12.4 mm neodymium disc magnet press pockets (Z = 14..28 -> upward-opening, zero overhang)
        for (sx = [-1, 1]) {
            translate([sx * 18, 0, 14]) cylinder(h = 15, d = 12.4);
        }
        // 4x M5 3030 guide-rail mounting bores in outboard base flange
        for (sx = [-1, 1], sy = [-1, 1]) {
            translate([sx * 34, sy * 15, -1]) cylinder(h = 12, d = 5.4);
        }
        // Central open-top leash-ring retention notch (exits above Z=26 -> 0 mm^2 flat overhang)
        hull() {
            translate([0, 0, 12]) linear_extrude(height = 1) d01_rounded_box_2d(8, 26, 2);
            translate([0, 0, 27]) linear_extrude(height = 1) d01_rounded_box_2d(11.5, 26, 2);
        }
    }
}

module d01_slat_end_shroud_clip() {
    // 108 x 44 x 30 mm POM-C / PETG-CF modular anti-pinch slat-end shroud & glide-rail saddle (zero supports)
    difference() {
        union() {
            // Base mounting sole (Z = 0..9)
            linear_extrude(height = 9) d01_rounded_box_2d(108, 44, 5);
            // Twin anti-pinch edge shroud cheeks rising straight from base (Z = 7..30, zero overhang)
            for (sy = [-1, 1]) {
                translate([0, sy * 14, 7])
                    linear_extrude(height = 23) d01_rounded_box_2d(78, 12, 3);
            }
        }
        // 4x M5 vertical mounting bores in outboard tabs
        for (sx = [-1, 1], sy = [-1, 1]) {
            translate([sx * 45, sy * 13, -1]) cylinder(h = 13, d = 5.4);
        }
        // Central open-top beveled slat-end glide channel (Z = 9..32, widens upward -> zero overhang)
        hull() {
            translate([0, 0, 9]) linear_extrude(height = 1) d01_rounded_box_2d(82, 14, 2);
            translate([0, 0, 31]) linear_extrude(height = 1) d01_rounded_box_2d(82, 18, 2);
        }
    }
}

module d01_twist_bagger_funnel_collar() {
    // 136 x 136 x 38 mm PETG-CF sloped twist-bagger cassette intake funnel collar (zero supports)
    difference() {
        union() {
            // Flat square-rounded sump sealing flange (Z = 0..8)
            linear_extrude(height = 8) d01_rounded_box_2d(136, 136, 12);
            // Self-supporting tapered funnel collar narrowing smoothly upward (>= 60 deg slope, Z = 6..38)
            translate([0, 0, 6])
                cylinder(h = 32, d1 = 116, d2 = 96);
        }
        // Straight vertical central waste drop chute bore (Ø82 mm, zero overhang)
        translate([0, 0, -1])
            cylinder(h = 42, d = 82);
        // 4x corner M5 sump flange bolt bores
        for (sx = [-1, 1], sy = [-1, 1]) {
            translate([sx * 54, sy * 54, -1]) cylinder(h = 12, d = 5.4);
        }
    }
}

module d01_printables_kit() {
    color([0.48, 0.36, 0.88]) translate([-337.5, -450, 0]) d01_45cfm_radial_impeller_168mm();
    color([0.58, 0.44, 0.90]) translate([-112.5, -450, 0]) d01_tether_breakaway_clip_15n();
    color([0.40, 0.48, 0.86]) translate([ 112.5, -450, 0]) d01_slat_end_shroud_clip();
    color([0.54, 0.40, 0.78]) translate([ 337.5, -450, 0]) d01_twist_bagger_funnel_collar();
}

if (part == "d01_45cfm_radial_impeller_168mm") d01_45cfm_radial_impeller_168mm();
else if (part == "d01_tether_breakaway_clip_15n") d01_tether_breakaway_clip_15n();
else if (part == "d01_slat_end_shroud_clip") d01_slat_end_shroud_clip();
else if (part == "d01_twist_bagger_funnel_collar") d01_twist_bagger_funnel_collar();
else if (part == "assembly") d01_printables_kit();
else {
    assert(false, str("Unknown D01 printable STL part: ", part));
}
