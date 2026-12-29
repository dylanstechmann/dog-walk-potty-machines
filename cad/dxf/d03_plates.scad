// D03 Wall-Mount Fold-Away Apartment Station — 8 Parametric 2D CNC/Laser Plates (mm)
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
    // 726 x 72 mm, 6 mm 6061-T6 hinged fold-down slat-deck side rail (qty 2, 11 loops)
    // Spans 3D X = -86..+640 mm ahead of stationary potty dock; hinges on Ø12 mm shaft at rear
    // The belt's rollers run in d03_belt_side_plate, which rests on switches inside these rails.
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
        // M5 pairs for the angles under the belt's deck switches (3D X = 60 & 520, Z = 127)
        for (px = [-217, 243], dx = [-6, 6]) {
            translate([px + dx, -25]) circle(d = 5.5);
        }
        // M8 pin bore for the pull-type lift spring (3D X = 78, Z = 177)
        translate([-199, 25]) circle(d = 8.4);
        // Twin structural lightweighting pockets
        translate([-75, -4]) rounded_rect(180, 32, 8);
        translate([125, -4]) rounded_rect(180, 32, 8);
        // Front flip-down leveling-leg pivot (M8) & floor-latch detent bore (M6)
        translate([335, -12]) circle(d = 8.4);
        translate([335, 14]) circle(d = 6.5);
    }
}

module d03_belt_side_plate() {
    // 592 x 84 mm, 6 mm 6061-T6 side plate of the sprung belt (qty 2, 13 loops), drawn about X = 292, Z = 150 mm
    // It carries both rollers and both hoods. Blocks on its outside rest on two deck switches in the folding deck.
    difference() {
        union() {
            rounded_rect(592, 68, 4);
            // Tab up to the front hood (3D X = 566..582)
            translate([282, 36]) square([16, 28], center = true);
        }
        // Ø35 mm unilateral ISO 286 H7 bores for the rollers' 6202-2RS bearings, 540 mm apart (3D X = 22 & 562, Z = 149)
        for (sx = [-1, 1]) translate([sx * 270, -1]) circle(d = 35);
        // M5 pairs for the blocks over the switches (3D X = 60 & 520, Z = 177) and for the rear hood's (X = 14, Z = 176)
        for (px = [-232, 228], dx = [-6, 6]) translate([px + dx, 27]) circle(d = 5.5);
        for (px = [-283, -273]) translate([px, 26]) circle(d = 5.5);
        // M5 for the front hood
        translate([282, 43]) circle(d = 5.5);
        // M5 for the 8 mm POM-C track on its inner face
        for (px = [-120, 0, 120]) translate([px, -24]) circle(d = 5.5);
    }
}

module d03_dock_tray() {
    // 552 x 232 mm, 3 mm 304 stainless tray that carries the relief grate (qty 1, 7 loops), drawn about X = -240 mm
    // It fills the space around the grate and rests on four deck switches.
    difference() {
        rounded_rect(552, 232, 6);
        // Window under the grate's slots (3D X = -326..-154) and slot for the spray (3D X = -140..-128)
        rounded_rect(428, 172, 10);
        translate([0, 106]) rounded_rect(488, 12, 4);
        // M6 for the grate's four dowels
        for (sx = [-1, 1], sy = [-1, 1]) translate([sx * 218, sy * 86]) circle(d = 6.2);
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
else if (plate == "d03_belt_side_plate") d03_belt_side_plate();
else if (plate == "d03_dock_tray") d03_dock_tray();
else if (plate == "d03_relief_grate_compact") d03_relief_grate_compact();
else if (plate == "d03_carbon_tower_baffle") d03_carbon_tower_baffle();
else if (plate == "d03_splash_pane_and_wing") d03_splash_pane_and_wing();
else {
    assert(false, str("Unknown D03 DXF plate: ", plate));
}
