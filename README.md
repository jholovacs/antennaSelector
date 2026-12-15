# AT-14 Wi-Fi Antenna Switch Controller

Manufacturing-ready KiCad 8/9/10 project for a Wi-Fi remote controller driving an **AT-14** 4-way coax antenna switcher. Optimized for **PCBWay Turnkey PCB + SMT Assembly (PCBA)**.

Callsign: **KJ5SKJ**.

## Board summary

| Item | Spec |
|------|------|
| Size | **130 × 90 mm** |
| Stackup | 4-layer: F.Cu / In1.Cu (GND) / In2.Cu (+12V_PWR) / B.Cu |
| Thickness | 1.6 mm FR-4, 1 oz Cu |
| Finish | ENIG (or HASL lead-free) |
| MCU | ESP32-WROOM-32E + CH340C USB-UART |
| Power | 12 V in → TPS54302 (5 V) + AP63203 (3.3 V) + AMS1117-3.3 (ESP rail) |
| Sense | INA219AIDCNR + 0.1 Ω / 2512 shunt on relay bus |
| Outputs | 4× SRD-05VDC-SL-C high-side 12 V to AT-14 coils |
| AT-14 cable | **J2** Phoenix **MKDS 1,5/5-5,08** (`1715750`) screw terminal |
| 12 V inlet | **J1** MaiXu MX126 2-pin screw terminal |
| USB | **J3** USB-C (programming / UART via CH340) |

**Board edges (component side up):**

| Edge | What’s there |
|------|----------------|
| Front (USB) | USB-C (J3), BOOT / EN buttons, 12 V inlet (J1), fuse (F1) |
| Back (antenna) | AT-14 screw terminal (J2) — wire openings face **off** this edge |
| Right | ESP32 module antenna overhang |

---

## Wiring

### Power — J1 (12 V DC)

Screw terminal on the **front / USB** edge. With the board component-side up and the USB edge toward you:

| Side | Silk | Net |
|------|------|-----|
| **Left** | `+12V` | `+12V_IN` |
| **Right** | `GND` | `GND` |

- Use a fused or current-limited **12 V DC** supply (center/polarity as labeled — left is +).
- Install the 5×20 mm fuse in **F1** before applying power.
- Relays and AT-14 coils need 12 V; USB alone does **not** power the switch outputs.

### AT-14 antenna switch — J2 (5-wire)

Phoenix **MKDS** screw terminal on the **back / antenna** edge. Strip ~7 mm, insert from **outside** the board edge (openings face off-board), tighten the top screws. No mating plug.

Follow the **silk pin numbers** (do not assume left-to-right order without looking at silk — pin 1 is toward the ESP / right side when USB is at the front):

| Pin (silk) | Net | Controller → AT-14 |
|------------|-----|-------------------|
| **1** | GND | Coil / control common (GND) |
| **2** | NO1 / ant1 | **10 m** |
| **3** | NO2 / ant2 | **20 m** |
| **4** | NO3 / ant3 | **V/U Vert** |
| **5** | NO4 / ant4 | **V/U Horiz** |

Suggested cable: 5-conductor **18–22 AWG** (0.5–1.5 mm²), keep the control cable away from RF coax where practical. Match the AT-14 control terminal labels to the table above (GND + four antenna selects).

Only one antenna output is driven at a time (firmware interlocking).

### USB — J3

USB-C on the front edge for first flash and serial logs. Data goes through the onboard **CH340C**.

---

## Flashing the ESP32

Firmware: [`firmware/at14-wifi-controller.yaml`](firmware/at14-wifi-controller.yaml) (GPIO map matches this PCB).

### 1. One-time setup

1. Install [ESPHome](https://esphome.io/) (Home Assistant add-on, or `pip install esphome`).
2. On Windows, install a **CH340 / CH341 USB-UART** driver if the COM port does not appear.
3. Copy secrets and edit Wi-Fi / API / OTA values:

```bash
cd firmware
cp secrets.yaml.example secrets.yaml
# edit secrets.yaml — wifi_ssid, wifi_password, ota_password,
# fallback_password, api_encryption_key (openssl rand -base64 32)
```

### 2. First flash (USB)

1. Apply **12 V** at J1 (recommended — CH340/`+5V` rail is fed from the board 5 V regulator when 12 V is present).
2. Plug USB-C into **J3**.
3. From `firmware/`:

```bash
esphome run at14-wifi-controller.yaml
```

4. If the port is stuck or the chip won’t enter download mode:
   - Hold **BOOT** (SW1), tap **EN** (SW2 / reset), release **BOOT**, then start the flash again.

Device hostname defaults to `at14-wifi-controller` (mDNS: `at14-wifi-controller.local`).

### 3. Later updates (OTA)

Once the board is on Wi-Fi:

```bash
cd firmware
esphome run at14-wifi-controller.yaml --device at14-wifi-controller.local
```

### 4. Home Assistant

Add the device via ESPHome / the HA API (encryption key from `secrets.yaml`). Entities include the four antenna switches, select buttons, feedback binaries, and INA219 bus current/voltage.

### GPIO map (must match firmware)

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
| 0 | BOOT button |
| EN | EN / reset button |

`+3V3` (AP63203) is **not** tied to the ESP module’s AMS1117 `+3V3_ESP` rail.

---

## Enclosure

3D-printed split case (mounts, J1/J2 wire openings, USB enclosed): see **[`enclosure/`](enclosure/)**.

OpenSCAD source: [`enclosure/at14_enclosure.scad`](enclosure/at14_enclosure.scad).

## PCBWay — what to upload

From `production/`:

1. **`gerbers.zip`**
2. **`BOM_at14_controller.csv`**
3. **`CPL_at14_controller.csv`**

Order notes: **4-layer**, **130 × 90 mm**, J2 = Phoenix **1715750** (MKDS screw terminal, not MSTBA).

---

## Verify before fab (required)

```bash
"/c/Program Files/KiCad/10.0/bin/python.exe" scripts/verify_intent.py
"/c/Program Files/KiCad/10.0/bin/python.exe" scripts/sanity_check.py
```

`verify_intent.py` must PASS before treating gerbers as orderable (blocks MSTBA-as-J2 and inland-facing connectors).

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
| `BOM_at14_controller.csv` | PCBWay BOM |
| `ACCESSORIES_at14.csv` | Field accessories (empty — J2 is screw terminal) |
| `CPL_at14_controller.csv` | Centroid / PnP |
| `gerbers.zip` | Gerbers + Excellon drill |
| `previews/` | Assembled / edge renders for review |
| `drc_report.json` / `sanity_report.txt` | Validation |

## Design notes

- Board is **130×90 mm** so 4× SRD relays (22 mm pitch), BOOT/EN, and ESP32 keep-out are not jammed together.
- ESP32-WROOM-32E is rotated **270°** (antenna keep-out off the right edge).
- INA219 pad map follows the **TI DCN datasheet** (A0/A1→GND → I2C `0x40`).
- **CH340 VCC** is on board `+5V`, so USB serial expects **12 V present** on J1 for a live UART bridge.
- Silk/courtyard warnings are usually cosmetic; **shorts** matter before fab.
