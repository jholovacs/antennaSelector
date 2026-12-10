"""
AT-14 Wi-Fi Controller — complete parts database for schematic, PCB, BOM, CPL.

Board: 100 x 80 mm, 4-layer (F.Cu / In1.Cu=GND / In2.Cu=+12V_PWR / B.Cu)
GPIO map matches existing ESPHome firmware.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


# 130x90: 4× SRD @ 22 mm pitch without kissing ESP courtyard (module ~x≥96)
BOARD_W_MM = 130.0
BOARD_H_MM = 90.0


@dataclass
class Part:
    ref: str
    value: str
    symbol_lib: str
    symbol: str
    footprint_lib: str
    footprint: str
    mfr: str
    mpn: str
    description: str
    pkg: str
    part_type: str  # SMD / Through-Hole
    # PCB placement (mm), rotation degrees, layer Top/Bottom
    x: float = 0.0
    y: float = 0.0
    rot: float = 0.0
    layer: str = "Top"
    # pad_number -> net name (string pad numbers as in footprint)
    pads: dict[str, str] = field(default_factory=dict)
    sch_x: float = 0.0
    sch_y: float = 0.0
    sch_rot: float = 0.0
    exclude_bom: bool = False
    qty_override: Optional[int] = None


# ---------------------------------------------------------------------------
# Channel definitions
# ---------------------------------------------------------------------------
CHANNELS = [
    {"n": 1, "name": "10m", "gpio_in": 25, "gpio_fb": 16, "label": "ant1 10m"},
    {"n": 2, "name": "20m", "gpio_in": 26, "gpio_fb": 17, "label": "ant2 20m"},
    {"n": 3, "name": "VU_VERT", "gpio_in": 27, "gpio_fb": 18, "label": "ant3 V/U Vert"},
    {"n": 4, "name": "VU_HORIZ", "gpio_in": 33, "gpio_fb": 19, "label": "ant4 V/U Horiz"},
]

# ESP32-WROOM-32E module pad -> GPIO / function
ESP32_PADS = {
    "1": "GND",
    "2": "+3V3_ESP",  # module 3V3 input from onboard LDO path / external 3V3 feed to module
    "3": "EN",
    "9": "GPIO33",  # Relay 4
    "10": "GPIO25",  # Relay 1
    "11": "GPIO26",  # Relay 2
    "12": "GPIO27",  # Relay 3
    "15": "GND",
    "24": "GPIO2",
    "25": "GPIO0",  # BOOT
    "27": "GPIO16",  # FB1
    "28": "GPIO17",  # FB2
    "29": "GPIO5",
    "30": "GPIO18",  # FB3
    "31": "GPIO19",  # FB4
    "33": "GPIO21",  # SDA
    "34": "UART0_RXD",  # IO3
    "35": "UART0_TXD",  # IO1
    "36": "GPIO22",  # SCL
    "38": "GND",
    "39": "GND",
}


def build_parts() -> list[Part]:
    parts: list[Part] = []

    # ===== Power input =====
    parts.append(Part(
        "J1", "Screw_Terminal_01x02", "Connector", "Screw_Terminal_01x02",
        "TerminalBlock", "TerminalBlock_MaiXu_MX126-5.0-02P_1x02_P5.00mm",
        "MaiXu", "MX126-5.0-02P-GN01-Cu-S-A", "2-pin screw terminal 12V input", "5.00mm 1x02",
        "Through-Hole", x=8.0, y=70.0, rot=0,
        pads={"1": "+12V_IN", "2": "GND"},
        sch_x=30, sch_y=140,
    ))
    parts.append(Part(
        "F1", "1A_FastBlow", "Device", "Fuse",
        "Fuse", "Fuseholder_Clip-5x20mm_Keystone_3512_Inline_P23.62x7.27mm_D1.02x1.57mm_Horizontal",
        "Littelfuse", "0217001.HXP", "5x20mm 1A fast-blow fuse + PCB clips", "5x20mm holder",
        "Through-Hole", x=28.0, y=70.0, rot=0,
        pads={"1": "+12V_IN", "2": "+12V_FUSED"},
        sch_x=55, sch_y=140,
    ))
    parts.append(Part(
        "D1", "SMBJ15CA", "Device", "D_TVS",
        "Diode_SMD", "D_SMB",
        "Littelfuse", "SMBJ15CA", "Bidirectional TVS 15V SMB", "SMB",
        "SMD", x=42.0, y=72.0, rot=0,
        pads={"1": "GND", "2": "+12V_FUSED"},
        sch_x=75, sch_y=130,
    ))
    parts.append(Part(
        "Q1", "AO3401A", "Transistor_FET", "AO3401A",
        "Package_TO_SOT_SMD", "SOT-23",
        "Alpha & Omega", "AO3401A", "P-MOSFET reverse-polarity protection", "SOT-23",
        "SMD", x=48.0, y=65.0, rot=0,
        pads={"1": "+12V_PROT", "2": "+12V_FUSED", "3": "GND"},  # G=3? SOT-23 AO3401: 1=G, 2=S, 3=D — remap below
        sch_x=95, sch_y=140,
    ))
    # AO3401A: Pin1=G, Pin2=S, Pin3=D. High-side reverse protect: Source=+12V_FUSED, Drain=+12V_PROT, Gate=GND
    parts[-1].pads = {"1": "GND", "2": "+12V_FUSED", "3": "+12V_PROT"}

    parts.append(Part(
        "C1", "47uF", "Device", "C",
        "Capacitor_SMD", "C_1206_3216Metric",
        "TDK", "C3216X5R1E476M160AC", "Bulk input cap 47uF 25V X5R", "1206",
        "SMD", x=55.0, y=72.0, rot=0,
        pads={"1": "+12V_PROT", "2": "GND"},
        sch_x=115, sch_y=130,
    ))
    parts.append(Part(
        "C2", "100nF", "Device", "C",
        "Capacitor_SMD", "C_0805_2012Metric",
        "Samsung", "CL21B104KBCNNNC", "Input HF bypass 100nF 50V X7R", "0805",
        "SMD", x=55.0, y=68.0, rot=0,
        pads={"1": "+12V_PROT", "2": "GND"},
        sch_x=115, sch_y=120,
    ))

    # ===== 5V buck TPS54302 =====
    parts.append(Part(
        "U2", "TPS54302", "Regulator_Switching", "TPS54302",
        "Package_TO_SOT_SMD", "SOT-23-6",
        "Texas Instruments", "TPS54302DDCR", "5V sync buck 3A", "SOT-23-6",
        "SMD", x=20.0, y=52.0, rot=0,
        # TPS54302 DDCR: 1=GND 2=SW 3=VIN 4=VSENSE 5=EN 6=BOOT
        pads={"1": "GND", "2": "SW5", "3": "+12V_PROT", "4": "FB5", "5": "+12V_PROT", "6": "BOOT5"},
        sch_x=40, sch_y=95,
    ))
    parts.append(Part(
        "L1", "4.7uH", "Device", "L",
        "Inductor_SMD", "L_Changjiang_FNR6040S",
        "Bourns", "SRN6045TA-4R7M", "Buck inductor 4.7uH >=3A", "6x6mm",
        "SMD", x=28.0, y=52.0, rot=0,
        pads={"1": "SW5", "2": "+5V"},
        sch_x=60, sch_y=100,
    ))
    parts.append(Part(
        "C3", "22uF", "Device", "C",
        "Capacitor_SMD", "C_0805_2012Metric",
        "Samsung", "CL21A226MQQNNNE", "5V output 22uF 6.3V X5R", "0805",
        "SMD", x=34.0, y=55.0, rot=0,
        pads={"1": "+5V", "2": "GND"},
        sch_x=80, sch_y=95,
    ))
    parts.append(Part(
        "C4", "10uF", "Device", "C",
        "Capacitor_SMD", "C_0805_2012Metric",
        "Samsung", "CL21A106KAYNNNE", "5V buck VIN 10uF 25V X5R", "0805",
        "SMD", x=14.0, y=55.0, rot=0,
        pads={"1": "+12V_PROT", "2": "GND"},
        sch_x=25, sch_y=85,
    ))
    parts.append(Part(
        "C5", "100nF", "Device", "C",
        "Capacitor_SMD", "C_0603_1608Metric",
        "Samsung", "CL10B104KB8NNNC", "BOOT bootstrap 100nF", "0603",
        "SMD", x=14.0, y=49.0, rot=0,
        pads={"1": "BOOT5", "2": "SW5"},
        sch_x=40, sch_y=80,
    ))
    parts.append(Part(
        "R1", "100k", "Device", "R",
        "Resistor_SMD", "R_0603_1608Metric",
        "Yageo", "RC0603FR-07100KL", "5V FB top 100k", "0603",
        "SMD", x=34.0, y=49.0, rot=0,
        pads={"1": "+5V", "2": "FB5"},
        sch_x=75, sch_y=85,
    ))
    parts.append(Part(
        "R2", "24.9k", "Device", "R",
        "Resistor_SMD", "R_0603_1608Metric",
        "Yageo", "RC0603FR-0724K9L", "5V FB bottom 24.9k (~5.0V)", "0603",
        "SMD", x=38.0, y=49.0, rot=0,
        pads={"1": "FB5", "2": "GND"},
        sch_x=75, sch_y=75,
    ))

    # ===== 3.3V buck AP63203WU =====
    parts.append(Part(
        "U3", "AP63203WU", "Regulator_Switching", "AP63203WU",
        "Package_TO_SOT_SMD", "TSOT-23-6",
        "Diodes Inc.", "AP63203WU-7", "3.3V sync buck 2A", "TSOT-23-6",
        "SMD", x=20.0, y=38.0, rot=0,
        # AP63203 datasheet TSOT26: 1=BST 2=GND 3=FB 4=EN 5=VIN 6=SW
        pads={"1": "BOOT3", "2": "GND", "3": "FB3", "4": "+12V_PROT", "5": "+12V_PROT", "6": "SW3"},
        sch_x=40, sch_y=55,
    ))
    parts.append(Part(
        "L2", "2.2uH", "Device", "L",
        "Inductor_SMD", "L_Changjiang_FNR6040S",
        "TDK", "VLS6045EX-2R2N", "Buck inductor 2.2uH >=2A (SRN6045 footprint)", "6x6mm",
        "SMD", x=28.0, y=38.0, rot=0,
        pads={"1": "SW3", "2": "+3V3"},
        sch_x=60, sch_y=60,
    ))
    parts.append(Part(
        "C6", "22uF", "Device", "C",
        "Capacitor_SMD", "C_0805_2012Metric",
        "Samsung", "CL21A226MQQNNNE", "3V3 output 22uF 6.3V X5R", "0805",
        "SMD", x=34.0, y=41.0, rot=0,
        pads={"1": "+3V3", "2": "GND"},
        sch_x=80, sch_y=55,
    ))
    parts.append(Part(
        "C7", "10uF", "Device", "C",
        "Capacitor_SMD", "C_0805_2012Metric",
        "Samsung", "CL21A106KAYNNNE", "3V3 buck VIN 10uF 25V X5R", "0805",
        "SMD", x=14.0, y=41.0, rot=0,
        pads={"1": "+12V_PROT", "2": "GND"},
        sch_x=25, sch_y=45,
    ))
    parts.append(Part(
        "C8", "100nF", "Device", "C",
        "Capacitor_SMD", "C_0603_1608Metric",
        "Samsung", "CL10B104KB8NNNC", "BST bootstrap 100nF", "0603",
        "SMD", x=14.0, y=35.0, rot=0,
        pads={"1": "BOOT3", "2": "SW3"},
        sch_x=40, sch_y=40,
    ))
    # AP63203 fixed 3.3V version may not need FB divider — AP63203WU is fixed 3.3V with FB to VOUT
    parts.append(Part(
        "R3", "0R", "Device", "R",
        "Resistor_SMD", "R_0603_1608Metric",
        "Yageo", "RC0603JR-070RL", "FB sense to +3V3 (fixed 3.3V)", "0603",
        "SMD", x=34.0, y=35.0, rot=0,
        pads={"1": "+3V3", "2": "FB3"},
        sch_x=75, sch_y=45,
    ))

    # ===== INA219 current sense =====
    parts.append(Part(
        "U1", "INA219AIDCNR", "Sensor_Energy", "INA219AxDCN",
        "Package_TO_SOT_SMD", "SOT-23-8",
        "Texas Instruments", "INA219AIDCNR", "High-side current/bus monitor I2C 0x40", "SOT-23-8",
        "SMD", x=48.0, y=52.0, rot=0,
        # TI DCN datasheet: 1=A1 2=A0 3=SDA 4=SCL 5=VIN- 6=VIN+ 7=GND 8=VS
        # (KiCad stock symbol pin names differ; PCB uses datasheet pad map)
        pads={
            "1": "GND", "2": "GND", "3": "GPIO21", "4": "GPIO22",
            "5": "+12V_RELAY_BUS", "6": "+12V_FUSED", "7": "GND", "8": "+3V3",
        },
        sch_x=150, sch_y=140,
    ))
    parts.append(Part(
        "R100", "0.1", "Device", "R",
        "Resistor_SMD", "R_2512_6332Metric",
        "Vishay", "WSL2512R1000FEA", "Shunt 0.1ohm 1% 1W 2512", "2512",
        "SMD", x=48.0, y=58.0, rot=0,
        pads={"1": "+12V_FUSED", "2": "+12V_RELAY_BUS"},
        sch_x=150, sch_y=155,
    ))
    parts.append(Part(
        "R4", "4.7k", "Device", "R",
        "Resistor_SMD", "R_0603_1608Metric",
        "Yageo", "RC0603FR-074K7L", "I2C SDA pull-up", "0603",
        "SMD", x=54.0, y=48.0, rot=0,
        pads={"1": "+3V3", "2": "GPIO21"},
        sch_x=170, sch_y=130,
    ))
    parts.append(Part(
        "R5", "4.7k", "Device", "R",
        "Resistor_SMD", "R_0603_1608Metric",
        "Yageo", "RC0603FR-074K7L", "I2C SCL pull-up", "0603",
        "SMD", x=54.0, y=45.0, rot=0,
        pads={"1": "+3V3", "2": "GPIO22"},
        sch_x=180, sch_y=130,
    ))
    parts.append(Part(
        "C9", "100nF", "Device", "C",
        "Capacitor_SMD", "C_0603_1608Metric",
        "Samsung", "CL10B104KB8NNNC", "INA219 Vs bypass", "0603",
        "SMD", x=54.0, y=55.0, rot=0,
        pads={"1": "+3V3", "2": "GND"},
        sch_x=165, sch_y=120,
    ))

    # ===== ESP32 + USB-UART =====
    # Module 3V3 rail: feed from AMS1117-3.3 LDO off +5V (ESP onboard needs ~3.3V on pin 2)
    # Spec: do NOT tie ESP onboard 3.3V LDO output to external +3V3 buck — we feed module VIN/3V3 pin
    # from a dedicated AMS1117-3.3 from +5V as +3V3_ESP, separate from +3V3 sensor rail.
    parts.append(Part(
        "U4", "ESP32-WROOM-32E", "RF_Module", "ESP32-WROOM-32E",
        "RF_Module", "ESP32-WROOM-32E",
        "Espressif", "ESP32-WROOM-32E-N4", "Wi-Fi/BT MCU module", "WROOM-32E",
        "SMD", x=82.0, y=52.0, rot=0,
        pads=dict(ESP32_PADS),
        sch_x=280, sch_y=100,
    ))
    parts.append(Part(
        "U5", "AMS1117-3.3", "Regulator_Linear", "AMS1117-3.3",
        "Package_TO_SOT_SMD", "SOT-223-3_TabPin2",
        "Advanced Monolithic", "AMS1117-3.3", "ESP32 3.3V LDO from +5V (isolated from +3V3 buck)", "SOT-223",
        "SMD", x=62.0, y=62.0, rot=0,
        pads={"1": "GND", "2": "+3V3_ESP", "3": "+5V"},
        sch_x=220, sch_y=140,
    ))
    parts.append(Part(
        "C10", "22uF", "Device", "C",
        "Capacitor_SMD", "C_0805_2012Metric",
        "Samsung", "CL21A226MQQNNNE", "ESP LDO output 22uF 6.3V X5R", "0805",
        "SMD", x=68.0, y=65.0, rot=0,
        pads={"1": "+3V3_ESP", "2": "GND"},
        sch_x=240, sch_y=135,
    ))
    parts.append(Part(
        "C11", "100nF", "Device", "C",
        "Capacitor_SMD", "C_0603_1608Metric",
        "Samsung", "CL10B104KB8NNNC", "ESP LDO HF", "0603",
        "SMD", x=68.0, y=61.0, rot=0,
        pads={"1": "+3V3_ESP", "2": "GND"},
        sch_x=240, sch_y=125,
    ))
    parts.append(Part(
        "C12", "10uF", "Device", "C",
        "Capacitor_SMD", "C_0805_2012Metric",
        "Samsung", "CL21A106KAYNNNE", "ESP LDO input 10uF 25V X5R", "0805",
        "SMD", x=58.0, y=65.0, rot=0,
        pads={"1": "+5V", "2": "GND"},
        sch_x=205, sch_y=135,
    ))

    parts.append(Part(
        "J3", "USB_C_Receptacle_USB2.0_16P", "Connector", "USB_C_Receptacle_USB2.0_16P",
        "Connector_USB", "USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal",
        "GCT", "USB4105-GF-A", "USB-C programming / UART", "USB-C 16P",
        "SMD", x=70.0, y=74.0, rot=180,
        pads={"A1": "GND", "A12": "GND", "B1": "GND", "B12": "GND",
              "A4": "+5V_USB", "A9": "+5V_USB", "B4": "+5V_USB", "B9": "+5V_USB",
              "A6": "USB_DP", "A7": "USB_DN", "B6": "USB_DP", "B7": "USB_DN",
              "A5": "CC1", "B5": "CC2"},
        sch_x=220, sch_y=60,
    ))
    parts.append(Part(
        "R6", "5.1k", "Device", "R",
        "Resistor_SMD", "R_0603_1608Metric",
        "Yageo", "RC0603FR-075K1L", "USB-C CC1 pulldown", "0603",
        "SMD", x=64.0, y=72.0, rot=0,
        pads={"1": "CC1", "2": "GND"},
        sch_x=200, sch_y=50,
    ))
    parts.append(Part(
        "R7", "5.1k", "Device", "R",
        "Resistor_SMD", "R_0603_1608Metric",
        "Yageo", "RC0603FR-075K1L", "USB-C CC2 pulldown", "0603",
        "SMD", x=64.0, y=69.0, rot=0,
        pads={"1": "CC2", "2": "GND"},
        sch_x=200, sch_y=40,
    ))
    parts.append(Part(
        "U6", "CH340C", "Interface_USB", "CH340C",
        "Package_SO", "SOIC-16_3.9x9.9mm_P1.27mm",
        "WCH", "CH340C", "USB-UART bridge (internal osc)", "SOIC-16",
        "SMD", x=62.0, y=52.0, rot=0,
        # CH340C: 1=GND 2=TXD 3=RXD 4=V3 5=UD+ 6=UD- 7/8=NC 13=DTR 14=RTS 16=VCC
        pads={
            "1": "GND", "2": "UART0_RXD", "3": "UART0_TXD", "4": "+3V3_ESP",
            "5": "USB_DP", "6": "USB_DN", "7": "unconnected", "8": "unconnected",
            "9": "unconnected", "10": "unconnected", "11": "unconnected", "12": "unconnected",
            # VCC from board +5V (buck) so Freerouting can use the +5V pour;
            # USB VBUS on J3 stays +5V_USB (tied locally) and does not need a ratsnest to U6.
            "13": "DTR", "14": "RTS", "15": "unconnected", "16": "+5V",
        },
        sch_x=250, sch_y=55,
    ))
    # Auto-reset DTR/RTS transistors
    parts.append(Part(
        "Q2", "2N7002", "Transistor_FET", "2N7002",
        "Package_TO_SOT_SMD", "SOT-23",
        "onsemi", "2N7002LT1G", "EN auto-reset via RTS", "SOT-23",
        "SMD", x=72.0, y=42.0, rot=0,
        pads={"1": "EN", "2": "GND", "3": "RTS"},  # D G S typical 2N7002: 1=G 2=S 3=D
        sch_x=300, sch_y=50,
    ))
    parts[-1].pads = {"1": "RTS", "2": "GND", "3": "EN"}
    parts.append(Part(
        "Q3", "2N7002", "Transistor_FET", "2N7002",
        "Package_TO_SOT_SMD", "SOT-23",
        "onsemi", "2N7002LT1G", "BOOT auto-reset via DTR", "SOT-23",
        "SMD", x=72.0, y=38.0, rot=0,
        pads={"1": "DTR", "2": "GND", "3": "GPIO0"},
        sch_x=320, sch_y=50,
    ))
    parts[-1].pads = {"1": "DTR", "2": "GND", "3": "GPIO0"}
    parts.append(Part(
        "R8", "10k", "Device", "R",
        "Resistor_SMD", "R_0603_1608Metric",
        "Yageo", "RC0603FR-0710KL", "EN pull-up", "0603",
        "SMD", x=76.0, y=42.0, rot=0,
        pads={"1": "+3V3_ESP", "2": "EN"},
        sch_x=300, sch_y=65,
    ))
    parts.append(Part(
        "R9", "10k", "Device", "R",
        "Resistor_SMD", "R_0603_1608Metric",
        "Yageo", "RC0603FR-0710KL", "GPIO0 pull-up", "0603",
        "SMD", x=76.0, y=38.0, rot=0,
        pads={"1": "+3V3_ESP", "2": "GPIO0"},
        sch_x=320, sch_y=65,
    ))
    parts.append(Part(
        "SW1", "BOOT", "Switch", "SW_Push",
        "Button_Switch_SMD", "SW_SPST_B3S-1000",
        "Omron", "B3S-1000", "BOOT button (GPIO0 to GND)", "6x6mm",
        "SMD", x=90.0, y=38.0, rot=0,
        pads={"1": "GPIO0", "2": "GND"},
        sch_x=340, sch_y=70,
    ))
    parts.append(Part(
        "SW2", "EN", "Switch", "SW_Push",
        "Button_Switch_SMD", "SW_SPST_B3S-1000",
        "Omron", "B3S-1000", "EN/RESET button", "6x6mm",
        "SMD", x=90.0, y=32.0, rot=0,
        pads={"1": "EN", "2": "GND"},
        sch_x=355, sch_y=70,
    ))

    # ===== Per-channel relays, drivers, isolators, feedback, protection =====
    relay_x0 = 12.0
    relay_pitch = 22.0
    for ch in CHANNELS:
        n = ch["n"]
        x = relay_x0 + (n - 1) * relay_pitch
        gpio_in = f"GPIO{ch['gpio_in']}"
        gpio_fb = f"GPIO{ch['gpio_fb']}"
        no_net = f"NO{n}"
        drv = f"DRV{n}"
        led_net = f"LED{n}"

        # Drive optocoupler PC817 (logic -> relay coil side)
        parts.append(Part(
            f"U{6+n}", f"PC817", "Isolator", "PC817",  # U7-U10
            "Package_SO", "SOP-4_4.4x2.6mm_P1.27mm",
            "Everlight", "EL3H7(C)(TA)-G", f"Drive isolator ch{n}", "SOP-4",
            "SMD", x=x, y=28.0, rot=0,
            # 1=Anode 2=Cathode 3=Emitter 4=Collector
            pads={"1": gpio_in, "2": "GND", "3": drv, "4": "+5V"},
            sch_x=40 + (n - 1) * 70, sch_y=-20,
        ))
        parts.append(Part(
            f"R{9+n}", "1k", "Device", "R",  # R10-R13 LED current
            "Resistor_SMD", "R_0603_1608Metric",
            "Yageo", "RC0603FR-071KL", f"Opto LED limiter IN{n}", "0603",
            "SMD", x=x - 4, y=28.0, rot=0,
            pads={"1": gpio_in, "2": f"OPTO_A{n}"},
            sch_x=30 + (n - 1) * 70, sch_y=-10,
        ))
        # Fix drive opto anode via series R — reconnect U pads
        parts[-2].pads = {"1": f"OPTO_A{n}", "2": "GND", "3": drv, "4": "+5V"}

        parts.append(Part(
            f"Q{3+n}", "2N7002", "Transistor_FET", "2N7002",  # Q4-Q7
            "Package_TO_SOT_SMD", "SOT-23",
            "onsemi", "2N7002LT1G", f"Relay low-side driver ch{n}", "SOT-23",
            "SMD", x=x + 5, y=28.0, rot=0,
            pads={"1": drv, "2": "GND", "3": f"COIL_LO{n}"},
            sch_x=55 + (n - 1) * 70, sch_y=-20,
        ))
        parts[-1].pads = {"1": drv, "2": "GND", "3": f"COIL_LO{n}"}
        parts.append(Part(
            f"R{13+n}", "10k", "Device", "R",  # R14-R17 gate pull-down
            "Resistor_SMD", "R_0603_1608Metric",
            "Yageo", "RC0603FR-0710KL", f"Driver gate pulldown ch{n}", "0603",
            "SMD", x=x + 5, y=24.0, rot=0,
            pads={"1": drv, "2": "GND"},
            sch_x=55 + (n - 1) * 70, sch_y=-35,
        ))

        parts.append(Part(
            f"K{n}", "SRD-05VDC-SL-C", "Relay", "Relay_SPDT",
            "Relay_THT", "Relay_SPDT_SANYOU_SRD_Series_Form_C",
            "Songle / Sanyou", "SRD-05VDC-SL-C", f"5V SPDT relay ch{n} ({ch['label']})", "SRD Form C",
            "Through-Hole", x=x, y=16.0, rot=0,
            # SRD Form C: 1=coil 2=coil 3=COM 4=NC 5=NO
            pads={"1": "+5V", "2": f"COIL_LO{n}", "3": "+12V_RELAY_BUS", "4": "unconnected", "5": no_net},
            sch_x=40 + (n - 1) * 70, sch_y=-55,
        ))
        parts.append(Part(
            f"D{1+n}", "1N4148W", "Diode", "1N4148W",  # D2-D5 flyback
            "Diode_SMD", "D_SOD-123",
            "onsemi", "1N4148W", f"Coil flyback ch{n}", "SOD-123",
            "SMD", x=x + 8, y=20.0, rot=90,
            pads={"1": f"COIL_LO{n}", "2": "+5V"},  # A=1 K=2
            sch_x=55 + (n - 1) * 70, sch_y=-55,
        ))

        # Feedback optocoupler ISO1-4
        parts.append(Part(
            f"ISO{n}", "PC817", "Isolator", "PC817",
            "Package_SO", "SOP-4_4.4x2.6mm_P1.27mm",
            "Everlight", "EL3H7(C)(TA)-G", f"Voltage feedback isolator {ch['name']}", "SOP-4",
            "SMD", x=x, y=8.0, rot=0,
            # 1=A 2=K 3=E 4=C ; C open-drain to GPIO (active-LOW when 12V present)
            pads={"1": f"FB_LED{n}", "2": "GND", "3": "GND", "4": gpio_fb},
            sch_x=40 + (n - 1) * 70, sch_y=-90,
        ))
        parts.append(Part(
            f"R{17+n}", "2.2k", "Device", "R",  # R18-R21
            "Resistor_SMD", "R_0805_2012Metric",
            "Yageo", "RC0805FR-072K2L", f"FB LED limiter 12V ch{n}", "0805",
            "SMD", x=x - 4, y=8.0, rot=0,
            pads={"1": no_net, "2": f"FB_LED{n}"},
            sch_x=30 + (n - 1) * 70, sch_y=-80,
        ))
        parts.append(Part(
            f"R{21+n}", "10k", "Device", "R",  # R22-R25 pull-ups
            "Resistor_SMD", "R_0603_1608Metric",
            "Yageo", "RC0603FR-0710KL", f"FB pull-up ch{n}", "0603",
            "SMD", x=x + 5, y=8.0, rot=0,
            pads={"1": "+3V3", "2": gpio_fb},
            sch_x=55 + (n - 1) * 70, sch_y=-90,
        ))

        # Output clamp + RF bypass + status LED
        parts.append(Part(
            f"D{5+n}", "S1M", "Diode", "1N4007",  # D6-D9 — use S1M SMA footprint
            "Diode_SMD", "D_SMA",
            "onsemi", "S1M", f"Output clamp ch{n}", "SMA",
            "SMD", x=x - 3, y=4.0, rot=0,
            pads={"1": "GND", "2": no_net},  # A to GND, K to NO
            sch_x=40 + (n - 1) * 70, sch_y=-115,
        ))
        parts.append(Part(
            f"C{12+n}", "10nF", "Device", "C",  # C13-C16
            "Capacitor_SMD", "C_0805_2012Metric",
            "Samsung", "CL21B103KBANNNC", f"RF bypass NO{n}", "0805",
            "SMD", x=x + 2, y=4.0, rot=0,
            pads={"1": no_net, "2": "GND"},
            sch_x=50 + (n - 1) * 70, sch_y=-115,
        ))
        parts.append(Part(
            f"LED{n}", "GREEN", "Device", "LED",
            "LED_SMD", "LED_0805_2012Metric",
            "Kingbright", "KP-2012CGCK", f"Status LED {ch['label']}", "0805",
            "SMD", x=x + 6, y=4.0, rot=0,
            # KiCad LED: 1=K 2=A ; A<-NO, K->R->GND
            pads={"1": led_net, "2": no_net},
            sch_x=60 + (n - 1) * 70, sch_y=-115,
        ))
        parts.append(Part(
            f"R{25+n}", "2.2k", "Device", "R",  # R26-R29
            "Resistor_SMD", "R_0603_1608Metric",
            "Yageo", "RC0603FR-072K2L", f"Status LED limiter ch{n}", "0603",
            "SMD", x=x + 9, y=4.0, rot=0,
            pads={"1": "GND", "2": led_net},
            sch_x=70 + (n - 1) * 70, sch_y=-115,
        ))

    # Fix U numbering collision: CH340 is U6, drive optos were U7-U10 — OK
    # AMS1117 is U5, ESP is U4 — OK

    # AT-14 output: pluggable Phoenix MSTBA header (screw plug for field 5-wire run)
    # PCB header: MSTBA 2,5/5-G-5,08 (1757271). Mate: MSTB 2,5/5-ST-5,08 (1757048) — see ACCESSORIES.
    parts.append(Part(
        "J2", "Screw_Terminal_01x05", "Connector", "Screw_Terminal_01x05",
        "Connector_Phoenix_MSTB", "PhoenixContact_MSTBA_2,5_5-G-5,08_1x05_P5.08mm_Horizontal",
        "Phoenix Contact", "1757271",
        "5-pin pluggable header to AT-14: GND, ant1..ant4 (MSTBA 2,5/5-G-5,08)",
        "MSTBA 2,5/5-G-5,08",
        "Through-Hole", x=50.0, y=2.2, rot=0,
        pads={"1": "GND", "2": "NO1", "3": "NO2", "4": "NO3", "5": "NO4"},
        sch_x=180, sch_y=-130,
    ))

    # Mounting holes (mechanical, no BOM electrical)
    for i, (mx, my) in enumerate([(3.5, 3.5), (126.5, 3.5), (3.5, 86.5), (126.5, 86.5)], start=1):
        parts.append(Part(
            f"H{i}", "MountingHole_M3", "Mechanical", "MountingHole",
            "MountingHole", "MountingHole_3.2mm_M3",
            "—", "—", "M3 mounting hole", "M3",
            "Through-Hole", x=mx, y=my, rot=0,
            pads={}, exclude_bom=True,
            sch_x=380, sch_y=140 - i * 10,
        ))

    return parts


def bom_rows(parts: list[Part]) -> list[dict]:
    """Collapse identical MPN rows for PCBWay BOM."""
    groups: dict[tuple, dict] = {}
    for p in parts:
        if p.exclude_bom or p.ref.startswith("H"):
            continue
        if p.value == "unconnected":
            continue
        key = (p.mpn, p.footprint, p.value)
        if key not in groups:
            groups[key] = {
                "designators": [],
                "mfr": p.mfr,
                "mpn": p.mpn,
                "desc": p.description if p.description else p.value,
                "value": p.value,
                "pkg": p.pkg,
                "footprint": f"{p.footprint_lib}:{p.footprint}",
                "type": p.part_type,
            }
        groups[key]["designators"].append(p.ref)
    rows = []
    for i, g in enumerate(sorted(groups.values(), key=lambda x: x["designators"][0]), start=1):
        rows.append({
            "Item #": i,
            "Designator": ",".join(sorted(g["designators"], key=lambda r: (r[0], int(''.join(filter(str.isdigit, r)) or 0)))),
            "Qty": len(g["designators"]),
            "Manufacturer": g["mfr"],
            "Mfg Part #": g["mpn"],
            "Description / Value": f"{g['desc']} / {g['value']}",
            "Package / Footprint": f"{g['pkg']} ({g['footprint']})",
            "Type (SMD/Through-Hole)": g["type"],
        })
    return rows


# Field accessories (not PCB-mounted) — order with board kit for AT-14 cable
AT14_OUTPUT_ACCESSORIES = [
    {
        "Designator": "J2-PLUG",
        "Qty": 1,
        "Manufacturer": "Phoenix Contact",
        "Mfg Part #": "1757048",
        "Description": "Mating screw plug for J2 — MSTB 2,5/5-ST-5,08 (5 wires to AT-14)",
        "Notes": "Screw clamp 0.14–2.5 mm²; mates with PCB header 1757271",
    },
]


def accessory_rows() -> list[dict]:
    return [dict(r) for r in AT14_OUTPUT_ACCESSORIES]
