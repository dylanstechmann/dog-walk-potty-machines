// D02 Under-Deck Washdown Belt — 7 Parametric 2D CNC/Laser Fabrication Plates (mm)
// Status boundary: simulation_only=true, manufacturing_release=false (concept study)
$fn = 24;

plate = "d02_side_chassis_plate";

module rounded_rect(w, h, r = 8) {
    offset(r = r) offset(delta = -r) square([w, h], center = true);
}

module d02_side_chassis_plate() {
    // 1350 x 232 mm, 6 mm 6061-T6 aluminum lower side skirt (qty 2, 17 loops), drawn about Z = 140 mm
    // The belt's rollers run in d02_belt_side_plate instead.
    difference() {
        rounded_rect(1350, 232, 10);
        // M5 pairs for the angles under the belt's deck switches (3D Z = 139)
        for (px = [-420, 550], dx = [-6, 6]) {
            translate([px + dx, -1]) circle(d = 5.5);
        }
        // Under-deck washdown sump service hatch cutout (X = -40..+280, Y = -70..+42)
        translate([120, -14]) rounded_rect(320, 112, 12);
        // Rev C: Drawer bay slide-out aperture (X = -495..-185, Y = -106..-22 -> Z = 34..118 mm for Z = 36..116 drawer)
        translate([-340, -64]) rounded_rect(310, 84, 8);
        // Perimeter M6 stanchion & foot mounting holes cleanly outside all bores & cutouts
        for (px = [-635, -390, -145, 340, 550]) {
            translate([px, 98]) circle(d = 6.5);
        }
        for (px = [-635, -525, -145, 340, 635]) {
            translate([px, -98]) circle(d = 6.5);
        }
    }
}

module d02_belt_side_plate() {
    // 1182 x 143.5 mm, 6 mm 6061-T6 side plate of the sprung belt (qty 2, 12 loops), drawn about X = 65, Z = 218 mm
    // It carries both rollers, the crossbars under the slats, both hoods and the scraper. Its lower edge rests on two deck
    // switches.
    difference() {
        union() {
            rounded_rect(1182, 68, 4);
            // Tabs up to the hoods, and one down to the scraper's shaft (3D X = -340)
            for (sx = [-1, 1]) translate([sx * 571, 30.75]) square([40, 33.5], center = true);
            translate([-405, -62]) rounded_rect(50, 68, 6);
        }
        for (sx = [-1, 1]) {
            // Ø47 mm unilateral ISO 286 H7 bores for the rollers' 6204-2RS bearings, 1118 mm apart (3D X = -494 & 624, Z = 217)
            translate([sx * 559, -1]) circle(d = 47);
            // M6 into the ends of the crossbars (3D X = -420 & 550, Z = 234)
            translate([sx * 485, 16]) circle(d = 6.5);
            // M5 for the hoods
            translate([sx * 571, 41]) circle(d = 5.5);
        }
        // Ø24 mm scraper shaft, sliding fit (3D Z = 146)
        translate([-405, -72]) circle(d = 24.5);
        // M5 for the 10 mm POM-C track on its inner face
        for (px = [-360, -120, 120, 360]) translate([px, 24]) circle(d = 5.5);
    }
}

module d02_sump_drip_pan() {
    // 1260 x 648 mm, 2 mm 304 stainless sloped under-deck washdown pan blank (11 loops)
    difference() {
        rounded_rect(1260, 648, 8);
        // Rear Ø60 mm sealed graywater drain port
        translate([-420, 0]) circle(d = 60);
        // Perimeter flange mounting holes
        for (sx = [-1, 1], sy = [-1, 1]) {
            translate([sx * 595, sy * 290]) circle(d = 6.5);
            translate([sx * 240, sy * 295]) circle(d = 6.5);
        }
        // Central under-deck tie-down inspection slot
        translate([160, 0]) rounded_rect(140, 42, 8);
    }
}

module d02_perforated_slat_profile() {
    // 560 x 35 mm, 14 mm POM-C drainage slat template (6 loops)
    difference() {
        rounded_rect(560, 35, 4);
        for (px = [-180, 0, 180]) {
            translate([px, 0]) rounded_rect(122, 14, 5);
        }
        for (sx = [-1, 1]) {
            translate([sx * 264, 0]) circle(d = 5.2);
        }
    }
}

module d02_scraper_blade_bar() {
    // 536 x 120 mm, 3 mm 304 stainless under-deck solid-waste scraper bar (9 loops)
    difference() {
        rounded_rect(536, 120, 6);
        for (px = [-225, -135, -45, 45, 135, 225]) {
            translate([px, 38]) circle(d = 5.5);
        }
        for (sx = [-1, 1]) {
            translate([sx * 246, -24]) rounded_rect(18, 12, 4);
        }
    }
}

module d02_carbon_baffle_plate() {
    // 380 x 260 mm, 3 mm 5052 aluminum rear carbon plenum baffle (10 loops)
    difference() {
        rounded_rect(380, 260, 8);
        circle(d = 188);
        for (a = [45, 135, 225, 315]) {
            translate([112 * cos(a), 112 * sin(a)]) circle(d = 5.5);
        }
        for (sx = [-1, 1], sy = [-1, 1]) {
            translate([sx * 168, sy * 108]) circle(d = 6.5);
        }
    }
}

module d02_splash_guard_panel() {
    // 1136 x 600 mm, 6 mm polycarbonate stepped side splash guard (9 loops, flat bottom edge)
    // Rear tall section 706 x 600 mm + forward low section 430 x 260 mm matching Wave 19 3D d02_safety_guard (X = -546..+590)
    difference() {
        offset(r = 10) offset(delta = -10)
            polygon(points = [
                [-568, -300],
                [ 568, -300],
                [ 568,  -40],
                [ 138,  -40],
                [ 138,  300],
                [-568,  300]
            ]);
        // Bottom curb fastener slots
        for (px = [-490, -245, 0, 245, 490]) {
            translate([px, -276]) rounded_rect(22, 8, 3);
        }
        // Rear corner-frame mounting holes
        for (py = [-120, 120, 260]) {
            translate([-545, py]) circle(d = 6.5);
        }
    }
}

if (plate == "d02_side_chassis_plate") d02_side_chassis_plate();
else if (plate == "d02_belt_side_plate") d02_belt_side_plate();
else if (plate == "d02_sump_drip_pan") d02_sump_drip_pan();
else if (plate == "d02_perforated_slat_profile") d02_perforated_slat_profile();
else if (plate == "d02_scraper_blade_bar") d02_scraper_blade_bar();
else if (plate == "d02_carbon_baffle_plate") d02_carbon_baffle_plate();
else if (plate == "d02_splash_guard_panel") d02_splash_guard_panel();
else {
    assert(false, str("Unknown D02 DXF plate: ", plate));
}
