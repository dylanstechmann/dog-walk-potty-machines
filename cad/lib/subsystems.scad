// Reusable canine treadmill, odor-containment, waste capture & washdown subsystems
use <common.scad>;

// Dog-paced curved or flat rubberized slat-mill belt (anti-pinch <= 3.5 mm slat gap)
module slat_mill_deck(len_x, wid_y, z_top, slat_pitch = 42, slat_gap = 3.5, curve_rise = 20) {
    slat_w = slat_pitch - slat_gap;
    slat_t = 14;
    roller_r = 34;
    count = floor((len_x - 2 * roller_r) / slat_pitch);
    x_start = -(count - 1) * slat_pitch / 2;

    for (sx = [-1, 1]) {
        translate([sx * (len_x / 2 - roller_r), 0, z_top - roller_r - slat_t / 2])
            roller_cylinder(wid_y + 16, roller_r);
    }

    for (i = [0 : count - 1]) {
        xi = x_start + i * slat_pitch;
        u = (xi + len_x / 2) / len_x;
        curve_z = curve_rise * pow(max(0, (u - 0.55) / 0.45), 2);
        translate([xi, 0, z_top - slat_t / 2 + curve_z])
            cube([slat_w, wid_y, slat_t], center = true);
    }

    for (i = [0 : count - 1]) {
        xi = x_start + i * slat_pitch;
        translate([xi, 0, z_top - 2 * roller_r - slat_t])
            cube([slat_w, wid_y - 10, slat_t * 0.8], center = true);
    }

    for (sy = [-1, 1]) {
        translate([0, sy * (wid_y / 2 + 10), z_top - roller_r - 6])
            cube([len_x - 24, 14, 2 * roller_r], center = true);
    }
}

// Micro-perforated drainage belt (D02 / D06) with longitudinal urine slots
module perforated_drain_belt(len_x, wid_y, z_top, slat_pitch = 38) {
    slat_w = slat_pitch - 3.0;
    slat_t = 14;
    roller_r = 36;
    count = floor((len_x - 2 * roller_r) / slat_pitch);
    x_start = -(count - 1) * slat_pitch / 2;

    for (sx = [-1, 1]) {
        translate([sx * (len_x / 2 - roller_r), 0, z_top - roller_r - slat_t / 2])
            roller_cylinder(wid_y + 18, roller_r);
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

    for (sy = [-1, 1]) {
        translate([0, sy * (wid_y / 2 + 10), z_top - roller_r - 6])
            cube([len_x - 28, 16, 2 * roller_r - 4], center = true);
    }
}

// Stationary stainless slotted potty relief grate (mounted in frame so it NEVER rotates)
// Optional slot_w / slot_span / slot_pitch / thick align 3D geometry 1:1 with 2D DXF plates.
module potty_relief_grate(
    len_x,
    wid_y,
    z_center,
    slot_count = 6,
    slot_w = -1,
    slot_span = -1,
    slot_pitch = -1,
    thick = 12
) {
    pitch = (slot_pitch > 0) ? slot_pitch : (len_x - 24) / max(1, slot_count);
    sw = (slot_w > 0) ? slot_w : pitch * 0.56;
    sy = (slot_span > 0) ? slot_span : wid_y - 36;
    x0 = -(slot_count - 1) * pitch / 2;
    translate([0, 0, z_center]) {
        difference() {
            cube([len_x, wid_y, thick], center = true);
            for (i = [0 : slot_count - 1]) {
                translate([x0 + i * pitch, 0, 0])
                    cube([sw, sy, thick + 4], center = true);
            }
        }
    }
}

// One corner of a sprung deck piece whose underside is at Z = under. A spring in the block holds a plunger up against the
// piece. Weight pushes the piece 2.5 mm down onto the block, and the plunger opens the switch in the first 1 mm. Its pointed
// tip sits in a dimple in the piece (not drawn), so the piece cannot slide.
// `wall` is the |Y| of the fixed face that carries the ledge. With `hang`, a web takes the ledge up to that Z.
module deck_switch(x, y, under, wall, hang = 0, size = 22) {
    side = sign(y);
    reach = wall + 2 - abs(y) + size / 2;
    translate([x, y, under - 2.5])
        cylinder(h = 2.5, r = 5);
    translate([x, y, under - 16.5])
        cube([size, size, 28], center = true);
    translate([x, side * (wall + 2 - reach / 2), under - 33])
        cube([size, reach, 5], center = true);
    if (hang > 0)
        translate([x, side * (wall + 3), (hang + under - 35.5) / 2])
            cube([size, 6, hang - under + 35.5], center = true);
}

// Tray that carries a potty grate and fills the gap around it. A 3 mm sheet lies under the grate's margins, with a window
// below the slots and a narrow slot ahead of the grate for the spray. Ribs stiffen its sides, its rear and the grate's front.
// `bars` more ribs, 2 mm thick, cross the window under the grate, because its own bars would bend under a paw. They stand
// `bar_h` tall, but only 10 mm from X = low, where the wash bar lies under them.
module dock_tray(x, half_y, top, window, window_y, spray, spray_y, rib_y, bars, bar_h, low) {
    difference() {
        translate([x[0], -half_y, top - 3])
            cube([x[1] - x[0], 2 * half_y, 3]);
        for (hole = [[window, window_y], [spray, spray_y]])
            translate([hole[0][0], -hole[1], top - 4])
                cube([hole[0][1] - hole[0][0], 2 * hole[1], 5]);
    }
    translate([window[1], -window_y - 1, top - 11])
        cube([spray[0] - window[1], 2 * window_y + 2, 9]);
    translate([x[0], -rib_y, top - 21])
        cube([3, 2 * rib_y, 19]);
    for (sy = [-1, 1])
        translate([x[0], sy * (rib_y - 1.5) - 1.5, top - 21])
            cube([spray[0] - x[0], 3, 19]);
    for (n = [1 : bars])
        translate([0, window_y * (2 * n / (bars + 1) - 1) - 1, 0]) {
            translate([x[0] + 1, 0, top - bar_h])
                cube([low - x[0] - 1, 2, bar_h]);
            translate([x[0] + 1, 0, top - 10])
                cube([window[1] - x[0], 2, 10]);
        }
}

// Rotating cylindrical silicone-gasketed odor trapdoor drum ONLY (no stationary grate)
module rotary_odor_drum(wid_y, z_center, drum_r = 32) {
    translate([0, 0, z_center]) {
        difference() {
            rotate([90, 0, 0])
                cylinder(h = wid_y - 24, r = drum_r, center = true);
            translate([0, 0, drum_r * 0.45])
                cube([drum_r * 1.4, wid_y - 44, drum_r * 1.1], center = true);
        }
        for (sy = [-1, 1]) {
            translate([0, sy * (wid_y / 2 - 8), 0])
                rotate([90, 0, 0])
                    cylinder(h = 10, r = drum_r + 4, center = true);
        }
        rotate([90, 0, 0])
            cylinder(h = wid_y + 30, r = 10, center = true);
    }
}

// Slide-out sealed twist-bagger cassette & sloped urine bottle drawer
module sealed_waste_drawer(len_x, wid_y, height_z, z_bottom) {
    translate([0, 0, z_bottom + height_z / 2]) {
        difference() {
            cube([len_x, wid_y, height_z], center = true);
            translate([0, 0, 12])
                cube([len_x - 24, wid_y - 24, height_z], center = true);
        }
        translate([0, 0, height_z / 2 - 4])
            difference() {
                cube([len_x + 10, wid_y + 10, 8], center = true);
                cube([len_x - 24, wid_y - 24, 14], center = true);
            }
        translate([-len_x * 0.16, 0, 0])
            difference() {
                cylinder(h = height_z - 22, r = min(len_x * 0.24, wid_y * 0.32), center = true);
                cylinder(h = height_z - 12, r = min(len_x * 0.16, wid_y * 0.22), center = true);
            }
        translate([len_x * 0.24, 0, -4]) {
            cylinder(h = height_z - 26, r = min(len_x * 0.18, wid_y * 0.22), center = true);
            translate([0, 0, (height_z - 26) / 2 + 5])
                cylinder(h = 10, r = 16, center = true);
        }
        translate([0, -wid_y / 2 - 12, 0])
            cube([110, 14, 20], center = true);
    }
}

// Compact dual stainless warm-water rinse + low-noise air-knife dryer bar (66 mm X x 34 mm Z)
module wash_and_airknife_bar(wid_y, z_center, block_x = 66) {
    translate([0, 0, z_center]) {
        translate([-18, 0, 0]) {
            rotate([90, 0, 0])
                cylinder(h = wid_y, r = 9, center = true);
            for (sy = [-0.36, -0.18, 0.0, 0.18, 0.36]) {
                translate([0, sy * wid_y, 10])
                    cylinder(h = 12, r1 = 5, r2 = 2.5, center = true);
            }
        }
        translate([18, 0, -2])
            cube([22, wid_y, 20], center = true);
        for (sy = [-1, 1]) {
            translate([0, sy * (wid_y / 2 + 10), 0])
                cube([block_x, 20, 32], center = true);
        }
    }
}

// Stationary HEPA + activated-carbon rectangular filter housing (mounted in frame!)
module carbon_plenum_housing(box_x, box_y, box_z, port_r = -1) {
    pr = (port_r > 0) ? port_r : min(box_y, box_z) * 0.35;
    difference() {
        cube([box_x, box_y, box_z], center = true);
        translate([-box_x / 2 + 12, 0, 0])
            rotate([0, 90, 0])
                cylinder(h = 30, r = pr, center = true);
    }
    translate([0, 0, box_z / 2 + 8])
        cube([box_x * 0.48, box_y * 0.52, 14], center = true);
}

// Spinning radial impeller hub + 6 blades ONLY (placed in odor_fan centered on spin axis X)
module carbon_fan_impeller(fan_r = 84) {
    rotate([0, 90, 0])
        cylinder(h = 16, r = fan_r * 0.28, center = true);
    for (a = [0 : 60 : 300]) {
        rotate([a, 0, 0])
            translate([0, fan_r * 0.54, 0])
                rotate([0, 22, 0])
                    cube([8, fan_r * 0.78, 16], center = true);
    }
    // Thin balanced outer shroud ring
    rotate([0, 90, 0])
        difference() {
            cylinder(h = 12, r = fan_r, center = true);
            cylinder(h = 16, r = fan_r - 8, center = true);
        }
}

// Washable transparent polycarbonate side splash shield + anti-drip curb
module splash_shield_panel(len_x, wall_h, thick = 10) {
    translate([0, 0, wall_h / 2])
        cube([len_x, thick, wall_h], center = true);
    translate([0, 0, 12])
        cube([len_x, thick + 10, 24], center = true);
}
