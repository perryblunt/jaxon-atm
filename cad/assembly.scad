// =====================================================================
//  assembly.scad - full assembled preview (Elegoo Neptune 4 Max single-piece)
//  EXPLODED = false : everything in place
//  EXPLODED = true  : modules pulled apart so you can see how they fit
//  Preview only - do not print this file. Print the individual STLs.
// =====================================================================
include <params.scad>
use <01_base_tray.scad>
use <02_shell_single.scad>
use <03_front_faceplate_single.scad>
use <04_electronics_shelf.scad>
use <05_rear_service_door.scad>
use <07_nameplate.scad>

EXPLODED = false;
SHOW_HARDWARE = true;
E = EXPLODED ? 1 : 0;

color("#3f6fb5") base_tray();
color("#5b8fd6") translate([0, 0, 40*E]) shell_single();
color("#f2b134") face_place(FACE_S0) translate([0, 0, -55*E]) faceplate_single();
color("#6cc070") translate([0, 0, SHELF_Z - SHELF_T + 90*E]) electronics_shelf();
color("#e0604f") translate([0, 65*E, 40*E]) door_in_assembly();
color("#ffffff") face_place(NAME_S - NAME_H/2) translate([(CAB_W - NAME_W)/2, 0, -NAME_POCKET - 80*E]) nameplate();

module hardware_ghosts() {
    color("#222222", 0.45) face_place(LCD_S - LCD_BOARD_H/2)
        translate([CAB_W/2 - LCD_BOARD_W/2, 0, FACE_T + LCD_STANDOFF_H]) cube([LCD_BOARD_W, LCD_BOARD_H, 12]);
    color("#2e8b57", 0.45) face_place(ACC_S - BILL_BODY_H/2)
        translate([BILL_X - BILL_BODY_W/2, 0, FACE_T]) cube([BILL_BODY_W, BILL_BODY_H, BILL_DEPTH]);
    color("#b8860b", 0.45) face_place(ACC_S - COIN_BODY_H/2)
        translate([COIN_X - COIN_BODY_W/2, 0, FACE_T]) cube([COIN_BODY_W, COIN_BODY_H, 100]);
}
if (SHOW_HARDWARE && !EXPLODED) hardware_ghosts();
