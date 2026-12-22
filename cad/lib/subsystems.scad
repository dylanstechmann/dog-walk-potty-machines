// Reusable canine treadmill, odor-containment, waste capture & washdown subsystems
use <common.scad>;

// Dog-paced curved or flat rubberized slat-mill belt (anti-pinch <= 3.5 mm slat gap)
module slat_mill_deck(len_x, wid_y, z_top, slat_pitch = 42, curve_rise = 22) {
    slat_w = slat_pitch - 3.5;
    slat_t = 14;
    roller_r = 34;
    count = floor((len_x - 2 * roller_r) / slat_pitch);
    x_start = -(count - 1) * slat_pitch / 2;

    // Front and rear covered drum rollers
    for (sx = [-1, 1]) {
        translate([sx * (len_x / 2 - roller_r), 0, z_top - roller_r - slat_t / 2])
            roller_cylinder(wid_y + 18, roller_r);
    }

    // Top walking slats (gentle upward curve at entry/front for dog-paced effort)
    for (i = [0 : count - 1]) {
        xi = x_start + i * slat_pitch;
        u = (xi + len_x / 2) / len_x; // 0..1 rear->front
        curve_z = curve_rise * pow(max(0, (u - 0.55) / 0.45), 2);
        translate([xi, 0, z_top - slat_t / 2 + curve_z])
            cube([slat_w, wid_y, slat_t], center = true);
    }

    // Return-run slats along underside of belt loop
    for (i = [0 : count - 1]) {
        xi = x_start + i * slat_pitch;
        translate([xi, 0, z_top - 2 * roller_r - slat_t])
            cube([slat_w, wid_y - 10, slat_t * 0.8], center = true);
    }

    // Side anti-pinch belt edge tension tracks
    for (sy = [-1, 1]) {
        translate([0, sy * (wid_y / 2 + 12), z_top - roller_r - 6])
            cube([len_x - 24, 14, 2 * roller_r], center = true);
    }
}

// Micro-perforated drainage belt (D02 / D06) with longitudinal urine slots
module perforated_drain_belt(len_x, wid_y, z_top, slat_pitch = 38) {
    slat_w = slat_pitch - 3.0;
    slat_t = 14;
    roller_r = 38;
    count = floor((len_x - 2 * roller_r) / slat_pitch);
    x_start = -(count - 1) * slat_pitch / 2;

    for (sx = [-1, 1]) {
        translate([sx * (len_x / 2 - roller_r), 0, z_top - roller_r - slat_t / 2])
            roller_cylinder(wid_y + 20, roller_r);
    }

    for (i = [0 : count - 1]) {
        xi = x_start + i * slat_pitch;
        translate([xi, 0, z_top - slat_t / 2])
            difference() {
                cube([slat_w, wid_y, slat_t], center = true);
                for (sy = [-0.32, 0.0, 0.32]) {
                    translate([0, sy * wid_y, 0])
                        cube([slat_w * 0.42, wid_y * 0.22, slat_t + 4], center = true);
                }
            }
    }

    // Underside return bars + drive chain rails
    for (sy = [-1, 1]) {
        translate([0, sy * (wid_y / 2 + 12), z_top - roller_r - 6])
            cube([len_x - 28, 16, 2 * roller_r - 4], center = true);
    }
}

// Airtight silicone-gasketed rotary drum waste gate + removable stainless relief grate
module rotary_odor_gate(len_x, wid_y, z_center, grate_z_offset = 60) {
    drum_r = min(52, len_x * 0.22);
    // Cylindrical rotary trapdoor drum with scoop pocket
    translate([0, 0, z_center]) {
        difference() {
            rotate([90, 0, 0])
                cylinder(h = wid_y - 24, r = drum_r, center = true);
            translate([0, 0, drum_r * 0.45])
                cube([drum_r * 1.4, wid_y - 44, drum_r * 1.1], center = true);
        }
        // End sealing flange discs & drive axle
        for (sy = [-1, 1]) {
            translate([0, sy * (wid_y / 2 - 8), 0])
                rotate([90, 0, 0])
                    cylinder(h = 10, r = drum_r + 6, center = true);
        }
        rotate([90, 0, 0])
            cylinder(h = wid_y + 36, r = 12, center = true);
    }

    // Slotted upper relief grate bars
    bar_count = 7;
    bar_step = (len_x - 24) / max(1, bar_count - 1);
    translate([0, 0, z_center + grate_z_offset]) {
        difference() {
            cube([len_x, wid_y, 12], center = true);
            for (i = [0 : bar_count - 2]) {
                gx = -(len_x - 24) / 2 + (i + 0.5) * bar_step;
                translate([gx, 0, 0])
                    cube([bar_step * 0.56, wid_y - 36, 16], center = true);
            }
        }
    }
}

// Slide-out sealed twist-bagger cassette & sloped urine bottle drawer
module sealed_waste_drawer(len_x, wid_y, height_z, z_bottom) {
    translate([0, 0, z_bottom + height_z / 2]) {
        // Main sealed tub body
        difference() {
            cube([len_x, wid_y, height_z], center = true);
            translate([0, 0, 12])
                cube([len_x - 24, wid_y - 24, height_z], center = true);
        }
        // Gasket collar flange around top perimeter
        translate([0, 0, height_z / 2 - 4])
            difference() {
                cube([len_x + 12, wid_y + 12, 8], center = true);
                cube([len_x - 24, wid_y - 24, 14], center = true);
            }
        // Sealed twist-bag cartridge ring inside tub
        translate([-len_x * 0.16, 0, 0])
            difference() {
                cylinder(h = height_z - 22, r = min(len_x * 0.24, wid_y * 0.34), center = true);
                cylinder(h = height_z - 12, r = min(len_x * 0.16, wid_y * 0.24), center = true);
            }
        // Separate sealed urine bottle + quick-disconnect cap
        translate([len_x * 0.24, 0, -4]) {
            cylinder(h = height_z - 28, r = min(len_x * 0.18, wid_y * 0.24), center = true);
            translate([0, 0, (height_z - 28) / 2 + 6])
                cylinder(h = 12, r = 18, center = true);
        }
        // Ergonomic side pull handle on -Y face
        translate([0, -wid_y / 2 - 14, 0])
            cube([120, 16, 22], center = true);
    }
}

// Dual stainless warm-water rinse + low-noise air-knife dryer bar
module wash_and_airknife_bar(wid_y, z_center) {
    translate([0, 0, z_center]) {
        // Warm rinse spray rail
        translate([-22, 0, 0]) {
            rotate([90, 0, 0])
                cylinder(h = wid_y, r = 11, center = true);
            for (sy = [-0.36, -0.18, 0.0, 0.18, 0.36]) {
                translate([0, sy * wid_y, 14])
                    cylinder(h = 16, r1 = 6, r2 = 3, center = true);
            }
        }
        // Air-knife drying plenum bar
        translate([24, 0, -4])
            cube([26, wid_y, 24], center = true);
        // End carriage guide blocks
        for (sy = [-1, 1]) {
            translate([0, sy * (wid_y / 2 + 12), 0])
                cube([82, 22, 34], center = true);
        }
    }
}

// Negative-pressure HEPA + activated-carbon exhaust plenum with visible impeller
module carbon_plenum_blower(box_x, box_y, box_z, include_impeller = true) {
    // Outer filter housing with recessed intake & exhaust louver
    difference() {
        cube([box_x, box_y, box_z], center = true);
        translate([-box_x / 2 + 10, 0, 0])
            rotate([0, 90, 0])
                cylinder(h = 28, r = min(box_y, box_z) * 0.34, center = true);
    }
    // Carbon cartridge handle tab on top
    translate([0, 0, box_z / 2 + 10])
        cube([box_x * 0.5, box_y * 0.55, 16], center = true);

    // Visible blower hub & 6 radial blades facing -X exhaust port
    if (include_impeller) {
        fan_r = min(box_y, box_z) * 0.31;
        translate([-box_x / 2 - 4, 0, 0]) {
            rotate([0, 90, 0])
                cylinder(h = 18, r = fan_r * 0.28, center = true);
            for (a = [0 : 60 : 300]) {
                rotate([a, 0, 0])
                    translate([0, fan_r * 0.52, 0])
                        rotate([0, 22, 0])
                            cube([8, fan_r * 0.72, 16], center = true);
            }
        }
    }
}

// Washable transparent polycarbonate side splash shield + anti-drip curb
module splash_shield_panel(len_x, wall_h, thick = 10) {
    translate([0, 0, wall_h / 2])
        cube([len_x, thick, wall_h], center = true);
    // Bottom beveled drip-return skirt
    translate([0, 0, 12])
        cube([len_x, thick + 10, 24], center = true);
}
