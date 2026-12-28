// =====================================================================
//  03_front_faceplate_single.scad - single-piece 18 deg tilted front bezel
//  Full 392 mm sloped front in one seamless print for the Elegoo Neptune 4 Max
//  (420 x 420 mm bed). No mid-panel lip, groove, or rear splice tabs needed.
//  Local print coordinates: X = width (232.4 mm), Y = length along slope
//  (392 mm, align along Y-axis on the bed-slinger), Z = 0 on OUTER face.
// =====================================================================
include <params.scad>

FLANGE_T = 4.0;
FLANGE_H = 12.0;
SPK_L    = FP_LOWER_LEN - 14;

module side_flanges(len) {
    for (x = [FP_X0, FP_X1 - FLANGE_T])
        translate([x, 0, FACE_T - EPS]) cube([FLANGE_T, len, FLANGE_H]);
}
FP_BOSS_T = 9;
module side_flange_bosses() {
    for (s = FP_BOLT_S_ALL) {
        y = s - FACE_S0;
        translate([FP_X0, y - 6, FACE_T - EPS]) cube([FP_BOSS_T, 12, FLANGE_H]);
        translate([FP_X1 - FP_BOSS_T, y - 6, FACE_T - EPS]) cube([FP_BOSS_T, 12, FLANGE_H]);
    }
}
// Heat-set inserts are installed from the outer edges of the faceplate.
module side_flange_holes(bolt_local) {
    for (y = bolt_local) {
        translate([FP_X0 - EPS, y, FACE_T + FLANGE_H/2]) rotate([0, 90, 0]) cylinder(d = INSERT_D, h = FP_BOSS_T + 2*EPS);
        translate([FP_X1 + EPS, y, FACE_T + FLANGE_H/2]) rotate([0, -90, 0]) cylinder(d = INSERT_D, h = FP_BOSS_T + 2*EPS);
    }
}

module bill_features() {
    translate([BILL_X - (BILL_BODY_W + 2*CLR)/2, ACC_L - (BILL_BODY_H + 2*CLR)/2, -1])
        cube([BILL_BODY_W + 2*CLR, BILL_BODY_H + 2*CLR, FACE_T + 2]);
}
module bill_screw_tabs() {
    for (sx = [-1, 1])
        translate([BILL_X + sx*(BILL_BODY_W/2 + CLR) - (sx < 0 ? 9 : 0), ACC_L - 36, FACE_T - EPS])
            cube([9, 72, 6]);
}
module bill_screw_inserts() {
    for (sx = [-1, 1]) for (dy = [-30, 30])
        translate([BILL_X + sx*(BILL_BODY_W/2 + CLR + 4.5), ACC_L + dy, FACE_T + 6 + EPS]) bore_down(INSERT_D, INSERT_L);
}

module coin_features() {
    translate([COIN_X - (COIN_BODY_W + 2*CLR)/2, ACC_L - (COIN_BODY_H + 2*CLR)/2, -1])
        cube([COIN_BODY_W + 2*CLR, COIN_BODY_H + 2*CLR, FACE_T + 2]);
    for (sx = [-1, 1]) for (sy = [-1, 1])
        translate([COIN_X + sx*COIN_SCREW_DX/2, ACC_L + sy*COIN_SCREW_DZ/2, -1])
            cylinder(d = M3_CLEAR, h = FACE_T + 2);
    translate([COIN_X, ACC_L - COIN_PLATE_H/2 - 12, -1])
        hull() {
            translate([-(COIN_REJECT_W - COIN_REJECT_H)/2, 0, 0]) cylinder(d = COIN_REJECT_H + 2*CLR, h = FACE_T + 2);
            translate([ (COIN_REJECT_W - COIN_REJECT_H)/2, 0, 0]) cylinder(d = COIN_REJECT_H + 2*CLR, h = FACE_T + 2);
        }
}
module coin_screw_tabs() {
    for (sx = [-1, 1]) for (sy = [-1, 1])
        translate([COIN_X + sx*COIN_SCREW_DX/2, ACC_L + sy*COIN_SCREW_DZ/2, FACE_T - EPS])
            cylinder(d = 7, h = 4);
}
module coin_screw_inserts() {
    for (sx = [-1, 1]) for (sy = [-1, 1])
        translate([COIN_X + sx*COIN_SCREW_DX/2, ACC_L + sy*COIN_SCREW_DZ/2, FACE_T + 4 + EPS]) bore_down(INSERT_D, 3.5);
}

module speaker_grille() {
    n = 5;
    for (i = [0:n-1])
        translate([CAB_W/2, SPK_L - SPK_H/2 + 3 + i * (SPK_H - 6)/(n-1), -1])
            hull() for (sx = [-1, 1]) translate([sx*(SPK_W/2 - 2), 0, 0]) cylinder(d = 3.2, h = FACE_T + 2);
}
module speaker_posts() {
    for (sx = [-1, 1])
        translate([CAB_W/2 + sx*(SPK_W/2 + 4), SPK_L, FACE_T - EPS]) cylinder(d = 7, h = 5);
}

module lcd_features() {
    translate([CAB_W/2 - (LCD_VIEW_W + 2*CLR)/2, LCD_L_FULL - (LCD_VIEW_H + 2*CLR)/2, -1])
        cube([LCD_VIEW_W + 2*CLR, LCD_VIEW_H + 2*CLR, FACE_T + 2]);
}
module lcd_standoffs() {
    for (sx = [-1, 1], sy = [-1, 1])
        translate([CAB_W/2 + sx*LCD_HOLE_DX/2, LCD_L_FULL + sy*LCD_HOLE_DY/2, FACE_T - EPS])
            cylinder(d = LCD_STANDOFF_D, h = LCD_STANDOFF_H + EPS);
}
module lcd_standoff_holes() {
    for (sx = [-1, 1], sy = [-1, 1])
        translate([CAB_W/2 + sx*LCD_HOLE_DX/2, LCD_L_FULL + sy*LCD_HOLE_DY/2, -1])
            cylinder(d = M25_CLEAR, h = FACE_T + LCD_STANDOFF_H + 2);
}

module name_pocket() {
    translate([CAB_W/2 - (NAME_W + 2*CLR)/2, NAME_L_FULL - (NAME_H + 2*CLR)/2, -EPS])
        linear_extrude(NAME_POCKET + EPS) rrect(NAME_W + 2*CLR, NAME_H + 2*CLR, 3);
}
module name_screw_holes() {
    for (sx = [-1, 1])
        translate([CAB_W/2 + sx*(NAME_W/2 - 6), NAME_L_FULL, -1]) cylinder(d = M3_CLEAR, h = FACE_T + 2);
}

module faceplate_untrimmed() {
    difference() {
        union() {
            translate([FP_X0, 0, 0]) cube([FP_W, FP_FULL_LEN, FACE_T]);
            side_flanges(FP_FULL_LEN);
            side_flange_bosses();
            bill_screw_tabs();
            coin_screw_tabs();
            speaker_posts();
            lcd_standoffs();
        }
        side_flange_holes([for (s = FP_BOLT_S_ALL) s - FACE_S0]);
        bill_features();
        bill_screw_inserts();
        coin_features();
        coin_screw_inserts();
        speaker_grille();
        lcd_features();
        lcd_standoff_holes();
        name_pocket();
        name_screw_holes();
    }
}
// Inverse of face_place(FACE_S0).
module assembly_to_face() {
    multmatrix([
        [1, 0, 0, 0],
        [0, sin(TILT), cos(TILT), -cos(TILT)*BASE_H],
        [0, cos(TILT), -sin(TILT), sin(TILT)*BASE_H],
        [0, 0, 0, 1]
    ]) children();
}

// Trim the ends so the faceplate clears the base and the top of the shell.
module faceplate_single() {
    difference() {
        faceplate_untrimmed();
        assembly_to_face() translate([-100, -100, BASE_H + 0.2 - 1000]) cube([1000, 1000, 1000]);
        intersection() {
            translate([-100, -100, FACE_T]) cube([1000, 1000, 1000]);
            assembly_to_face() translate([-100, -100, Z_TOP - TOP_T - 0.3]) cube([1000, 1000, 1000]);
        }
    }
}

faceplate_single();
