// =====================================================================
//  JAXON'S ATM PIGGY BANK - params.scad
//  Single source of truth for EVERY dimension in the enclosure.
//  Units: millimetres. Change numbers here only; all parts update.
//
//  !! STARTING ESTIMATES !!  Every value marked "// MEASURE WITH CALIPERS"
//  must be checked against the real part that arrives before printing.
//
//  Cabinet coordinates (assembly): X = width (0..CAB_W, left->right),
//  Y = depth (0 = front-bottom edge of the faceplate, CAB_D = back),
//  Z = height (0 = table).
// =====================================================================

// ---------- Global print / fit settings ----------
WALL        = 3.5;    // default wall thickness (3-4 mm recommended)
FLOOR_T     = 4.0;    // base tray floor thickness
CLR         = 0.35;   // clearance / tolerance added around hardware cutouts
FIT         = 0.30;   // clearance for printed-to-printed joints (lips, tabs)
INSERT_D    = 4.0;    // M3 brass heat-set insert bore (typical for 4.6 mm OD inserts)
INSERT_L    = 5.7;    // bore depth for an M3 x 5 mm insert
M3_CLEAR    = 3.3;    // M3 clearance hole (bolt passes through)
M25_CLEAR   = 2.8;    // M2.5 clearance hole (Pi screws)
CAM_LOCK_D  = 19.0;   // cam lock barrel hole            // MEASURE WITH CALIPERS
BED_LIMIT   = 410;    // max size of any printed part (420 mm bed minus brim)
EPS         = 0.02;
$fn         = 48;

// ---------- Overall cabinet ----------
CAB_W       = 240;    // assembled outer width
CAB_D       = 240;    // assembled outer depth. Kept <= 245 so the shells do NOT need a front/rear split.
BASE_H      = 20;     // base tray overall height
TILT        = 18;     // front faceplate tilt back from vertical (deg)
FACE_T      = 4.5;    // faceplate thickness
TOP_T       = 4.0;    // top plate thickness
SPLIT_Z     = 184;    // horizontal seam between lower and upper shell (absolute Z)
FACE_S0     = BASE_H + WALL / cos(TILT);          // slope coord where the faceplate starts
FP_LOWER_LEN = 176;   // lower faceplate length along the slope
FP_UPPER_LEN = 216;   // upper faceplate length along the slope
S_SEAM      = FACE_S0 + FP_LOWER_LEN;             // slope coord of the faceplate seam
S_TOP       = S_SEAM + FP_UPPER_LEN;              // slope coord of the faceplate top
Z_TOP       = BASE_H + (S_TOP - FACE_S0) * cos(TILT); // top of the cabinet

// Front plane helpers: outer face of the faceplate is Y = front_y(z)
function front_y(z)  = (z - BASE_H) * tan(TILT);
function slope_z(s)  = BASE_H + (s - FACE_S0) * cos(TILT);   // Z at slope coord s
function slope_y(s)  = (s - FACE_S0) * sin(TILT);            // Y of outer face at slope coord s

// ---------- Waveshare 7" HDMI LCD (H), mounted LANDSCAPE ----------
LCD_BOARD_W    = 165.0;  // board outline across             // MEASURE WITH CALIPERS
LCD_BOARD_H    = 100.0;  // board outline along slope        // MEASURE WITH CALIPERS
LCD_VIEW_W     = 155.0;  // visible/touch area width         // MEASURE WITH CALIPERS
LCD_VIEW_H     = 88.0;   // visible/touch area height        // MEASURE WITH CALIPERS
LCD_HOLE_DX    = 155.0;  // mounting hole spacing across     // MEASURE WITH CALIPERS
LCD_HOLE_DY    = 90.0;   // mounting hole spacing along      // MEASURE WITH CALIPERS
LCD_STANDOFF_H = 6.0;    // rear standoff height
LCD_STANDOFF_D = 7.0;    // rear standoff outer diameter

// ---------- Bill acceptor: TOP TB-74 (from TOP VME drawing) ----------
BILL_BEZEL_W   = 85.0;   // front bezel width                // MEASURE WITH CALIPERS
BILL_BEZEL_H   = 115.0;  // front bezel height               // MEASURE WITH CALIPERS
BILL_BODY_W    = 85.0;   // body width behind the panel      // MEASURE WITH CALIPERS
BILL_BODY_H    = 106.6;  // body height behind the panel     // MEASURE WITH CALIPERS
BILL_DEPTH     = 120.3;  // panel back to rear of unit       // MEASURE WITH CALIPERS
BILL_SCREW_DX  = 91.0;   // side bracket screw spacing       // MEASURE WITH CALIPERS

// ---------- Coin acceptor: JY-926 / Sintron ST-001 ----------
COIN_PLATE_W   = 64.0;   // front plate width                // MEASURE WITH CALIPERS
COIN_PLATE_H   = 124.0;  // front plate height               // MEASURE WITH CALIPERS
COIN_BODY_W    = 56.0;   // body cutout width                // MEASURE WITH CALIPERS
COIN_BODY_H    = 110.0;  // body cutout height               // MEASURE WITH CALIPERS
COIN_SCREW_DX  = 50.0;   // front plate screw spacing across // MEASURE WITH CALIPERS
COIN_SCREW_DZ  = 112.0;  // front plate screw spacing along  // MEASURE WITH CALIPERS
COIN_REJECT_W  = 30.0;   // coin-return slot width           // MEASURE WITH CALIPERS
COIN_REJECT_H  = 6.0;    // coin-return slot height          // MEASURE WITH CALIPERS

// ---------- Speaker ----------
SPK_W = 70.0;            // speaker width                    // MEASURE WITH CALIPERS
SPK_H = 30.0;            // speaker height                   // MEASURE WITH CALIPERS

// ---------- 12V 5A power supply (inline brick) ----------
PSU_W = 115.0;           // MEASURE WITH CALIPERS
PSU_D = 53.0;            // MEASURE WITH CALIPERS

// ---------- Raspberry Pi 4/5 ----------
PI_HOLE_DX = 58.0;       // Pi mounting hole spacing
PI_HOLE_DY = 49.0;

// ---------- Nameplate ----------
NAME_W = 150;  NAME_H = 22;  NAME_POCKET = 1.6;  NAME_T = 3.2;

// ---------- Rear service door ----------
DOOR_W = 170;
DOOR_H = 110;
DOOR_T = 4.0;
DOOR_Z0 = BASE_H + 8;    // bottom of door opening


// ---------- Electronics shelf (shared by 03_shell_upper and 05_electronics_shelf) ----------
SHELF_Z   = 200;     // top surface of shelf (above the base floor: vault space below)
SHELF_T   = 4.0;     // shelf plate thickness
SHELF_Y0  = 140;     // shelf starts here (behind the acceptors)
LEDGE_W   = 8;       // width of the support ledges on the side/back walls

// ---------- Positions on the faceplate (slope coord s, absolute) ----------
ACC_S      = FACE_S0 + 84;          // centre of bill/coin acceptors along slope
BILL_X     = 64;                    // bill acceptor centre X
COIN_X     = 170;                   // coin acceptor centre X
LCD_S      = S_SEAM + 100;          // screen centre along slope
NAME_S     = S_TOP - 8 - NAME_H/2;  // nameplate centre along slope

// =====================================================================
//  Shared helper modules
// =====================================================================

// Big half-space on the cabinet OUTSIDE of the faceplate's back plane
// (everything in front of the plane that lies FACE_T behind the outer face).
module outside_face_backplane(extra = 0) {
    translate([0, FACE_T / cos(TILT) + extra, BASE_H])
        rotate([-TILT, 0, 0])
            translate([-500, -1000, -500]) cube([1000, 1000, 1500]);
}

// Outer wedge of the cabinet body between z0 and z1 (full width)
module body_wedge(z0, z1) {
    difference() {
        translate([0, 0, z0]) cube([CAB_W, CAB_D, z1 - z0]);
        outside_face_backplane();
    }
}

// Map local faceplate coords (X, y = distance up the slope from the faceplate
// start, z = depth INTO the panel from the outer face (toward the inside)) to assembly coords.
module on_face() {
    face_place(FACE_S0) children();
}

// Place a local faceplate part; s_off = slope coord of the part's bottom edge.
module face_place(s_off) {
    c = cos(TILT); s = sin(TILT); d = s_off - FACE_S0;
    // local +y -> up the slope (back & up); local +z -> into the cabinet (behind the panel)
    multmatrix([[1, 0, 0, 0],
                [0, s,  c, d * s],
                [0, c, -s, BASE_H + d * c],
                [0, 0, 0, 1]]) children();
}

// Rounded rectangle in 2D
module rrect(w, h, r) {
    hull() for (x = [r, w - r], y = [r, h - r]) translate([x, y]) circle(r = r);
}

// Cylinder along -Z starting at z=0 going down (for bores from a top surface)
module bore_down(d, depth) { translate([0, 0, -depth]) cylinder(d = d, h = depth + EPS); }

// ---------- Faceplate shared layout (used by 04, 07) ----------
FP_X0 = WALL + FIT;            // faceplate starts inside the side walls
FP_X1 = CAB_W - WALL - FIT;
FP_W  = FP_X1 - FP_X0;
ACC_L = ACC_S - FACE_S0;       // acceptor centre, lower-plate local slope coord
FP_BOLT_S_LOW = [FACE_S0 + 40, FACE_S0 + 135];
FP_BOLT_S_UP  = [S_SEAM + 40, S_SEAM + 170];
LCD_L  = LCD_S - S_SEAM;       // screen centre, upper-plate local slope coord
NAME_L = NAME_S - S_SEAM;      // nameplate centre, upper-plate local slope coord

// ---------- Elegoo Neptune 4 Max single-piece layout ----------
BED_X = 420;  BED_Y = 420;  BED_Z = 480;
FP_FULL_LEN   = FP_LOWER_LEN + FP_UPPER_LEN;    // 392 mm single-piece faceplate
LCD_L_FULL    = LCD_S - FACE_S0;                // screen centre from bottom of full faceplate
NAME_L_FULL   = NAME_S - FACE_S0;               // nameplate centre from bottom of full faceplate
FP_BOLT_S_ALL = concat(FP_BOLT_S_LOW, FP_BOLT_S_UP);

SKIRT_T = 4.0;    // shell skirt thickness
