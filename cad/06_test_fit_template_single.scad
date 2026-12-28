// =====================================================================
//  06_test_fit_template_single.scad - single-piece 2 mm front-panel template
//  Fits in one flat print (232.4 x 392 x 2 mm) on the Elegoo Neptune 4 Max.
//  Check real caliper measurements of the screen, bill acceptor, and coin
//  acceptor BEFORE starting the multi-hour faceplate or shell prints.
// =====================================================================
include <params.scad>

TPL_T = 2.0;

module label(txt, x, y, size = 6) {
    translate([x, y, TPL_T - 0.6]) linear_extrude(0.6 + EPS)
        text(txt, size = size, halign = "center", valign = "center", font = "Liberation Sans:style=Bold");
}

module template_single() {
    difference() {
        translate([FP_X0, 0, 0]) cube([FP_W, FP_FULL_LEN, TPL_T]);
        // bill body cutout
        translate([BILL_X - (BILL_BODY_W + 2*CLR)/2, ACC_L - (BILL_BODY_H + 2*CLR)/2, -1])
            cube([BILL_BODY_W + 2*CLR, BILL_BODY_H + 2*CLR, TPL_T + 2]);
        // coin body cutout + screw holes + reject slot
        translate([COIN_X - (COIN_BODY_W + 2*CLR)/2, ACC_L - (COIN_BODY_H + 2*CLR)/2, -1])
            cube([COIN_BODY_W + 2*CLR, COIN_BODY_H + 2*CLR, TPL_T + 2]);
        for (sx = [-1, 1], sy = [-1, 1])
            translate([COIN_X + sx*COIN_SCREW_DX/2, ACC_L + sy*COIN_SCREW_DZ/2, -1]) cylinder(d = M3_CLEAR, h = TPL_T + 2);
        translate([COIN_X, ACC_L - COIN_PLATE_H/2 - 12, -1])
            hull() for (sx = [-1, 1]) translate([sx*(COIN_REJECT_W - COIN_REJECT_H)/2, 0, 0])
                cylinder(d = COIN_REJECT_H + 2*CLR, h = TPL_T + 2);
        // LCD screen cutout + M2.5 mounting holes
        translate([CAB_W/2 - (LCD_VIEW_W + 2*CLR)/2, LCD_L_FULL - (LCD_VIEW_H + 2*CLR)/2, -1])
            cube([LCD_VIEW_W + 2*CLR, LCD_VIEW_H + 2*CLR, TPL_T + 2]);
        for (sx = [-1, 1], sy = [-1, 1])
            translate([CAB_W/2 + sx*LCD_HOLE_DX/2, LCD_L_FULL + sy*LCD_HOLE_DY/2, -1]) cylinder(d = M25_CLEAR, h = TPL_T + 2);
        // nameplate outline engraved
        translate([CAB_W/2 - NAME_W/2, NAME_L_FULL - NAME_H/2, TPL_T - 0.6]) difference() {
            linear_extrude(0.6 + EPS) rrect(NAME_W, NAME_H, 3);
            translate([1, 1, -EPS]) linear_extrude(0.6 + 3*EPS) offset(r = 2) offset(r = -2) square([NAME_W - 2, NAME_H - 2]);
        }
        // all 4 pairs of side-flange bolt holes
        for (s = FP_BOLT_S_ALL) for (x = [FP_X0 + 2, FP_X1 - 2])
            translate([x, s - FACE_S0, -1]) cylinder(d = M3_CLEAR, h = TPL_T + 2);
    }
    label("BILL", BILL_X, ACC_L, 7);
    label("COIN", COIN_X, ACC_L, 7);
    label("SCREEN", CAB_W/2, LCD_L_FULL, 7);
}
template_single();
