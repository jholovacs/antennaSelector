# AT-14 Wi-Fi Antenna Switch Controller

Manufacturing-ready KiCad 8/9/10 project for a Wi-Fi remote controller driving an **AT-14** 4-way coax antenna switcher. Optimized for **PCBWay Turnkey PCB + SMT Assembly (PCBA)**.

Callsign context: **KJ5SKJ**.

## Board summary

| Item | Spec |
|------|------|
| Size | **120 × 90 mm** (expanded from 100×80 target for ESP32 keep-out + 4× SRD + J2 clearance) |
| Stackup | 4-layer: F.Cu / In1.Cu (GND) / In2.Cu (+12V_PWR) / B.Cu |
| Thickness | 1.6 mm FR-4, 1 oz Cu |
| Finish | ENIG (or HASL lead-free) |
| MCU | ESP32-WROOM-32E + CH340C USB-UART |
| Power | 12 V in → TPS54302 (5 V) + AP63203 (3.3 V) + AMS1117-3.3 (ESP rail) |
| Sense | INA219AIDCNR + 0.1 Ω / 2512 shunt on relay bus |
| Outputs | 4× SRD-05VDC-SL-C high-side 12 V to AT-14 coils |
| AT-14 cable | **J2** Phoenix **MSTBA 2,5/5-G-5,08** pluggable header + mating screw plug |

### J2 → AT-14 (5-wire)

Pluggable 5.08 mm Phoenix header on the bottom edge. Field side uses screw plug **MSTB 2,5/5-ST-5,08** (`1757048`, see `production/ACCESSORIES_at14.csv`) — strip, screw-clamp, plug in.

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

## Regenerate PCB / production

Requires KiCad 8+ (`kicad-cli` + KiCad `python.exe` with `pcbnew`). Freerouting optional.

```bash
cd hardware/at14-wifi-controller/scripts
"/c/Program Files/KiCad/10.0/bin/python.exe" generate_pcb.py
"/c/Program Files/KiCad/10.0/bin/python.exe" run_freerouting.py
"/c/Program Files/KiCad/10.0/bin/python.exe" generate_production.py
```

## Production package (`production/`)

| File | Purpose |
|------|---------|
| `BOM_at14_controller.csv` | PCBWay BOM columns |
| `ACCESSORIES_at14.csv` | Loose mating plug for J2 (order with kit) |
| `CPL_at14_controller.csv` | Centroid / PnP |
| `gerbers.zip` | Gerbers + Excellon drill |
| `drc_report.json` / `erc_report.json` | Validation |

## Notes / finish before PCBWay order

- ESP32-WROOM-32E is rotated **270°** so the antenna keep-out faces the right edge (mostly off-board).
- INA219 PCB pad map follows the **TI DCN datasheet** (A0/A1→GND → I2C `0x40`).
- Power planes (`GND`, `+5V`, `+3V3`, `+12V_PROT`, `+12V_RELAY_BUS`) and per-channel NO fingers are zone-filled.
- **GPIO / I2C / UART / EN / BOOT** are placed and net-assigned but left as ratsnest — finish with KiCad’s interactive router (push & shove) before fab. Dense Manhattan auto-route shorts on this pin field.
- Re-run `kicad-cli pcb drc` after routing; clear courtyard/silk warnings (many are silk-over-copper / mask-bridge cosmetic).
- Schematic uses embedded library symbols + net labels; open in Eeschema, tidy wiring, add no-connects on unused ESP pins, then re-run ERC.
