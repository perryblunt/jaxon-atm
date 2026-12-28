// =====================================================================
//  08_nameplate.scad - "JAXON'S BANK" nameplate
//  Fits the recessed pocket at the top of the upper faceplate
//  (pocket = NAME_W + 2*CLR by NAME_H + 2*CLR, NAME_POCKET deep).
//  Two-colour printing: the plate is colour 1 and the raised letters are
//  colour 2 (paint the top layers in Bambu Studio / Elegoo slicer, or use
//  AMS / CANVAS). Held by 2 M3 bolts into inserts behind the faceplate,
//  or snapped in with a dab of removable mounting tape - no glue needed.
//  NAME_PART = "all" | "plate" | "text"  (plate/text exported separately
//  for multi-material slicers)
// =====================================================================
include <params.scad>

NAME_PART = "all";
NP_W = NAME_W;            // plate size = pocket minus clearance
NP_H = NAME_H;
NP_T = NAME_POCKET + 1.6; // sits 1.6 mm proud of the faceplate
TXT_H = 1.2;              // raised letter height
TXT   = "JAXON'S BANK";

module nameplate_plate() {
    difference() {
        linear_extrude(NP_T) rrect(NP_W, NP_H, 3);
        for (sx = [-1, 1])
            translate([NP_W/2 + sx*(NAME_W/2 - 6), NP_H/2, -1]) cylinder(d = M3_CLEAR, h = NP_T + 2);
    }
}
module nameplate_text() {
    translate([NP_W/2, NP_H/2, NP_T - EPS]) linear_extrude(TXT_H + EPS)
        text(TXT, size = 12, halign = "center", valign = "center", font = "Liberation Sans:style=Bold", spacing = 1.05);
}
module nameplate() {
    if (NAME_PART == "plate") nameplate_plate();
    else if (NAME_PART == "text") nameplate_text();
    else { nameplate_plate(); nameplate_text(); }
}
nameplate();
