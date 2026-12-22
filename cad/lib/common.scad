// Shared geometric primitives and hardware building blocks (millimeters, Z-up)
$fn = 24;

module rounded_box(size, r = 8) {
    sx = size[0];
    sy = size[1];
    sz = size[2];
    rr = min(r, min(sx, sy) / 2.2);
    linear_extrude(height = sz)
        offset(r = rr)
            offset(delta = -rr)
                square([sx, sy], center = true);
}

module foot_pad(pos_xy, radius = 24, height = 22) {
    translate([pos_xy[0], pos_xy[1], 0]) {
        cylinder(h = 8, r = radius);
        translate([0, 0, 8])
            cylinder(h = height - 8, r1 = radius * 0.75, r2 = radius * 0.55);
    }
}

module extrusion_beam_x(len_x, sec = 32) {
    cube([len_x, sec, sec], center = true);
}

module extrusion_beam_y(len_y, sec = 32) {
    cube([sec, len_y, sec], center = true);
}

module extrusion_beam_z(len_z, sec = 32) {
    translate([0, 0, len_z / 2])
        cube([sec, sec, len_z], center = true);
}

module roller_cylinder(wid_y, r = 36) {
    rotate([90, 0, 0])
        cylinder(h = wid_y, r = r, center = true);
}

module capsule(p1, p2, r1, r2 = -1) {
    rad2 = (r2 < 0) ? r1 : r2;
    v = p2 - p1;
    len_v = norm(v);
    if (len_v < 0.001) {
        translate(p1) sphere(r = max(r1, rad2), $fn = 8);
    } else {
        b = acos(max(-1, min(1, v[2] / len_v)));
        c = atan2(v[1], v[0]);
        translate(p1) {
            sphere(r = r1, $fn = 8);
            rotate([0, b, c])
                cylinder(h = len_v, r1 = r1, r2 = rad2, $fn = 8);
        }
        translate(p2) sphere(r = rad2, $fn = 8);
    }
}

module louver_vent(w, h, depth = 12, slats = 5) {
    step = h / (slats + 1);
    for (i = [1 : slats]) {
        translate([0, 0, -h / 2 + i * step])
            rotate([25, 0, 0])
                cube([w, depth, 4], center = true);
    }
}
