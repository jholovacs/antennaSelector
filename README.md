# AT-14 Wi-Fi Antenna Switch Controller

Manufacturing-ready KiCad 8/9/10 project for a Wi-Fi remote controller driving an **AT-14** 4-way coax antenna switcher. Optimized for **PCBWay Turnkey PCB + SMT Assembly (PCBA)**.

Callsign context: **KJ5SKJ**.

## Board summary

| Item | Spec |
|------|------|
| Size | **130 × 90 mm** (room for 4× SRD @ 22 mm pitch + ESP32 antenna keep-out + screw J2) |
| Stackup | 4-layer: F.Cu / In1.Cu (GND) / In2.Cu (+12V_PWR) / B.Cu |
| Thickness | 1.6 mm FR-4, 1 oz Cu |
| Finish | ENIG (or HASL lead-free) |
| MCU | ESP32-WROOM-32E + CH340C USB-UART |
| Power | 12 V in → TPS54302 (5 V) + AP63203 (3.3 V) + AMS1117-3.3 (ESP rail) |
| Sense | INA219AIDCNR + 0.1 Ω / 2512 shunt on relay bus |
| Outputs | 4× SRD-05VDC-SL-C high-side 12 V to AT-14 coils |
| AT-14 cable | **J2** Phoenix **MKDS 1,5/5-5,08** screw terminal (wires clamp directly) |

### J2 → AT-14 (5-wire)

5.08 mm Phoenix **MKDS** screw terminal on the antenna edge (`1715750`). Strip the wire and clamp under the screw — no mating plug.

| Pin | Net | AT-14 function |
|-----|-----|----------------|
| 1 | GND | Coil / control common |
| 2 | NO1 | ant1 — 10 m |
| 3 | NO2 | ant2 — 20 m |
| 4 | NO3 | ant3 — V/U Vert |
| 5 | NO4 | ant4 — V/U Horiz |

Suggested wire: 5-conductor 18–22 AWG (or 0.5–1.5 mm²) to the AT-14 terminal block; keep runs short and away from RF coax where practical.

### GPIO map (ESPHome)

| GPIO | Function |
|------|----------|
| 25 | Relay 1 / ant1 10 m |
| 26 | Relay 2 / ant2 20 m |
| 27 | Relay 3 / ant3 V/U Vert |
| 33 | Relay 4 / ant4 V/U Horiz |
| 16 | FB_10M (active-LOW) |
| 17 | FB_20M (active-LOW) |
| 18 | FB_VU_VERT (active-LOW) |
| 19 | FB_VU_HORIZ (active-LOW) |
| 21 | INA219 SDA (0x40) |
| 22 | INA219 SCL |

`+3V3` (AP63203) is **not** tied to the ESP module’s AMS1117 `+3V3_ESP` rail.

## Firmware (ESPHome)

Config: `firmware/at14-wifi-controller.yaml` (GPIO map matches this PCB).

```bash
cd hardware/at14-wifi-controller/firmware
cp secrets.yaml.example secrets.yaml   # edit Wi-Fi / OTA / API key
esphome run at14-wifi-controller.yaml  # USB-C first flash via CH340
# Later OTA:
esphome run at14-wifi-controller.yaml --device at14-wifi-controller.local
```

## Verify before fab (required)

Intent + usability tests (screw terminal vs pluggable, wire/USB access, drive chains, firmware GPIOs):

```bash
"/c/Program Files/KiCad/10.0/bin/python.exe" scripts/verify_intent.py
"/c/Program Files/KiCad/10.0/bin/python.exe" scripts/sanity_check.py
```

`verify_intent.py` must PASS before treating gerbers as orderable. It fails the MSTBA-as-J2 mistake and inland-facing connectors on purpose.

## Regenerate PCB / production

Requires KiCad 8+ (`kicad-cli` + KiCad `python.exe` with `pcbnew`). Freerouting optional.

```bash
cd scripts
"/c/Program Files/KiCad/10.0/bin/python.exe" generate_pcb.py
"/c/Program Files/KiCad/10.0/bin/python.exe" run_freerouting.py
"/c/Program Files/KiCad/10.0/bin/python.exe" generate_production.py
```

## Production package (`production/`)

| File | Purpose |
|------|---------|
| `BOM_at14_controller.csv` | PCBWay BOM columns |
| `ACCESSORIES_at14.csv` | Field accessories (empty — J2 is screw terminal) |
| `CPL_at14_controller.csv` | Centroid / PnP |
| `gerbers.zip` | Gerbers + Excellon drill |
| `drc_report.json` / `erc_report.json` | Validation |

## Notes / finish before PCBWay order

- Board is **130×90 mm** so 4× SRD relays (22 mm pitch), BOOT/EN buttons, and the ESP32 keep-out are not jammed together — Freerouting needs that air gap.
- ESP32-WROOM-32E is rotated **270°** (antenna keep-out off the right edge).
- INA219 pad map follows the **TI DCN datasheet** (A0/A1→GND → I2C `0x40`).
- Power planes (`GND`, `+5V`, `+3V3`, `+12V_PROT`, `+12V_RELAY_BUS`) are zone-filled.

### Routing status

`run_freerouting.py` autoroutes the board then adds power pours / GND vias. **CH340 VCC (U6 pin 16) is on board `+5V`**, so USB serial works whenever 12 V is present — no ratsnest through the USB-C pad field.

USB-C **VBUS** pads on J3 stay on `+5V_USB` (A/B pairs share sites). Tying the two VBUS columns across CC/D+/D− is optional for this host port; Freerouting may leave one VBUS–VBUS ratsnest — safe to ignore or bridge later with a 0 Ω in open copper.

Silk/courtyard warnings are usually cosmetic; **shorts** are the ones that matter before fab.
