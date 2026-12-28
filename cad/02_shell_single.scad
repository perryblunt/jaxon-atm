// =====================================================================
//  02_shell_single.scad - single-piece back/side body + top plate
//  Sized for the Elegoo Neptune 4 Max (420 x 420 x 480 mm build volume).
//  Combines the lower and upper shells into one seamless body (~240 x 236 x 373 mm)
//  with no mid-height tongue/groove or seam bolt tabs.
//  Print: upright (bottom skirt down) with a 5 mm brim; orient longest
//  flat face along the Y-axis on the bed-slinger to reduce ringing.
// =====================================================================
include <params.scad>

SKIRT_TOP = BASE_H;
SKIRT_BOT = FLOOR_T + 1.0;

module shell_outer() {
    difference() {
        body_wedge(BASE_H, Z_TOP);
        // hollow interior, leaving side/back walls and the top plate
        translate([WALL, -1, BASE_H - 1])
            difference() {
                cube([CAB_W - 2*WALL, CAB_D - WALL + 1, Z_TOP - TOP_T - BASE_H + 1]);
                outside_face_backplane(WALL / cos(TILT) - EPS);
            }
    }
}

module skirt() {
    difference() {
        translate([WALL + FIT, WALL + FIT, SKIRT_BOT])
            cube([CAB_W - 2*(WALL + FIT), CAB_D - 2*(WALL + FIT), SKIRT_TOP - SKIRT_BOT + EPS]);
        translate([WALL + FIT + SKIRT_T, WALL + FIT + SKIRT_T, SKIRT_BOT - 1])
            cube([CAB_W - 2*(WALL + FIT + SKIRT_T), CAB_D - 2*(WALL + FIT + SKIRT_T), SKIRT_TOP - SKIRT_BOT + 3]);
    }
}

// Extra material behind the skirt for M3 heat-set inserts.
module skirt_bosses() {
    inner = WALL + FIT + SKIRT_T;
    for (y = [70, 205]) {
        translate([inner - EPS, y - 6, SKIRT_BOT]) cube([4 + EPS, 12, SKIRT_TOP - SKIRT_BOT]);
        translate([CAB_W - inner - 4, y - 6, SKIRT_BOT]) cube([4 + EPS, 12, SKIRT_TOP - SKIRT_BOT]);
    }
    for (x = [60, 180])
        translate([x - 6, CAB_D - inner - 4, SKIRT_BOT]) cube([12, 4 + EPS, SKIRT_TOP - SKIRT_BOT]);
}

// Join the inset skirt to the outer shell walls along the sides and back.
module skirt_connector() {
    outer = WALL + FIT;
    inner = WALL + FIT + SKIRT_T;
    difference() {
        union() {
            // Left side
            translate([0, 0, BASE_H]) cube([inner, CAB_D, 3]);
            translate([outer, outer, BASE_H - 0.2]) cube([SKIRT_T, CAB_D - 2*outer, 0.4]);
            // Right side
            translate([CAB_W - inner, 0, BASE_H]) cube([inner, CAB_D, 3]);
            translate([CAB_W - inner, outer, BASE_H - 0.2]) cube([SKIRT_T, CAB_D - 2*outer, 0.4]);
            // Back
            translate([0, CAB_D - inner, BASE_H]) cube([CAB_W, inner, 3]);
            translate([outer, CAB_D - inner, BASE_H - 0.2]) cube([CAB_W - 2*outer, SKIRT_T, 0.4]);
        }
        outside_face_backplane();
        // Clear the faceplate and its rear side flanges.
        face_place(FACE_S0)
            translate([-10, -30, -30])
                cube([CAB_W + 20, FP_FULL_LEN + 60, 30 + FACE_T + 12 + 0.5]);
    }
}

module skirt_inserts() {
    z = FLOOR_T + (BASE_H - FLOOR_T)/2;
    for (y = [70, 205]) {
        translate([-EPS, y, z]) rotate([0, 90, 0]) cylinder(d = INSERT_D, h = WALL + FIT + SKIRT_T + 4 + 0.5);
        translate([CAB_W + EPS, y, z]) rotate([0, -90, 0]) cylinder(d = INSERT_D, h = WALL + FIT + SKIRT_T + 4 + 0.5);
    }
    for (x = [60, 180])
        translate([x, CAB_D + EPS, z]) rotate([90, 0, 0]) cylinder(d = INSERT_D, h = WALL + FIT + SKIRT_T + 4 + 0.5);
}

// Rear service door: full-size outer opening, with an internal retaining frame.
// The door is inserted from outside and rests against this frame.
module rear_door_frame() {
    x0 = (CAB_W - DOOR_W)/2;
    inner_y = CAB_D - DOOR_T;          // inside face of the door
    z0 = BASE_H + 0.3;
    z1 = DOOR_Z0 + DOOR_H + 12;
    difference() {
        union() {
            translate([x0 - 12, inner_y - 8, z0])
                cube([DOOR_W + 24, 8, z1 - z0]);
            // Connect the frame to the back wall around the door opening.
            difference() {
                translate([x0 - 12, inner_y - EPS, z0])
                    cube([DOOR_W + 24, CAB_D - WALL - inner_y + 2*EPS, z1 - z0]);
                translate([x0 - 6, inner_y - 1, DOOR_Z0 - 6])
                    cube([DOOR_W + 12, WALL + 2, DOOR_H + 12]);
            }
        }
        translate([x0, inner_y - 9, DOOR_Z0])
            cube([DOOR_W, 12, DOOR_H]);
    }
}

module rear_door_cut() {
    x0 = (CAB_W - DOOR_W)/2;
    translate([x0 - 6, CAB_D - DOOR_T, DOOR_Z0 - 6])
        cube([DOOR_W + 12, DOOR_T + 1, DOOR_H + 12]);
    // Slots for the door's bottom alignment tabs.
    for (x = [CAB_W/2 - 50, CAB_W/2 + 50])
        translate([x - 7 - FIT, CAB_D - DOOR_T - FIT, BASE_H - 4])
            cube([14 + 2*FIT, DOOR_T + FIT + 1, DOOR_Z0 - 6 - BASE_H + 4 + EPS]);
}

module rear_door_inserts() {
    x0 = (CAB_W - DOOR_W)/2;
    for (x = [x0 - 3, x0 + DOOR_W + 3]) for (z = [DOOR_Z0 + 20, DOOR_Z0 + DOOR_H - 20])
        translate([x, CAB_D - DOOR_T + EPS, z])
            rotate([90, 0, 0]) cylinder(d = INSERT_D, h = INSERT_L + EPS);
}

// Electronics shelf ledges (shelf slides in from the front, rests on ledges, 2 screws per side)
module shelf_ledges() {
    for (x = [WALL - EPS, CAB_W - WALL - LEDGE_W + EPS])
        translate([x, SHELF_Y0, SHELF_Z - SHELF_T - 9]) cube([LEDGE_W, CAB_D - WALL - SHELF_Y0 + EPS, 9]);
    translate([WALL - EPS, CAB_D - WALL - LEDGE_W + EPS, SHELF_Z - SHELF_T - 9]) cube([CAB_W - 2*WALL + 2*EPS, LEDGE_W, 9]);
}
module shelf_ledge_inserts() {
    for (y = [SHELF_Y0 + 20, CAB_D - 30]) for (x = [WALL + LEDGE_W/2, CAB_W - WALL - LEDGE_W/2])
        translate([x, y, SHELF_Z - SHELF_T - INSERT_L]) cylinder(d = INSERT_D, h = INSERT_L + EPS);
}

// Top vents
module top_vents() {
    for (i = [0:5])
        translate([CAB_W/2 - 45 + i*16, CAB_D - 60, Z_TOP - TOP_T - 1]) cube([3.5, 36, TOP_T + 2]);
}

// Faceplate mounting: clearance holes aligned with inserts in the faceplate flanges.
module faceplate_side_inserts() {
    for (s = FP_BOLT_S_ALL) {
        depth = FACE_T + 6;
        z = slope_z(s) - depth * sin(TILT);
        y = slope_y(s) + depth * cos(TILT);
        translate([-EPS, y, z]) rotate([0, 90, 0]) cylinder(d = M3_CLEAR, h = WALL + 1);
        translate([CAB_W + EPS, y, z]) rotate([0, -90, 0]) cylinder(d = M3_CLEAR, h = WALL + 1);
    }
}

module shell_single() {
    difference() {
        union() {
            shell_outer();
            skirt();
            skirt_connector();
            skirt_bosses();
            shelf_ledges();
            rear_door_frame();
        }
        skirt_inserts();
        rear_door_cut();
        rear_door_inserts();
        shelf_ledge_inserts();
        top_vents();
        faceplate_side_inserts();
    }
}
shell_single();
