// =====================================================================
//  01_base_tray.scad - sturdy base tray
//  Rubber-foot recesses, 12V PSU pocket with vent slots + cable exit notch,
//  removable coin bin area, bill drop floor guide, M3 insert bosses for the
//  lower shell, rear-door tab pockets. Print floor-down, no supports.
// =====================================================================
include <params.scad>

RIM_H     = BASE_H - FLOOR_T;         // rim height above the floor
FOOT_D    = 14;                       // rubber foot recess diameter  // MEASURE WITH CALIPERS
FOOT_DEPTH= 1.6;
PSU_X0    = 8;   PSU_Y0 = CAB_D - WALL - 3 - PSU_D - 6;   // PSU pocket, back-left
COIN_X0   = 132; COIN_X1 = CAB_W - WALL - 3;              // coin bin area, back-right
BIN_Y0    = 128;
BOSS      = 11;                       // insert boss size

module foot_recesses() {
    for (x = [18, CAB_W - 18], y = [22, CAB_D - 18])
        translate([x, y, -EPS]) cylinder(d = FOOT_D, h = FOOT_DEPTH + EPS);
}

module psu_pocket() {
    w = PSU_W + 6; d = PSU_D + 6;
    translate([PSU_X0, PSU_Y0, FLOOR_T - EPS])
        difference() {
            cube([w, d, 12]);
            translate([2.5, 2.5, 2.5]) cube([w - 5, d - 5, 12]);
            // cable exit notch toward the back wall
            translate([w/2 - 6, d - 4, 5]) cube([12, 6, 12]);
        }
}

module psu_vents() {   // slots through the floor under the PSU
    w = PSU_W + 6; d = PSU_D + 6;
    for (i = [0:5])
        translate([PSU_X0 + 10 + i * (w - 20) / 5 - 1.5, PSU_Y0 + 8, -EPS])
            cube([3, d - 16, FLOOR_T + 2*EPS]);
}

module coin_bin_rails() {  // low rails that locate a removable coin cup
    translate([COIN_X0, BIN_Y0, FLOOR_T - EPS])
    difference() {
        cube([COIN_X1 - COIN_X0, CAB_D - WALL - 3 - BIN_Y0, 8]);
        translate([2.5, 2.5, -EPS]) cube([COIN_X1 - COIN_X0 - 5, CAB_D - WALL - 3 - BIN_Y0 - 2.5, 9]);
        translate([-1, (CAB_D - WALL - 3 - BIN_Y0)/2 - 8, 3]) cube([4, 16, 9]); // finger notch
    }
}

module bill_floor_guide() {  // rails guiding the bill drop bin under the bill acceptor
    x0 = BILL_X - BILL_BEZEL_W/2 - 8; x1 = BILL_X + BILL_BEZEL_W/2 + 14;
    translate([x0, 118, FLOOR_T - EPS]) cube([2.5, CAB_D - WALL - 3 - 118, 8]);
    translate([x1, 118, FLOOR_T - EPS]) cube([2.5, CAB_D - WALL - 3 - 118, 8]);
    translate([x0, 118, FLOOR_T - EPS]) cube([x1 - x0 + 2.5, 2.5, 8]);
}

module insert_bosses() {
    // side bosses (lower shell bolts come in horizontally through the side walls)
    for (y = [70, 205]) for (x = [WALL, CAB_W - WALL - BOSS])
        translate([x, y - BOSS/2, FLOOR_T - EPS]) cube([BOSS, BOSS, RIM_H + EPS]);
    // back bosses
    for (x = [60, 180])
        translate([x - BOSS/2, CAB_D - WALL - BOSS, FLOOR_T - EPS]) cube([BOSS, BOSS, RIM_H + EPS]);
}

module rim_clearance_holes() {
    // M3 clearance holes through the rim (+boss) so bolts reach the inserts in the lower-shell skirt
    for (y = [70, 205]) {
        translate([-EPS, y, FLOOR_T + RIM_H/2]) rotate([0, 90, 0]) cylinder(d = M3_CLEAR, h = WALL + BOSS + 1);
        translate([CAB_W + EPS, y, FLOOR_T + RIM_H/2]) rotate([0, -90, 0]) cylinder(d = M3_CLEAR, h = WALL + BOSS + 1);
    }
    for (x = [60, 180])
        translate([x, CAB_D + EPS, FLOOR_T + RIM_H/2]) rotate([90, 0, 0]) cylinder(d = M3_CLEAR, h = WALL + BOSS + 1);
}

module door_tab_pockets() {  // pockets in the back rim top for the rear service door bottom tabs
    for (x = [CAB_W/2 - 50, CAB_W/2 + 50])
        translate([x - 7 - FIT, CAB_D - WALL - EPS, BASE_H - 4]) cube([14 + 2*FIT, WALL + 2*EPS, 4 + EPS]);
}

module cable_exit() {  // notch in the back rim for the 12V DC lead (mains stays outside)
    translate([PSU_X0 + (PSU_W + 6)/2 - 5, CAB_D - WALL - EPS, BASE_H - 8]) cube([10, WALL + 2*EPS, 8 + EPS]);
}

// Clearance channel for the shell skirt and its insert bosses.
module skirt_clearance() {
    outer = WALL + FIT - FIT;
    inner = WALL + FIT + SKIRT_T + FIT;
    z0 = FLOOR_T + 1 - FIT;
    h = BASE_H - z0 + 1;
    difference() {
        translate([outer, outer, z0]) cube([CAB_W - 2*outer, CAB_D - 2*outer, h]);
        translate([inner, inner, z0 - 1]) cube([CAB_W - 2*inner, CAB_D - 2*inner, h + 2]);
    }
    b = WALL + FIT + 8 + FIT;
    for (y = [70, 205]) {
        translate([outer, y - 6 - FIT, z0]) cube([b - outer, 12 + 2*FIT, h]);
        translate([CAB_W - b, y - 6 - FIT, z0]) cube([b - outer, 12 + 2*FIT, h]);
    }
    for (x = [60, 180])
        translate([x - 6 - FIT, CAB_D - b, z0]) cube([12 + 2*FIT, b - outer, h]);
}

module base_tray() {
    difference() {
        union() {
            difference() {
                cube([CAB_W, CAB_D, BASE_H]);
                translate([WALL, WALL, FLOOR_T]) cube([CAB_W - 2*WALL, CAB_D - 2*WALL, BASE_H]);
            }
            psu_pocket();
            coin_bin_rails();
            bill_floor_guide();
            insert_bosses();
        }
        foot_recesses();
        psu_vents();
        rim_clearance_holes();
        cable_exit();
        door_tab_pockets();
        skirt_clearance();
        // Extend door-tab pockets inward to match the 4 mm rear door.
        for (x = [CAB_W/2 - 50, CAB_W/2 + 50])
            translate([x - 7 - FIT, CAB_D - DOOR_T - FIT, BASE_H - 4])
                cube([14 + 2*FIT, DOOR_T + FIT + EPS, 4 + EPS]);
    }
}

base_tray();
