# AT-14 controller enclosure

Split 3D-printed case for the **130 × 90 mm** AT-14 Wi-Fi controller PCB (`at14-wifi-controller.kicad_pcb`).

| Need | How this case handles it |
|------|---------------------------|
| Board mounts | Four M3 bosses under H1–H4 (3.5 / 126.5 × 3.5 / 86.5 mm) |
| Power in | Slot in the **front** wall at J1 (USB edge) |
| AT-14 out | Slot in the **back** wall at J2 (antenna edge, openings off-board) |
| Wire room | **24 mm** chase behind the PCB (J2) + **20 mm** in front (J1) |
| USB | **Not exposed** — stays inside; flash with the lid off |

## Files

| File | Role |
|------|------|
| [`at14_enclosure.scad`](at14_enclosure.scad) | Parametric OpenSCAD model (base + lid) |
| [`dimensions.json`](dimensions.json) | Board / connector numbers from KiCad |

## Orientation

Same frame as KiCad (component side up):

- **+Y / front** = USB + **J1** power (USB covered by the case)
- **−Y / back** (`y = 0`) = **J2** AT-14 screw terminal  
- **+X / right** = ESP32 antenna overhang (inside the side clearance)

## Build (OpenSCAD)

1. Install [OpenSCAD](https://openscad.org/).
2. Open `at14_enclosure.scad`.
3. Customizer → **PART**: `0` assembly preview, `1` base, `2` lid, `3` PCB ghost.
4. **F6** render → **File → Export → Export as STL**.

Or from a shell (writes `base.stl` / `lid.stl` here):

```bash
openscad -o base.stl -D PART=1 at14_enclosure.scad
openscad -o lid.stl  -D PART=2 at14_enclosure.scad
```

Pre-exported STLs may already be present in this folder for slicing.

**Outer size (default params):** about **139 × 139 × 34 mm** (square footprint because of the front/back wire chases).

Suggested print: PETG or ABS, 0.2 mm layers, ≥3 perimeters. Heat-set **M3** inserts in the base bosses (or thread-forming screws into `standoff_id`).

## Assembly

1. Flash firmware over USB-C **before** final close (or temporarily open the lid).
2. Seat the PCB on the four standoffs; secure with M3 screws into the bosses (optionally through the lid holes).
3. Route **12 V** through the front slot into **J1** (left = +12 V, right = GND). Leave slack in the front chase.
4. Route the **5-wire AT-14** cable through the back slot into **J2** (follow silk pins 1–5). Leave slack in the back chase for service loops.
5. Snap / screw the lid on.

## Tuning

Edit the Customizer / parameters at the top of `at14_enclosure.scad`:

- `front_wire` / `back_wire` — more or less cable room  
- `component_clear` — taller parts / lid height  
- `j1_*` / `j2_*` — opening width and height  
- `wall`, `standoff_h`, `fit` — structure and lid fit  

After changing numbers, re-check `assembly` with `pcb_ghost` so the green connector blocks still line up with the wall slots.
