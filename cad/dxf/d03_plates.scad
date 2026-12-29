// D03 Wall-Mount Fold-Away Apartment Station — 6 Parametric 2D CNC/Laser Plates (mm)
// Status boundary: simulation_only=true, manufacturing_release=false (concept study)
$fn = 24;

plate = "d03_wall_cabinet_side_panel";

module rounded_rect(w, h, r = 8) {
    offset(r = r) offset(delta = -r) square([w, h], center = true);
}

module d03_wall_cabinet_side_panel() {
    // 1280 x 280 mm, 18 mm marine-sealed Baltic birch wall-cabinet side panel (qty 2, 11 loops)
    difference() {
        rounded_rect(1280, 280, 10);
        // Upper carbon scrubber bay service cutout (aligned to Z=980 mm cabinet tower)
        translate([340, 24]) rounded_rect(310, 150, 10);
        // Lower electrical/utility routing access cutout
        translate([-240, 0]) rounded_rect(260, 120, 10);
        // Perimeter cabinet carcass joinery bores (clear of both cutouts)
        for (px = [-520, 0, 540], py = [-108, 108]) {
            translate([px, py]) circle(d = 6.5);
        }
        // Lower deck-hinge gusset M8 bolt bores
        translate([-488, 92]) circle(d = 8.4);
        translate([-440, 92]) circle(d = 8.4);
    }
}

module d03_french_cleat_wall_bar() {
    // 620 x 70 mm, 6 mm 6061-T6 wall-stud French-cleat mounting bar (qty 2, 9 loops)
    // Slotted lag-bolt pairs spaced at exact 406.4 mm (16 in) standard residential wood-stud centers
    difference() {
        rounded_rect(620, 70, 6);
        for (px = [-203.2, 203.2], py = [-16, 16]) {
            translate([px, py]) rounded_rect(24, 9.0, 4.0);
        }
        // Cabinet carcass anchor bolt bores
        for (px = [-275, -100, 100, 275]) {
            translate([px, 0]) circle(d = 6.5);
        }
    }
}

module d03_fold_deck_side_rail() {
    // 726 x 72 mm, 6 mm 6061-T6 hinged fold-down slat-deck side rail (qty 2, 9 loops)
    // Spans 3D X = -86..+640 mm ahead of stationary potty dock; hinges on Ø12 mm shaft at rear
    difference() {
        intersection() {
            rounded_rect(726, 72, 8);
            // Rear end rounded to R36 about the hinge, so it turns past the fixed rails
            union() {
                translate([-335, 0]) circle(r = 36, $fn = 96);
                translate([-335, -50]) square([800, 100]);
            }
        }
        // Rear Ø12 mm hardened deck hinge pivot shaft bore (3D X = -58, Z = 152 mm)
        translate([-335, 0]) circle(d = 12);
        // Twin Ø35 mm flanged bearing bores for compact slat-mill drum rollers (3D X = 22 & 562, Z = 149, 540 mm apart)
        translate([-255, -3]) circle(d = 35);
        translate([285, -3]) circle(d = 35);
        // M8 pin bore for the pull-type lift spring (3D X = 78, Z = 174)
        translate([-199, 22]) circle(d = 8.4);
        // Twin structural lightweighting pockets
        translate([-75, -4]) rounded_rect(180, 32, 8);
        translate([125, -4]) rounded_rect(180, 32, 8);
        // Front flip-down leveling-leg pivot (M8) & floor-latch detent bore (M6)
        translate([335, -12]) circle(d = 8.4);
        translate([335, 14]) circle(d = 6.5);
    }
}

module d03_relief_grate_compact() {
    // 464 x 200 mm, 3 mm 304 stainless compact rear relief grate (qty 1, 11 loops)
    difference() {
        rounded_rect(464, 200, 6);
        for (py = [-65, -39, -13, 13, 39, 65]) {
            translate([0, py]) rounded_rect(412, 16, 5);
        }
        for (sx = [-1, 1], sy = [-1, 1]) {
            translate([sx * 218, sy * 86]) circle(d = 6.2);
        }
    }
}

module d03_carbon_tower_baffle() {
    // 330 x 310 mm, 3 mm 5052-H32 upper cabinet carbon-tower intake baffle (qty 1, 10 loops)
    difference() {
        rounded_rect(330, 310, 8);
        // Central Ø204 mm 40 CFM radial impeller intake port (matches 3D port_r = 102 mm)
        circle(d = 204);
        // 4x M5 radial blower mounting bores on Ø234 mm BCD
        for (a = [45, 135, 225, 315]) {
            translate([117 * cos(a), 117 * sin(a)]) circle(d = 5.5);
        }
        // 4x corner cabinet seal flange bolt holes
        for (sx = [-1, 1], sy = [-1, 1]) {
            translate([sx * 145, sy * 135]) circle(d = 6.5);
        }
    }
}

module d03_splash_pane_and_wing() {
    // One 740 x 500 mm sheet of 6 mm clear polycarbonate per side (qty 2, 29 loops). A 3 mm slot at the hinge pin (3D X = -135)
    // parts it into the fixed rear pane and the wing that swings in. Seen from outside, front edge to the right.
    pin = -147.5;
    difference() {
        translate([(pin - 1.5 - 370) / 2, 0]) square([370 + pin - 1.5, 500], center = true);
        // Hinge leaf: M4 every 60 mm, 11.35 mm from the pin
        for (i = [0 : 7]) translate([pin - 11.35, -220 + 60 * i]) circle(d = 4.5);
        // M5 to the frame's bottom and top rails
        for (px = [-342.5, -242.5], py = [-236, 242]) translate([px, py]) circle(d = 5.5);
    }
    difference() {
        // The bottom edge steps up 115 mm ahead of the pin, to pass over the hoods and slats
        polygon([
            [pin + 1.5, -248.5], [pin + 115, -248.5], [pin + 127, -236], [370, -236], [370, 236], [356, 250], [pin + 1.5, 250]
        ]);
        for (i = [0 : 7]) translate([pin + 11.35, -220 + 60 * i]) circle(d = 4.5);
        // M4 to the edge tubes along the bottom and the front
        for (px = [-47.5, 82.5, 212.5, 342.5]) translate([px, -226]) circle(d = 4.5);
        for (py = [-120, 40, 200]) translate([360, py]) circle(d = 4.5);
    }
}

if (plate == "d03_wall_cabinet_side_panel") d03_wall_cabinet_side_panel();
else if (plate == "d03_french_cleat_wall_bar") d03_french_cleat_wall_bar();
else if (plate == "d03_fold_deck_side_rail") d03_fold_deck_side_rail();
else if (plate == "d03_relief_grate_compact") d03_relief_grate_compact();
else if (plate == "d03_carbon_tower_baffle") d03_carbon_tower_baffle();
else if (plate == "d03_splash_pane_and_wing") d03_splash_pane_and_wing();
else {
    assert(false, str("Unknown D03 DXF plate: ", plate));
}
