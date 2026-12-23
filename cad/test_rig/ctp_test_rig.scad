// Parametric OpenSCAD CTP-01..CTP-06 Bench Qualification Test-Rig Kit (mm)
// Zero live dogs required; simulation_only=true, hardware_status="unmeasured".
// Usage:
//   openscad -o out.stl -D 'part="occupancy_dummy_ballast_cradle"' cad/test_rig/ctp_test_rig.scad
//   openscad -o ctp_test_rig.png --imgsize=1280,900 cad/test_rig/ctp_test_rig.scad
$fn = 24;

part = "assembly";

module occupancy_dummy_ballast_cradle() {
    // CTP-01 (5 kg trip) & CTP-06 (67.5 kg static proof): 420 x 360 x 220 mm stance cradle
    // Fits D02 (560 mm usable deck width) & D05 (540 mm usable deck width) with generous margin.
    translate([-110, 0, 0]) {
        // 4 canine-stance rubber-shod foot pads seated cleanly at Z = 0
        for (sx = [-1, 1], sy = [-1, 1]) {
            translate([sx * 180, sy * 150, 0]) {
                cylinder(h = 16, r = 30);
                translate([0, 0, 16]) cylinder(h = 44, r = 18);
            }
        }
        // Lower perimeter frame rails (Z = 34..58)
        for (sy = [-1, 1]) {
            translate([0, sy * 150, 46]) cube([360, 28, 24], center = true);
        }
        for (sx = [-1, 1]) {
            translate([sx * 180, 0, 46]) cube([28, 300, 24], center = true);
        }
        // Central load-bearing ballast tray deck (Z = 58..72)
        translate([0, 0, 65]) cube([320, 260, 14], center = true);
        // Perimeter containment lip (Z = 72..98)
        for (sy = [-1, 1]) {
            translate([0, sy * 124, 85]) cube([320, 12, 26], center = true);
        }
        for (sx = [-1, 1]) {
            translate([sx * 154, 0, 85]) cube([12, 260, 26], center = true);
        }
        // Central Ø50 mm Olympic barbell / deadweight centering post (Z = 72..220)
        translate([0, 0, 72]) {
            cylinder(h = 12, r = 42);
            cylinder(h = 148, r = 24.5);
            translate([0, 0, 134]) cylinder(h = 14, r = 30);
        }
    }
}

module paw_pinch_go_nogo_gauge() {
    // CTP-02: Stepped 3.0 / 3.5 / 4.0 mm slat-gap go/no-go gauge + Ø12 mm apron probe rod
    // Bounds: X = [180, 390], Y = [-190, -110], Z = [0, 22] -> 210 x 80 x 22 mm
    translate([180, -190, 0]) {
        // Ergonomic main handle bar seated flat at Z = 0
        cube([148, 34, 16]);
        // Grip boss ridges (Z = 16..22)
        for (gx = [16, 46, 76, 106]) {
            translate([gx, 6, 16]) cube([14, 22, 6]);
        }
        // Three stepped precision slat-gap blades extending in +Y
        // 3.0 mm GO blade (D02 nominal) — 46 mm long
        translate([18, 34, 0]) cube([18, 46, 3.0]);
        // 3.5 mm GO blade (D05 nominal) — 40 mm long
        translate([64, 34, 0]) cube([18, 40, 3.5]);
        // 4.0 mm NO-GO blade (canine claw limit) — 34 mm long
        translate([110, 34, 0]) cube([18, 34, 4.0]);
        // Integral Ø12 mm canine paw/tail apron probe rod extending +X on Z=0 flat ribs
        translate([148, 17, 6]) rotate([0, 90, 0]) cylinder(h = 62, r = 6);
        translate([148, 11, 0]) cube([62, 12, 6]);
    }
}

module sto_drop_timer_mount() {
    // CTP-01 & CTP-03: Stanchion clamp (28-32 mm fit) + voltage-divider PCB tray + optical flag fork
    // Bounds: X = [180, 320], Y = [-60, 50], Z = [0, 95] -> 140 x 110 x 95 mm
    translate([180, -60, 0]) {
        // Base flange & C-clamp body around 32 mm stanchion jaw
        difference() {
            cube([62, 56, 95]);
            translate([14, 12, -1]) cube([34, 32, 97]);
            // Clamping bolt relief slot
            translate([46, 23, -1]) cube([18, 10, 97]);
        }
        // Thumb-screw clamping ear
        translate([56, 16, 42]) rotate([0, 90, 0]) cylinder(h = 18, r = 9);
        // Horizontal oscilloscope / voltage-divider breakout tray (X = 62..140, Y = 0..76)
        translate([62, 0, 0]) {
            cube([78, 76, 12]);
            // Raised perimeter walls forming recessed PCB pocket
            cube([78, 8, 28]);
            translate([0, 68, 0]) cube([78, 8, 28]);
            translate([70, 0, 0]) cube([8, 76, 28]);
        }
        // Optical belt/drum timing flag fork arm (Y = 56..110, Z = 0..42)
        translate([12, 56, 0]) {
            cube([38, 54, 14]);
            translate([0, 34, 14]) cube([10, 20, 28]);
            translate([28, 34, 14]) cube([10, 20, 28]);
        }
    }
}

module pedal_abuse_load_adapter() {
    // CTP-01 (D05): Clevis saddle clamping D05 34 x 34 mm foot treadle + crane-scale eye for 150 N proof
    // Bounds: X = [180, 340], Y = [100, 190], Z = [0, 76] -> 160 x 90 x 76 mm
    translate([180, 100, 0]) {
        // Heavy U-saddle pocket engaging 34 x 34 mm treadle
        difference() {
            cube([84, 90, 42]);
            translate([22, 24, 12]) cube([40, 42, 32]);
            // Transverse locking-pin bore across saddle cheeks
            translate([42, -1, 26]) rotate([-90, 0, 0]) cylinder(h = 92, r = 5.5);
        }
        // Reinforced extension arm & upright crane-scale pulling eye (X = 84..160, Z = 0..76)
        translate([84, 24, 0]) cube([76, 42, 22]);
        // Twin stiffening gusset ribs
        for (gy = [24, 58]) {
            translate([84, gy, 22]) cube([56, 8, 24]);
        }
        // Upright crane-scale clevis lug with Ø16 mm shackle bore
        translate([132, 30, 22]) {
            difference() {
                cube([28, 30, 54]);
                translate([14, -1, 34]) rotate([-90, 0, 0]) cylinder(h = 32, r = 8.5);
            }
        }
    }
}

module thermal_and_splash_probe_bracket() {
    // CTP-04 & CTP-06: 500 mL calibrated splash-funnel stand + spring-clip thermocouple probe arm
    // Bounds: X = [-320, -140], Y = [-350, -230], Z = [0, 140] -> 180 x 120 x 140 mm
    translate([-320, -350, 0]) {
        // Weighted footprint baseplate seated at Z = 0
        cube([180, 120, 14]);
        // Twin support columns for calibrated splash funnel
        translate([16, 48, 14]) cube([16, 24, 96]);
        translate([100, 48, 14]) cube([16, 24, 96]);
        // Funnel ring bridge & conical 500 mL splash funnel (Z = 48..140) with clean open bore
        translate([66, 60, 0]) {
            difference() {
                union() {
                    translate([-50, -12, 94]) cube([100, 24, 16]);
                    translate([0, 0, 48]) cylinder(h = 22, r1 = 12, r2 = 15);
                    translate([0, 0, 70]) cylinder(h = 70, r1 = 15, r2 = 48);
                }
                translate([0, 0, 46]) cylinder(h = 26, r1 = 8, r2 = 11);
                translate([0, 0, 70]) cylinder(h = 72, r1 = 11, r2 = 43);
            }
        }
        // Side K-type thermocouple spring-clip holder tower (X = 136..180)
        translate([136, 42, 14]) {
            cube([32, 36, 72]);
            translate([16, 18, 72]) cylinder(h = 26, r = 10);
            translate([24, 12, 54]) cube([20, 12, 18]);
        }
    }
}

module smoke_tracer_plenum_shroud() {
    // CTP-05: Clip-on 220 x 180 x 165 mm anemometer & theatrical smoke-wand plenum capture shroud
    // Bounds: X = [-320, -100], Y = [230, 410], Z = [0, 165] -> 220 x 180 x 165 mm
    translate([-210, 320, 0]) {
        // Gasketed rectangular base flange (220 x 180 x 12)
        difference() {
            translate([0, 0, 6]) cube([220, 180, 12], center = true);
            translate([0, 0, 6]) cube([186, 146, 16], center = true);
        }
        // Sealed stepped capture hood walls with solid transition shoulders (Z = 12..126)
        difference() {
            union() {
                translate([0, 0, 40]) cube([198, 158, 56], center = true);
                translate([0, 0, 96]) cube([150, 120, 58], center = true);
                translate([0, 0, 125]) cylinder(h = 40, r = 41);
                // Side Ø22 mm theatrical smoke-wand port boss on +X face (stays inside X <= -100)
                translate([94, 0, 46]) rotate([0, 90, 0]) cylinder(h = 16, r = 15);
            }
            // Lower plenum chamber (stops below transition roof at Z = 62)
            translate([0, 0, 36]) cube([182, 142, 52], center = true);
            // Upper plenum chamber (stops below top roof at Z = 119)
            translate([0, 0, 88]) cube([134, 104, 62], center = true);
            // Continuous Ø72 mm anemometer exhaust throat through top roof & collar
            translate([0, 0, 114]) cylinder(h = 54, r = 36);
            // Continuous Ø22 mm smoke-wand injection bore into lower plenum chamber
            translate([84, 0, 46]) rotate([0, 90, 0]) cylinder(h = 30, r = 11);
        }
    }
}

if (part == "occupancy_dummy_ballast_cradle") occupancy_dummy_ballast_cradle();
else if (part == "paw_pinch_go_nogo_gauge") paw_pinch_go_nogo_gauge();
else if (part == "sto_drop_timer_mount") sto_drop_timer_mount();
else if (part == "pedal_abuse_load_adapter") pedal_abuse_load_adapter();
else if (part == "thermal_and_splash_probe_bracket") thermal_and_splash_probe_bracket();
else if (part == "smoke_tracer_plenum_shroud") smoke_tracer_plenum_shroud();
else if (part == "assembly") {
    color([0.32, 0.38, 0.46]) occupancy_dummy_ballast_cradle();
    color([0.88, 0.42, 0.16]) paw_pinch_go_nogo_gauge();
    color([0.16, 0.62, 0.86]) sto_drop_timer_mount();
    color([0.66, 0.72, 0.78]) pedal_abuse_load_adapter();
    color([0.22, 0.66, 0.48]) thermal_and_splash_probe_bracket();
    color([0.52, 0.44, 0.78]) smoke_tracer_plenum_shroud();
} else {
    assert(false, str("Unknown CTP test-rig part: ", part));
}
