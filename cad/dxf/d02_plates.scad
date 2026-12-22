// D02 Under-Deck Washdown Belt — 6 Parametric 2D CNC/Laser Fabrication Plates (mm)
// Status boundary: simulation_only=true, manufacturing_release=false (concept study)
$fn = 24;

plate = "d02_side_chassis_plate";

module rounded_rect(w, h, r = 8) {
    offset(r = r) offset(delta = -r) square([w, h], center = true);
}

module d02_side_chassis_plate() {
    // 1350 x 232 mm, 6 mm 6061-T6 aluminum lower side skirt
    difference() {
        rounded_rect(1350, 232, 10);
        // Front & rear 6204-2RS drum bearing bores (Ø47 mm)
        translate([595, 28]) circle(d = 47);
        translate([-465, 28]) circle(d = 47);
        // Under-deck washdown sump service hatch cutout
        translate([80, -14]) rounded_rect(360, 118, 12);
        // Drawer bay slide-out aperture
        translate([-340, -34]) rounded_rect(310, 96, 8);
        // Perimeter M6 stanchion & foot mounting holes
        for (px = [-635, -340, 0, 340, 635], py = [-92, 92]) {
            translate([px, py]) circle(d = 6.5);
        }
    }
}

module d02_sump_drip_pan() {
    // 1260 x 648 mm, 2 mm 304 stainless sloped under-deck washdown pan blank
    difference() {
        rounded_rect(1260, 648, 8);
        // Rear Ø60 mm sealed graywater drain port
        translate([-420, 0]) circle(d = 60);
        // Four corner bend-relief notches & flange mounting holes
        for (sx = [-1, 1], sy = [-1, 1]) {
            translate([sx * 595, sy * 290]) circle(d = 6.5);
            translate([sx * 240, sy * 295]) circle(d = 6.5);
        }
        // Central under-deck tie-down inspection slot
        translate([160, 0]) rounded_rect(140, 42, 8);
    }
}

module d02_perforated_slat_profile() {
    // 560 x 35 mm, 14 mm POM-C drainage slat template (qty 29)
    difference() {
        rounded_rect(560, 35, 4);
        // Three longitudinal urine drainage channels
        for (px = [-180, 0, 180]) {
            translate([px, 0]) rounded_rect(122, 14, 5);
        }
        // End chain-link mounting bores
        for (sx = [-1, 1]) {
            translate([sx * 264, 0]) circle(d = 5.2);
        }
    }
}

module d02_scraper_blade_bar() {
    // 536 x 120 mm, 3 mm 304 stainless under-deck solid-waste scraper bar
    difference() {
        rounded_rect(536, 120, 6);
        // 6 silicone wiper-lip clamping holes along leading edge
        for (px = [-225, -135, -45, 45, 135, 225]) {
            translate([px, 38]) circle(d = 5.5);
        }
        // Side pivot shaft mounting slots
        for (sx = [-1, 1]) {
            translate([sx * 246, -24]) rounded_rect(18, 12, 4);
        }
    }
}

module d02_carbon_baffle_plate() {
    // 380 x 260 mm, 3 mm 5052 aluminum rear carbon plenum baffle
    difference() {
        rounded_rect(380, 260, 8);
        // Centered Ø188 mm 55 CFM centrifugal fan port
        circle(d = 188);
        // 4 fan flange bolt holes (110 mm radius)
        for (a = [45, 135, 225, 315]) {
            translate([112 * cos(a), 112 * sin(a)]) circle(d = 5.5);
        }
        // Perimeter chassis flange holes
        for (sx = [-1, 1], sy = [-1, 1]) {
            translate([sx * 168, sy * 108]) circle(d = 6.5);
        }
    }
}

module d02_splash_guard_panel() {
    // 1230 x 600 mm, 6 mm polycarbonate stepped side splash guard (600 rear -> 260 front)
    difference() {
        union() {
            // Rear 800 mm high leg-lift splash section (X = -615..+185, Y = -300..+300)
            translate([-215, 0]) rounded_rect(800, 600, 12);
            // Forward 430 mm low pinch-guard flank (X = +185..+615, Y = -300..-40)
            translate([400, -170]) rounded_rect(430, 260, 10);
        }
        // Bottom curb fastener slots
        for (px = [-540, -240, 60, 340, 560]) {
            translate([px, -276]) rounded_rect(22, 8, 3);
        }
        // Rear stanchion mounting holes
        for (py = [-120, 120, 260]) {
            translate([-592, py]) circle(d = 6.5);
        }
    }
}

if (plate == "d02_side_chassis_plate") d02_side_chassis_plate();
else if (plate == "d02_sump_drip_pan") d02_sump_drip_pan();
else if (plate == "d02_perforated_slat_profile") d02_perforated_slat_profile();
else if (plate == "d02_scraper_blade_bar") d02_scraper_blade_bar();
else if (plate == "d02_carbon_baffle_plate") d02_carbon_baffle_plate();
else if (plate == "d02_splash_guard_panel") d02_splash_guard_panel();
else {
    assert(false, str("Unknown D02 DXF plate: ", plate));
}
