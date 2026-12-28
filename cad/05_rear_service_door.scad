// =====================================================================
//  06_rear_service_door.scad - removable rear door for parent cash access
//  Sits in the rabbet around the rear opening of 02_shell_lower (flush
//  from the outside). 4 M3 bolts go through the door into heat-set inserts
//  in the rabbet frame. 19 mm cam-lock hole near the top; the cam swings
//  behind the back wall above the opening. Bottom alignment tabs drop into
//  pockets in the base tray rim. Subtle vent slots.
//  Modelled flat in print orientation: outside face down.
//  Local coords: X = width, Y = height (bottom -> top), Z = thickness.
// =====================================================================
include <params.scad>

RD_W = DOOR_W + 12 - 2*FIT;     // door panel size (fits the rabbet)
RD_H = DOOR_H + 12 - 2*FIT;
RD_X0 = (CAB_W - RD_W)/2;       // assembly X of door left edge
TAB_W = 14; TAB_DROP = 4;

module door_panel() {
    linear_extrude(DOOR_T) rrect(RD_W, RD_H, 4);
}
module bottom_tabs() {
    for (x = [RD_W/2 - 50, RD_W/2 + 50])
        translate([x - TAB_W/2, -TAB_DROP, 0]) cube([TAB_W, TAB_DROP + 2, DOOR_T]);
}
module bolt_holes() {  // align with rear_door_inserts(): x offsets -3 / DOOR_W+3, z offsets 20 / DOOR_H-20
    for (x = [6 - FIT - 3 + 0, RD_W - (6 - FIT) + 3]) for (y = [6 - FIT + 20, 6 - FIT + DOOR_H - 20])
        translate([x, y, -1]) { cylinder(d = M3_CLEAR, h = DOOR_T + 2);
                                 } // no counterbore; bolt head bears on the full door thickness
}
module cam_lock_hole() {
    translate([RD_W/2, RD_H - 16, -1]) cylinder(d = CAM_LOCK_D + 2*CLR, h = DOOR_T + 2);
}
module door_vents() {
    for (i = [0:4])
        translate([RD_W/2 - 32 + i*16 - 1.75, 18, -1]) cube([3.5, 22, DOOR_T + 2]);
}
module rear_service_door() {
    difference() {
        union() { door_panel(); bottom_tabs(); }
        bolt_holes();
        cam_lock_hole();
        door_vents();
    }
}

// Place the door in assembly position (vertical, in the back wall rabbet)
module door_in_assembly() {
    translate([RD_X0, CAB_D, DOOR_Z0 - 6 + FIT]) rotate([90, 0, 0]) rear_service_door();
}

DOOR_PREVIEW = "print";
if (DOOR_PREVIEW == "assembly") door_in_assembly(); else rear_service_door();
