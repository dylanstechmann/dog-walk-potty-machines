// Parametric OpenSCAD CTP-01..CTP-06 Bench Qualification Test-Rig Kit (mm)
// Zero live dogs required; simulation_only=true, hardware_status="unmeasured".
// Every fixture compiles as a single watertight connected solid seated on Z = 0.
$fn = 24;

part = "assembly";

module occupancy_dummy_ballast_cradle() {
    // CTP-01 (5 kg trip) & CTP-06 (75.0 kg static proof): 420 x 360 x 250 mm reinforced single-body cradle
    // Preserves exact 4x Ø60 mm foot-pad footprint (360 x 300 mm centers) across D01-D05 while adding
    // cruciform load-transfer ribs, 18 mm deck, and 178 mm Olympic barbell post clearing D04's 72.0 kg target (+3.0 kg margin).
    translate([-110, 0, 0]) {
        // 4 canine-stance rubber-shod foot pads seated cleanly at Z = 0
        for (sx = [-1, 1], sy = [-1, 1]) {
            translate([sx * 180, sy * 150, 0]) {
                cylinder(h = 16, r = 30);
                translate([0, 0, 16]) cylinder(h = 44, r = 20);
            }
        }
        // Reinforced perimeter frame rails + central cruciform cross-ribs (Z = 30..60) bridging all 4 uprights
        for (sy = [-1, 1]) {
            translate([0, sy * 150, 45]) cube([360, 32, 30], center = true);
        }
        for (sx = [-1, 1]) {
            translate([sx * 180, 0, 45]) cube([32, 300, 30], center = true);
        }
        translate([0, 0, 46]) cube([360, 32, 28], center = true);
        translate([0, 0, 46]) cube([32, 300, 28], center = true);
        // Reinforced 18 mm full-span load-bearing ballast deck overlapping all rails & cruciform ribs (Z = 56..74)
        translate([0, 0, 65]) cube([388, 328, 18], center = true);
        // Perimeter containment lip fused onto deck top (Z = 72..106)
        for (sy = [-1, 1]) {
            translate([0, sy * 157, 89]) cube([388, 14, 34], center = true);
        }
        for (sx = [-1, 1]) {
            translate([sx * 187, 0, 89]) cube([14, 328, 34], center = true);
        }
        // Central Ø49 mm Olympic barbell / deadweight centering post fused onto deck (Z = 72..250 -> 75.0 kg stack)
        translate([0, 0, 72]) {
            cylinder(h = 16, r = 46);
            cylinder(h = 178, r = 24.5);
            translate([0, 0, 164]) cylinder(h = 14, r = 30);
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
    // CTP-01 & CTP-03 (Wave 19): Compact 76 mm-tall, 40 mm open-throat side-entry C-clamp
    // Fits D01 (30/28 mm), D02 (28 mm), D03 (28/32 mm, 92 mm span > 76 mm), D04 (38 mm portal wall), and D05 (32 mm)
    // laterally with zero top-rail end-threading via removable M5 captive-bolt ears + side pinch-screw bores + shim set.
    // Bounds: X = [180, 332], Y = [-64, 50], Z = [0, 76] -> 152 x 114 x 76 mm
    translate([180, -64, 0]) {
        difference() {
            union() {
                // Main 40 mm open-throat C-clamp body (X = 16..68, Y = 0..64, Z = 0..76; 12 mm walls)
                translate([16, 0, 0]) cube([52, 64, 76]);
                // Twin -X captive M5 cross-bolt ears outside the 40 mm open mouth (Y = 0..12 and 52..64)
                translate([0, 0, 24]) cube([18, 12, 28]);
                translate([0, 52, 24]) cube([18, 12, 28]);
            }
            // Full 40 mm open-throat side-entry C-jaw pocket (X = 14..56, Y = 12..52) -> zero end-threading
            translate([14, 12, -1]) cube([42, 40, 78]);
            // M5 captive retaining through-bolt bore spanning both -X ears along Y axis
            translate([8, -1, 38]) rotate([-90, 0, 0]) cylinder(h = 66, r = 2.75);
            // Twin M5 side pinch-screw bores through -Y jaw arm for D04 38 mm continuous portal wall clamping
            translate([36, -1, 22]) rotate([-90, 0, 0]) cylinder(h = 15, r = 2.75);
            translate([36, -1, 54]) rotate([-90, 0, 0]) cylinder(h = 15, r = 2.75);
        }
        // Horizontal oscilloscope / voltage-divider breakout tray fused to solid +X back wall (X = 68..152, Y = 0..64)
        translate([68, 0, 0]) {
            cube([84, 64, 12]);
            cube([84, 8, 28]);
            translate([0, 56, 0]) cube([84, 8, 28]);
            translate([76, 0, 0]) cube([8, 64, 28]);
        }
        // Optical belt/drum timing flag fork arm fused to +Y jaw arm (X = 26..64, Y = 64..114, Z = 0..42)
        translate([26, 64, 0]) {
            cube([38, 50, 14]);
            translate([0, 30, 14]) cube([10, 20, 28]);
            translate([28, 30, 14]) cube([10, 20, 28]);
        }
    }
}

module pedal_abuse_load_adapter() {
    // CTP-01 (D05, Wave 19): Slim 44 mm open-front U-cradle (8 mm walls, 28 mm pocket) engaging D05's 36 x 24 x 14 mm
    // outboard foot treadle (11.0 mm cheek clearance -> zero -Y birch cheek overlap even centered).
    // Open -X throat admits the 8 mm crank arm cleanly, and raised Ø10 mm pin at Z = 44 (Z = 39..49) clears crank top by +3 mm.
    // Bounds: X = [180, 332], Y = [100, 144], Z = [0, 76] -> 152 x 44 x 76 mm
    translate([180, 100, 0]) {
        difference() {
            cube([76, 44, 56]);
            // Open-front -X treadle & crank-arm channel seated at Z = 12 (X = 0..56, Y = 8..36, Z = 12..56)
            translate([-1, 8, 12]) cube([57, 28, 46]);
            // Raised overhead transverse Ø10 mm locking-pin bore at Z = 44 (clears crank top at local Z = 36 by +3 mm)
            translate([36, -1, 44]) rotate([-90, 0, 0]) cylinder(h = 46, r = 5.0);
        }
        // Reinforced extension arm & upright crane-scale pulling eye (X = 76..152, Y = 4..40, Z = 0..76)
        translate([76, 4, 0]) cube([76, 36, 22]);
        for (gy = [4, 32]) {
            translate([76, gy, 22]) cube([56, 8, 24]);
        }
        // Upright crane-scale clevis lug with Ø17 mm shackle bore
        translate([124, 7, 22]) {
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
    // CTP-05 (Wave 19): 260 x 260 x 170 mm sealed plenum capture shroud with 236 x 236 mm clear inner opening
    // Clears D01 (Ø180), D02 (Ø188), D03 (Ø204), D04 (Ø224, +12 mm margin), and D05 (Ø90 on 280 x 320 mm -X chimney face)
    // with zero flange overhang across all 5 residential machines (min plenum face dimension is 260 mm).
    // Bounds: X = [-330, -70], Y = [230, 490], Z = [0, 170] -> 260 x 260 x 170 mm
    translate([-200, 360, 0]) {
        // Gasketed base flange (260 x 260 x 12 mm outer, 236 x 236 mm clear inner aperture)
        difference() {
            translate([0, 0, 6]) cube([260, 260, 12], center = true);
            translate([0, 0, 6]) cube([236, 236, 16], center = true);
        }
        // Sealed stepped capture hood with solid transition roofs, Ø72 mm anemometer collar & Ø22 mm smoke port
        difference() {
            union() {
                translate([0, 0, 42]) cube([252, 252, 60], center = true);
                translate([0, 0, 100]) cube([168, 168, 60], center = true);
                translate([0, 0, 130]) cylinder(h = 40, r = 41);
                // Side Ø22 mm theatrical smoke-wand port boss on +X face flush with 260 mm flange (X <= -70)
                translate([118, 0, 44]) rotate([0, 90, 0]) cylinder(h = 12, r = 15);
            }
            // Lower plenum cavity (236 x 236 mm, stops below transition shoulder at Z = 66)
            translate([0, 0, 38]) cube([236, 236, 56], center = true);
            // Upper plenum cavity (152 x 152 mm, stops below top roof at Z = 123)
            translate([0, 0, 92]) cube([152, 152, 62], center = true);
            // Continuous Ø72 mm anemometer exhaust throat through top roof & collar
            translate([0, 0, 118]) cylinder(h = 54, r = 36);
            // Continuous Ø22 mm smoke-wand injection bore into lower plenum chamber
            translate([106, 0, 44]) rotate([0, 90, 0]) cylinder(h = 30, r = 11);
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
