# Jaxon's ATM Piggy Bank: 3D-Printed Enclosure (Elegoo Neptune 4 Max Edition)

A modular, bolted, **no-glue** mini-ATM enclosure updated for the **Elegoo Neptune 4 Max**
(420 x 420 x 480 mm build volume, Klipper, open-frame single-extruder bed-slinger).
Everything is parametric [OpenSCAD](https://openscad.org). Change a number in `params.scad`
and re-run `./build_and_check.sh` to regenerate every STL.

> **Starting estimates only.** Every dimension marked `// MEASURE WITH CALIPERS` in `params.scad`
> is taken from datasheets/listings and must be checked against the **actual parts that arrive**
> before printing the long parts. Print the single-piece 2 mm test-fit template first.

## Corrections before printing (December 28, 2026)
Use this package instead of the earlier Neptune 4 Max package. Print the base, shell, faceplate, and rear door together from this corrected set because their joints changed.

- The screen opening and mounting holes, including those on the test-fit template, are now landscape to match the build plan and the touchscreen software.
- The shell's bottom skirt is now joined to the shell walls, and the base has clearance for the skirt.
- The faceplate ends are trimmed so they no longer overlap the base or the top of the shell.
- The faceplate mounting holes now line up. Install these heat-set inserts from the outer side edges of the faceplate, then insert bolts through the sides of the shell.
- The electronics shelf insert holes now open on the top of the support ledges.
- The rear door now fits into the back opening from the outside and rests against an internal frame with insert holes.

These are digital checks only. Measure the actual hardware and print the test-fit template first.

## What changed for the Neptune 4 Max
- **Single-piece shell (`02_shell_single.stl`)**: combines the lower and upper shells into one
  seamless 240 x 236.2 x 387.8 mm body (removes the mid-height tongue/groove and 6 internal seam
  bolt tabs, saving 6 M3 inserts and 6 M3 bolts).
- **Single-piece sloped faceplate (`03_front_faceplate_single.stl`)**: prints the full 392 mm
  18-degree bezel in one piece with no mid-panel seam or rear splice tabs (saves 4 M3 inserts
  and 2 M3 bolts).
- **Single-piece 2 mm test-fit template (`06_test_fit_template_single.stl`)**: checks screen,
  bill acceptor, coin acceptor, and nameplate layout all at once in a single flat print.
- **Bolted modularity kept**: base tray, single-piece shell, single-piece faceplate, electronics
  shelf, rear service door, and nameplate remain bolted so you can wire and service everything
  without glue.

## Printable parts and bed fit (verified with OpenSCAD + `stl_check.py`)
Every STL is a verified closed (manifold) mesh that fits comfortably inside the Neptune 4 Max
420 x 420 x 480 mm build volume (with 10+ mm margin for a brim):

| STL | X (mm) | Y (mm) | Z (mm) |
|---|---:|---:|---:|
| `01_base_tray.stl` | 240.00 | 240.00 | 20.00 |
| `02_shell_single.stl` | 240.00 | 236.20 | 387.81 |
| `03_front_faceplate_single.stl` | 232.40 | 391.79 | 16.48 |
| `04_electronics_shelf.stl` | 232.40 | 96.20 | 4.00 |
| `05_rear_service_door.stl` | 181.40 | 125.40 | 4.00 |
| `06_test_fit_template_single.stl` | 232.40 | 392.00 | 2.02 |
| `07_nameplate.stl` | 150.00 | 22.00 | 4.40 |
| `07_nameplate_plate_only.stl` | 150.00 | 22.00 | 3.20 |
| `07_nameplate_text_only.stl` | 127.74 | 11.80 | 1.22 |

## Elegoo Neptune 4 Max slicer settings
- **Material:** PLA+ or PETG (avoid ABS/ASA on the open-frame bed).
- **Layer height:** 0.2 mm. **Walls:** 4. **Infill:** 20-25% gyroid.
- **Bed-slinger orientation:** Keep the 392 mm faceplate and template oriented with the long edge
  along the **Y-axis** (default in the STL), and slow outer-wall speed on the tall upper half of
  `02_shell_single.stl` to avoid ringing.
- **Brim:** 5-8 mm outer brim on `02_shell_single.stl`, `03_front_faceplate_single.stl`, and
  `01_base_tray.stl` to prevent corner lift on the large PEI sheet.
- **Supports:** Check the slicer preview for the shell. The bottom connector, shelf ledges, and rear door frame extend inward from the walls; add supports where the slicer shows unsupported overhangs.
- **Two-color nameplate (single extruder):** Slice `07_nameplate.stl` with a filament-change pause
  (`M600` / Klipper pause) at the raised-letter layer (3.2 mm), or print `07_nameplate_plate_only.stl`
  and `07_nameplate_text_only.stl` separately in two colors and glue the letters onto the plate.
- **Safety:** Open-frame heated bed and hotend; adult supervises printing and installs heat-set inserts.

## Updated fastener count (reduced from split version)
- **M3 brass heat-set inserts (M3 x 5 mm, ~4.6 mm OD):** ~30 (down from 40; base/shell, faceplate sides, shelf, door, acceptor tabs, nameplate)
- **M3 socket-head bolts (8 mm):** ~14 (shelf, door, nameplate)
- **M3 socket-head bolts (10 mm):** 14 (6 for base to shell, 8 for faceplate sides)
- **M3 socket-head bolts (12-16 mm):** ~4 (acceptors; confirm against the actual hardware)
- **M2.5 x 10 mm screws + standoffs:** 4 (screen standoffs and Raspberry Pi)
- **Cam lock (19 mm barrel):** 1 (rear service door)
- **Rubber feet (~12-14 mm):** 4

## Assembly notes for corrected joints
1. Install heat-set inserts before assembling: into the outer sides of the shell skirt, the outer side edges of the faceplate, the top of the shelf ledges, and the rear door frame from the back.
2. Lower the shell onto the base and bolt it from outside with 6 M3 x 10 mm bolts.
3. Install the electronics shelf from above with 4 M3 x 8 mm bolts.
4. Fit the screen in landscape orientation and mount the hardware on the faceplate. Attach the faceplate from outside with 8 M3 x 10 mm bolts.
5. Fit the rear door from outside and secure it with 4 M3 x 8 mm bolts.
