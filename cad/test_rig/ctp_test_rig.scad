// Parametric OpenSCAD CTP-01..CTP-06 Bench Qualification Test-Rig Kit (mm)
// Zero live dogs required; simulation_only=true, hardware_status="unmeasured".
// Every fixture compiles as a single watertight connected solid seated on Z = 0.
$fn = 24;

part = "assembly";

module occupancy_dummy_ballast_cradle() {
    // CTP-01 (5 kg trip) & CTP-06 (67.5 kg static proof): 420 x 360 x 220 mm single-body cradle
    // Fits D02 (560 mm usable deck width) & D05 (540 mm usable deck width) with generous margin.
    translate([-110, 0, 0]) {
        // 4 canine-stance rubber-shod foot pads seated cleanly at Z = 0
        for (sx = [-1, 1], sy = [-1, 1]) {
            translate([sx * 180, sy * 150, 0]) {
                cylinder(h = 16, r = 30);
                translate([0, 0, 16]) cylinder(h = 44, r = 18);
            }
        }
        // Lower perimeter frame rails (Z = 34..58) bridging all 4 uprights
        for (sy = [-1, 1]) {
            translate([0, sy * 150, 46]) cube([360, 28, 24], center = true);
        }
        for (sx = [-1, 1]) {
            translate([sx * 180, 0, 46]) cube([28, 300, 24], center = true);
        }
        // Full-span load-bearing ballast deck overlapping all 4 perimeter rails (Z = 54..68)
        translate([0, 0, 61]) cube([388, 328, 14], center = true);
        // Perimeter containment lip fused onto deck top (Z = 66..94)
        for (sy = [-1, 1]) {
            translate([0, sy * 158, 80]) cube([388, 12, 28], center = true);
        }
        for (sx = [-1, 1]) {
            translate([sx * 188, 0, 80]) cube([12, 328, 28], center = true);
        }
        // Central Ø49 mm Olympic barbell / deadweight centering post fused onto deck (Z = 66..220)
        translate([0, 0, 66]) {
            cylinder(h = 14, r = 42);
            cylinder(h = 154, r = 24.5);
            translate([0, 0, 140]) cylinder(h = 14, r = 30);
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
        translate([18, 34, 0]) cube([18, 46, 3.0]);  // 3.0 mm GO (D02 nominal)
        translate([64, 34, 0]) cube([18, 40, 3.5]);  // 3.5 mm GO (D05 nominal)
        translate([110, 34, 0]) cube([18, 34, 4.0]); // 4.0 mm NO-GO (canine claw ceiling)
        // Integral Ø12 mm canine paw/tail apron probe rod extending +X on Z=0 print spine
        translate([148, 17, 6]) rotate([0, 90, 0]) cylinder(h = 62, r = 6);
        translate([148, 11, 0]) cube([62, 12, 6]);
    }
}

module sto_drop_timer_mount() {
    // CTP-01 & CTP-03: Split-ear stanchion clamp (32 mm D05 direct / 28 mm D02 via 4 mm shim)
    // + oscilloscope voltage-divider breakout tray + optical belt/drum timing fork
    // Bounds: X = [180, 326], Y = [-60, 50], Z = [0, 95] -> 146 x 110 x 95 mm
    translate([180, -60, 0]) {
        difference() {
            union() {
                // Main stanchion clamp collar (32 mm opening with 10 mm walls)
                cube([56, 56, 95]);
                // Twin Y-axis split clamping ears bridging the X-exit slot (Y = 12..24 and 32..44)
                translate([54, 12, 34]) cube([20, 12, 28]);
                translate([54, 32, 34]) cube([20, 12, 28]);
            }
            // 32 x 32 mm stanchion jaw pocket (use 4 mm PETG snap shim for 28 mm D02 stanchion)
            translate([12, 12, -1]) cube([32, 32, 97]);
            // Flex relief slot exiting between split clamping ears (Y = 24..32)
            translate([43, 24, -1]) cube([33, 8, 97]);
            // M5 clamping through-bolt bore spanning BOTH split ears along Y axis
            translate([64, 10, 48]) rotate([-90, 0, 0]) cylinder(h = 36, r = 2.75);
        }
        // Horizontal oscilloscope / voltage-divider breakout tray (X = 56..146, Y = 0..76)
        translate([56, 0, 0]) {
            cube([90, 76, 12]);
            cube([90, 8, 28]);
            translate([0, 68, 0]) cube([90, 8, 28]);
            translate([82, 0, 0]) cube([8, 76, 28]);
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
    // CTP-01 (D05): Slim 64 mm U-saddle engaging D05 34 x 34 x 14 mm foot treadle
    // Transverse Ø10 mm locking pin sits at Z = 34 (clears 14 mm treadle top at Z = 26 by 3 mm)
    // Bounds: X = [180, 340], Y = [100, 164], Z = [0, 76] -> 160 x 64 x 76 mm
    translate([180, 100, 0]) {
        difference() {
            cube([84, 64, 46]);
            // Treadle pocket: 40 x 40 mm open-top seat resting at Z = 12 (treadle Z = 12..26)
            translate([22, 12, 12]) cube([40, 40, 36]);
            // Overhead transverse locking-pin bore at Z = 34 (Z = 29..39 clears treadle top cleanly)
            translate([42, -1, 34]) rotate([-90, 0, 0]) cylinder(h = 66, r = 5.0);
        }
        // Reinforced extension arm & upright crane-scale pulling eye (X = 84..160, Z = 0..76)
        translate([84, 12, 0]) cube([76, 40, 22]);
        for (gy = [12, 44]) {
            translate([84, gy, 22]) cube([56, 8, 24]);
        }
        // Upright crane-scale clevis lug with Ø17 mm shackle bore
        translate([132, 17, 22]) {
            difference() {
                cube([28, 30, 54]);
                translate([14, -1, 34]) rotate([-90, 0, 0]) cylinder(h = 32, r = 8.5);
            }
        }
    }
}

module thermal_and_splash_probe_bracket() {
    // CTP-04 & CTP-06: True >= 500 mL calibrated splash-funnel stand (535 mL cone + 20 mL spout)
    // + slotted K-type thermocouple spring-clip holder tower
    // Bounds: X = [-330, -100], Y = [-400, -230], Z = [0, 178] -> 230 x 170 x 178 mm
    translate([-330, -400, 0]) {
        // Weighted footprint baseplate seated at Z = 0
        cube([230, 170, 14]);
        // Twin support columns anchoring funnel bridge (clear of r2=71 cone outer rim)
        translate([12, 73, 14]) cube([16, 24, 126]);
        translate([148, 73, 14]) cube([16, 24, 126]);
        // Funnel bridge + true 535 mL inner cone (r1=12, r2=67, h=94) with unobstructed bore
        translate([88, 85, 0]) {
            difference() {
                union() {
                    translate([-68, -12, 120]) cube([136, 24, 16]);
                    translate([0, 0, 56]) cylinder(h = 28, r1 = 15, r2 = 16);
                    translate([0, 0, 84]) cylinder(h = 94, r1 = 16, r2 = 71);
                }
                translate([0, 0, 54]) cylinder(h = 32, r1 = 11, r2 = 12);
                translate([0, 0, 84]) cylinder(h = 96, r1 = 12, r2 = 67);
            }
        }
        // Slotted K-type thermocouple holder tower with Ø6.5 mm probe bore & 3 mm clip slot
        translate([182, 65, 14]) {
            difference() {
                union() {
                    cube([38, 40, 76]);
                    translate([19, 20, 76]) cylinder(h = 28, r = 12);
                }
                // Vertical Ø6.5 mm thermocouple probe retention bore
                translate([19, 20, 48]) cylinder(h = 60, r = 3.25);
                // 3.0 mm side spring-clip relief slot opening on +X face
                translate([19, 18.5, 62]) cube([22, 3.0, 46]);
            }
        }
    }
}

module smoke_tracer_plenum_shroud() {
    // CTP-05: 256 x 256 x 170 mm sealed plenum capture shroud with 220 x 220 mm inner opening
    // Clears D02's Ø188 mm carbon intake port & rear relief slots; pairs with EPDM reducer collar on D05.
    // Bounds: X = [-328, -72], Y = [230, 486], Z = [0, 170] -> 256 x 256 x 170 mm
    translate([-200, 358, 0]) {
        // Gasketed base flange (256 x 256 x 12 mm outer, 220 x 220 mm clear inner aperture)
        difference() {
            translate([0, 0, 6]) cube([256, 256, 12], center = true);
            translate([0, 0, 6]) cube([220, 220, 16], center = true);
        }
        // Sealed stepped capture hood with solid transition roofs, Ø72 mm anemometer collar & Ø22 mm smoke port
        difference() {
            union() {
                translate([0, 0, 42]) cube([236, 236, 60], center = true);
                translate([0, 0, 100]) cube([164, 164, 60], center = true);
                translate([0, 0, 130]) cylinder(h = 40, r = 41);
                // Side Ø22 mm theatrical smoke-wand port boss on +X face (X <= -72)
                translate([112, 0, 44]) rotate([0, 90, 0]) cylinder(h = 16, r = 15);
            }
            // Lower plenum cavity (220 x 220 mm, stops below transition shoulder at Z = 64)
            translate([0, 0, 38]) cube([220, 220, 56], center = true);
            // Upper plenum cavity (148 x 148 mm, stops below top roof at Z = 122)
            translate([0, 0, 92]) cube([148, 148, 62], center = true);
            // Continuous Ø72 mm anemometer exhaust throat through top roof & collar
            translate([0, 0, 118]) cylinder(h = 54, r = 36);
            // Continuous Ø22 mm smoke-wand injection bore into lower plenum chamber
            translate([102, 0, 44]) rotate([0, 90, 0]) cylinder(h = 30, r = 11);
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
