// =====================================================================
//  05_electronics_shelf.scad - internal shelf that keeps the electronics
//  ABOVE the cash vault so loose coins can never short the Raspberry Pi.
//  Rests on the ledges inside 03_shell_upper and is held by 4 M3 bolts
//  going DOWN into heat-set inserts in those ledges.
//  - Raspberry Pi 5/4 M2.5 mounting pattern (4 holes) on the left
//  - 4-channel PC817 optocoupler board mounting pattern on the right
//  - rounded cable pass-through notch at the front edge
//  Print flat, bottom face down. No supports.
// =====================================================================
include <params.scad>

SH_X0 = WALL + FIT;                 // shelf sits between the side walls
SH_X1 = CAB_W - WALL - FIT;
SH_Y0 = SHELF_Y0;
SH_Y1 = CAB_D - WALL - FIT;
PI_CX = 62;  PI_CY = 192;           // Pi centre
OPT_CX = 176; OPT_CY = 192;         // optocoupler board centre
OPT_DX = 60;  OPT_DY = 30;          // optocoupler board hole spacing   // MEASURE WITH CALIPERS
CABLE_R = 15;                       // rounded cable pass-through notch radius

module shelf_plate() {
    translate([SH_X0, SH_Y0, 0]) linear_extrude(SHELF_T) offset(r = 4) offset(r = -4)
        square([SH_X1 - SH_X0, SH_Y1 - SH_Y0]);
}
module ledge_bolt_holes() {  // align with shelf_ledge_inserts() in 03_shell_upper
    for (y = [SHELF_Y0 + 20, CAB_D - 30]) for (x = [WALL + LEDGE_W/2, CAB_W - WALL - LEDGE_W/2])
        translate([x, y, -1]) cylinder(d = M3_CLEAR, h = SHELF_T + 2);
}
module pi_holes() {
    for (sx = [-1, 1], sy = [-1, 1])
        translate([PI_CX + sx*PI_HOLE_DX/2, PI_CY + sy*PI_HOLE_DY/2, -1]) cylinder(d = M25_CLEAR, h = SHELF_T + 2);
}
module opto_holes() {
    for (sx = [-1, 1], sy = [-1, 1])
        translate([OPT_CX + sx*OPT_DX/2, OPT_CY + sy*OPT_DY/2, -1]) cylinder(d = M3_CLEAR, h = SHELF_T + 2);
}
module cable_notch() {  // rounded notch open at the front edge, centred
    translate([CAB_W/2, SH_Y0, -1]) cylinder(r = CABLE_R, h = SHELF_T + 2);
}
module vent_slots() {  // airflow slots near the back edge
    for (i = [0:4])
        translate([CAB_W/2 - 30 + i*14, SH_Y1 - 20, -1]) hull() {
            cylinder(d = 4, h = SHELF_T + 2); translate([0, 10, 0]) cylinder(d = 4, h = SHELF_T + 2);
        }
}
module electronics_shelf() {
    difference() {
        shelf_plate();
        ledge_bolt_holes();
        pi_holes();
        opto_holes();
        cable_notch();
        vent_slots();
    }
}
electronics_shelf();
