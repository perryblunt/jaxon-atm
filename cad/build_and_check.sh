#!/usr/bin/env bash
# Re-export every printable STL for the Elegoo Neptune 4 Max (420 x 420 x 480 mm) and verify fit + manifoldness.
set -e
cd "$(dirname "$0")"
mkdir -p stl
run() {
  local k=$1; shift
  local log
  log=$(openscad -o "stl/$k.stl" "$@" 2>&1)
  printf "%-34s issues=%s\n" "$k" "$(echo "$log" | grep -ciE 'ERROR|WARNING' || true)"
  echo "$log" | grep -iE "ERROR|WARNING" | sed 's/^/    /' || true
}
run 01_base_tray 01_base_tray.scad
run 02_shell_single 02_shell_single.scad
run 03_front_faceplate_single 03_front_faceplate_single.scad
run 04_electronics_shelf 04_electronics_shelf.scad
run 05_rear_service_door 05_rear_service_door.scad
run 06_test_fit_template_single 06_test_fit_template_single.scad
run 07_nameplate 07_nameplate.scad
run 07_nameplate_plate_only 07_nameplate.scad -D 'NAME_PART="plate"'
run 07_nameplate_text_only 07_nameplate.scad -D 'NAME_PART="text"'
for f in params.scad assembly.scad; do
  log=$(openscad -o /tmp/_chk_n4m.csg "$f" 2>&1)
  echo "$f issues=$(echo "$log" | grep -ciE 'ERROR|WARNING' || true)"
  echo "$log" | grep -iE "ERROR|WARNING" | sed 's/^/    /' || true
done
log=$(openscad -o /tmp/_chk_n4m2.csg -D EXPLODED=true assembly.scad 2>&1)
echo "assembly.scad (exploded) issues=$(echo "$log" | grep -ciE 'ERROR|WARNING' || true)"
python3 stl_check.py
