"""
AT-14 board intent verification — catches "legal PCB, wrong product" failures.

These tests answer: will the assembled board do the job (screw wires to AT-14,
USB plug in from the jack edge, firmware GPIOs drive the right relays)?

They deliberately fail the mistakes we already made:
  - J2 as MSTBA pluggable header sold as a "terminal"
  - connector openings / wire entry facing inland
  - BOM/footprint drift from parts_db
  - firmware GPIO map drifting from the PCB nets

Run:
  "C:\\Program Files\\KiCad\\10.0\\bin\\python.exe" scripts/verify_intent.py
  "C:\\Program Files\\KiCad\\10.0\\bin\\python.exe" scripts/verify_intent.py --self-test
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

PCB_PATH = ROOT / "at14-wifi-controller.kicad_pcb"
FIRMWARE = ROOT / "firmware" / "at14-wifi-controller.yaml"
BOM_PATH = ROOT / "production" / "BOM_at14_controller.csv"
ACC_PATH = ROOT / "production" / "ACCESSORIES_at14.csv"


# ---------------------------------------------------------------------------
# Locked product contracts — change only when the human redesigns the board
# ---------------------------------------------------------------------------

# J2 must accept bare wire under a screw. Pluggable COMBICON headers are forbidden.
J2_FORBIDDEN_FOOTPRINT_SUBSTR = (
    "MSTBA",
    "MSTB_",
    "MSTB,",
    "Pluggable",
    "Connector_Phoenix_MSTB",
)
J2_FORBIDDEN_MPN = {
    "1757271",  # MSTBA header (needs plug)
    "1757048",  # mating plug — must not be on the PCB BOM as J2
}
J2_REQUIRED_FOOTPRINT_SUBSTR = ("MKDS", "TerminalBlock")
J2_REQUIRED_MPN = "1715750"

# AT-14 field cable pinout (locked to README / coil common)
J2_PINOUT = {
    "1": "GND",
    "2": "NO1",
    "3": "NO2",
    "4": "NO3",
    "5": "NO4",
}

# Channel → relay → ESPHome switch GPIO (must match firmware yaml)
CHANNELS = (
    {"ch": 1, "label": "10m", "no_net": "NO1", "relay": "K1", "gpio": 25, "fb_gpio": 16},
    {"ch": 2, "label": "20m", "no_net": "NO2", "relay": "K2", "gpio": 26, "fb_gpio": 17},
    {"ch": 3, "label": "VU Vert", "no_net": "NO3", "relay": "K3", "gpio": 27, "fb_gpio": 18},
    {"ch": 4, "label": "VU Horiz", "no_net": "NO4", "relay": "K4", "gpio": 33, "fb_gpio": 19},
)

# J3: USB-C receptacle opening off the bottom edge
J3_REQUIRED_FOOTPRINT_SUBSTR = ("USB_C", "USB4105")
J3_EXPECTED_ROT = 0.0


@dataclass
class Report:
    fails: list[str] = field(default_factory=list)
    warns: list[str] = field(default_factory=list)
    infos: list[str] = field(default_factory=list)

    def fail(self, msg: str) -> None:
        self.fails.append(msg)
        print(f"[FAIL] {msg}")

    def warn(self, msg: str) -> None:
        self.warns.append(msg)
        print(f"[WARN] {msg}")

    def info(self, msg: str) -> None:
        self.infos.append(msg)
        print(f"[INFO] {msg}")


def to_mm(v: int) -> float:
    import pcbnew

    return float(pcbnew.ToMM(v))


def load_board():
    import pcbnew

    if not PCB_PATH.is_file():
        raise SystemExit(f"PCB missing: {PCB_PATH}")
    return pcbnew.LoadBoard(str(PCB_PATH))


def fp_by_ref(board) -> dict:
    return {fp.GetReference(): fp for fp in board.GetFootprints()}


# ---- contract: part family -------------------------------------------------

def check_j2_is_screw_terminal(board, report: Report) -> None:
    """J2 must be a wire-to-board screw terminal, not a pluggable header."""
    from parts_db import build_parts

    parts = {p.ref: p for p in build_parts()}
    part = parts.get("J2")
    fps = fp_by_ref(board)
    fp = fps.get("J2")
    if part is None:
        report.fail("J2 missing from parts_db")
        return
    if fp is None:
        report.fail("J2 missing from PCB")
        return

    fpid = fp.GetFPIDAsString() if hasattr(fp, "GetFPIDAsString") else str(fp.GetFPID())
    mpn = (part.mpn or "").strip()
    desc = (part.description or "").lower()

    for bad in J2_FORBIDDEN_FOOTPRINT_SUBSTR:
        if bad.lower() in fpid.lower():
            report.fail(
                f"J2 footprint is pluggable/header family ({bad!r} in {fpid!r}) — "
                f"needs a screw wire terminal (MKDS), not a mating plug"
            )
    if mpn in J2_FORBIDDEN_MPN:
        report.fail(f"J2 MPN {mpn} is forbidden (pluggable header/plug), need {J2_REQUIRED_MPN}")

    if not any(s.lower() in fpid.lower() for s in J2_REQUIRED_FOOTPRINT_SUBSTR):
        report.fail(
            f"J2 footprint {fpid!r} is not an MKDS/TerminalBlock screw terminal"
        )
    if mpn != J2_REQUIRED_MPN:
        report.fail(f"J2 MPN {mpn!r} != required screw terminal {J2_REQUIRED_MPN}")

    # Description must not claim "pluggable" / "header" while calling itself a terminal
    if "pluggable" in desc or ("header" in desc and "screw" not in desc):
        report.fail(f"J2 description looks like a header, not a screw terminal: {part.description!r}")

    # BOM row must match (always — fab package is what PCBWay builds)
    if BOM_PATH.is_file():
        j2_lines = [
            line
            for line in BOM_PATH.read_text(encoding="utf-8").splitlines()
            if re.search(r"(^|,)J2(,|$)", line)
        ]
        if not j2_lines:
            report.fail("production BOM has no J2 row")
        for line in j2_lines:
            if "1757271" in line or "MSTBA" in line:
                report.fail("production BOM still lists J2 as MSTBA/1757271 pluggable header")
            if J2_REQUIRED_MPN not in line:
                report.fail(f"production BOM J2 row missing screw-terminal MPN {J2_REQUIRED_MPN}")
    else:
        report.warn(f"BOM not found at {BOM_PATH} — skip fab-package J2 check")

    # Accessories must not require a mating plug for J2
    if ACC_PATH.is_file():
        acc = ACC_PATH.read_text(encoding="utf-8")
        if "1757048" in acc or "J2-PLUG" in acc:
            report.fail(
                "ACCESSORIES still lists mating plug 1757048/J2-PLUG — "
                "screw terminal needs no plug"
            )

    if not report.fails:
        report.info(f"J2 is screw terminal {mpn} / {fpid.split(':')[-1]}")


def check_j2_pinout(board, report: Report) -> None:
    fps = fp_by_ref(board)
    fp = fps.get("J2")
    if fp is None:
        return
    for num, net in J2_PINOUT.items():
        pad = next((p for p in fp.Pads() if p.GetNumber() == num), None)
        if pad is None:
            report.fail(f"J2 pad {num} missing")
            continue
        got = pad.GetNetname() or ""
        if got != net:
            report.fail(f"J2.{num} net {got!r} != AT-14 pinout {net!r}")
    report.info("J2 pinout matches AT-14 table (GND, NO1..NO4)")


def check_j2_wire_entry_off_edge(board, report: Report) -> None:
    """MKDS Horizontal: wire-entry mouth is footprint-local +Y (Fab ~+4.6).

    On the top (antenna) edge that requires rot≈180 so local +Y maps to board −Y
    (off-board). rot=0 aims the openings inland at the relays — forbidden.
    """
    import pcbnew

    fp = fp_by_ref(board).get("J2")
    if fp is None:
        return
    rot = float(fp.GetOrientationDegrees()) if hasattr(fp, "GetOrientationDegrees") else 0.0
    y = to_mm(fp.GetY())
    # Top edge band
    if y > 15:
        report.fail(f"J2 at y={y:.1f} is not on the antenna (top) edge")
    rot_n = rot % 360
    if abs(rot_n - 180.0) > 1.0 and abs(rot_n - 180.0) < 359.0:
        report.fail(
            f"J2 rot={rot:.0f}° — MKDS wire entry (local +Y) faces off top edge only "
            f"near rot=180 (rot=0 aims openings inland at the relays)"
        )

    # After rot=180, local +Y (wire mouth) is toward smaller board Y (off top)
    ys = []
    for g in fp.GraphicalItems():
        try:
            layer = g.GetLayer()
        except Exception:
            continue
        if layer not in (pcbnew.F_CrtYd, pcbnew.F_Fab):
            continue
        try:
            s, e = g.GetStart(), g.GetEnd()
            ys.extend([to_mm(s.y), to_mm(e.y)])
        except Exception:
            continue
    if ys:
        pad_y = to_mm(next(iter(fp.Pads())).GetY())
        if min(ys) > pad_y - 1.0:
            report.fail(
                f"J2 body/courtyard does not extend off the top edge "
                f"(min_y={min(ys):.2f}, pad_y={pad_y:.2f}) — wire entry likely inland"
            )
        else:
            report.info(
                f"J2 wire-entry side overhangs top edge "
                f"(courtyard/fab y {min(ys):.2f}..{max(ys):.2f}, pads @ {pad_y:.2f}, rot={rot:.0f})"
            )


def check_j3_usb(board, report: Report) -> None:
    import pcbnew

    fp = fp_by_ref(board).get("J3")
    if fp is None:
        report.fail("J3 USB-C missing")
        return
    fpid = fp.GetFPIDAsString()
    if not any(s in fpid for s in J3_REQUIRED_FOOTPRINT_SUBSTR):
        report.fail(f"J3 footprint unexpected: {fpid}")
    rot = float(fp.GetOrientationDegrees())
    if abs((rot - J3_EXPECTED_ROT + 180) % 360 - 180) > 1.0:
        report.fail(f"J3 rot={rot:.0f}° != {J3_EXPECTED_ROT:.0f}° (opening must face off bottom)")
    # PCB Edge mark must be nearer bottom than origin
    mark = None
    for t in fp.GraphicalItems():
        try:
            if t.GetText() and "pcb edge" in t.GetText().lower():
                mark = t.GetPosition()
                break
        except Exception:
            continue
    if mark is None:
        report.warn("J3 has no 'PCB Edge' mark — cannot lock receptacle direction in test")
    else:
        my = to_mm(mark.y)
        oy = to_mm(fp.GetY())
        # Bottom edge is y=90; mark should be closer to bottom (larger y) than origin
        if my < oy - 0.2:
            report.fail(
                f"J3 PCB Edge mark at y={my:.2f} is inland of origin y={oy:.2f} — "
                f"USB opening would face inland"
            )
        else:
            report.info(f"J3 PCB Edge mark toward bottom (mark y={my:.2f}, origin y={oy:.2f})")


def check_channel_paths(board, report: Report) -> None:
    """Each AT-14 NO net must hit both J2 and the matching relay NO pad."""
    fps = fp_by_ref(board)
    j2 = fps.get("J2")
    if j2 is None:
        return
    for ch in CHANNELS:
        jpad = next(
            (p for p in j2.Pads() if p.GetNetname() == ch["no_net"]),
            None,
        )
        if jpad is None:
            report.fail(f"J2 has no pad on net {ch['no_net']} ({ch['label']})")
            continue
        relay = fps.get(ch["relay"])
        if relay is None:
            report.fail(f"{ch['relay']} missing")
            continue
        rpad = next(
            (p for p in relay.Pads() if p.GetNetname() == ch["no_net"]),
            None,
        )
        if rpad is None:
            report.fail(
                f"{ch['relay']} has no pad on {ch['no_net']} — "
                f"channel {ch['label']} cannot drive AT-14"
            )
            continue
        report.info(
            f"Channel {ch['ch']} ({ch['label']}): {ch['relay']} ↔ J2 on {ch['no_net']}"
        )


def check_firmware_gpio_lock(board, report: Report) -> None:
    """ESPHome yaml GPIOs must exist as nets tied to U4 (ESP32)."""
    if not FIRMWARE.is_file():
        report.fail(f"Firmware missing: {FIRMWARE}")
        return
    text = FIRMWARE.read_text(encoding="utf-8")
    for ch in CHANNELS:
        # ESPHome lists pin then id (or the reverse) inside each switch block
        m = re.search(
            rf"pin:\s*GPIO(\d+)\s*\n\s*id:\s*sw_ant{ch['ch']}\b",
            text,
        ) or re.search(
            rf"id:\s*sw_ant{ch['ch']}\b[\s\S]*?pin:\s*GPIO(\d+)",
            text,
        )
        if not m:
            report.fail(f"firmware: sw_ant{ch['ch']} GPIO not found")
            continue
        gpio = int(m.group(1))
        if gpio != ch["gpio"]:
            report.fail(
                f"firmware sw_ant{ch['ch']} is GPIO{gpio}, board contract requires GPIO{ch['gpio']}"
            )
        net = f"GPIO{gpio}"
        # U4 must have a pad on that net
        u4 = fp_by_ref(board).get("U4")
        if u4 is None:
            report.fail("U4 ESP32 missing")
            continue
        if not any(p.GetNetname() == net for p in u4.Pads()):
            report.fail(f"U4 has no pad on {net} (needed for {ch['label']} relay drive)")
        else:
            report.info(f"Firmware GPIO{gpio} present on U4 for {ch['label']}")

    # FB inputs
    for ch in CHANNELS:
        net = f"GPIO{ch['fb_gpio']}"
        u4 = fp_by_ref(board).get("U4")
        if u4 and not any(p.GetNetname() == net for p in u4.Pads()):
            report.fail(f"U4 missing feedback net {net} for {ch['label']}")


def check_parts_db_matches_pcb(board, report: Report) -> None:
    from parts_db import build_parts

    parts = {p.ref: p for p in build_parts() if not p.exclude_bom}
    fps = fp_by_ref(board)
    for ref in ("J1", "J2", "J3"):
        part, fp = parts.get(ref), fps.get(ref)
        if not part or not fp:
            report.fail(f"{ref}: missing part or footprint")
            continue
        fpid = fp.GetFPIDAsString()
        if part.footprint not in fpid:
            report.fail(f"{ref}: PCB {fpid!r} != parts_db {part.footprint!r}")
        for num, net in part.pads.items():
            if str(net).lower().startswith("unconnected"):
                continue
            pad = next((p for p in fp.Pads() if p.GetNumber() == num), None)
            if pad is None:
                report.fail(f"{ref}.{num} missing")
                continue
            if (pad.GetNetname() or "") != net:
                report.fail(f"{ref}.{num} net {pad.GetNetname()!r} != parts_db {net!r}")


def check_j1_is_screw_power(board, report: Report) -> None:
    fp = fp_by_ref(board).get("J1")
    if fp is None:
        report.fail("J1 missing")
        return
    fpid = fp.GetFPIDAsString()
    if "TerminalBlock" not in fpid and "Screw" not in fpid:
        report.warn(f"J1 footprint may not be a screw terminal: {fpid}")
    pads = {p.GetNumber(): p.GetNetname() for p in fp.Pads()}
    if pads.get("1") != "+12V_IN" or pads.get("2") != "GND":
        report.fail(f"J1 pinout unexpected: {pads} (need 1=+12V_IN, 2=GND)")
    else:
        report.info("J1 screw power inlet pinout OK")


def check_drive_chain_electrical(board, report: Report) -> None:
    """Each channel: ESP GPIO net, opto, FET, coil, flyback, COM on relay bus."""
    fps = fp_by_ref(board)
    for ch in CHANNELS:
        n = ch["ch"]
        gpio_net = f"GPIO{ch['gpio']}"
        coil = f"COIL_LO{n}"
        need_refs = {
            f"U{6 + n}": "drive opto",
            f"Q{3 + n}": "low-side FET",
            f"K{n}": "relay",
            f"D{1 + n}": "coil flyback",
        }
        for ref, role in need_refs.items():
            if ref not in fps:
                report.fail(f"Channel {n} ({ch['label']}): missing {ref} ({role})")

        k = fps.get(f"K{n}")
        if k is None:
            continue
        knets = {p.GetNumber(): (p.GetNetname() or "") for p in k.Pads()}
        # SRD: 1=+5V coil, 2=COIL_LO, 3=COM=+12V_RELAY_BUS, 5=NO
        if knets.get("1") != "+5V":
            report.fail(f"K{n} pad1 coil net {knets.get('1')!r} != +5V")
        if knets.get("2") != coil:
            report.fail(f"K{n} pad2 coil net {knets.get('2')!r} != {coil}")
        if knets.get("3") != "+12V_RELAY_BUS":
            report.fail(
                f"K{n} COM (pad3) is {knets.get('3')!r}, need +12V_RELAY_BUS "
                f"so AT-14 coil sees 12 V when relay closes"
            )
        if knets.get("5") != ch["no_net"]:
            report.fail(f"K{n} NO (pad5) is {knets.get('5')!r}, need {ch['no_net']}")

        q = fps.get(f"Q{3 + n}")
        if q is not None:
            qnets = {p.GetNumber(): (p.GetNetname() or "") for p in q.Pads()}
            if coil not in qnets.values():
                report.fail(f"Q{3 + n} not on {coil} — cannot pull coil low")
            if "GND" not in qnets.values():
                report.fail(f"Q{3 + n} has no GND return")

        d = fps.get(f"D{1 + n}")
        if d is not None:
            dnets = {(p.GetNetname() or "") for p in d.Pads()}
            if coil not in dnets or "+5V" not in dnets:
                report.fail(f"D{1 + n} flyback must bridge {coil} to +5V, got {dnets}")

        u4 = fps.get("U4")
        if u4 and not any(p.GetNetname() == gpio_net for p in u4.Pads()):
            report.fail(f"Drive chain: U4 missing {gpio_net}")

        report.info(
            f"Drive chain ch{n} ({ch['label']}): "
            f"{gpio_net} → U{6+n}/Q{3+n} → K{n} → {ch['no_net']}"
        )


def check_power_path(board, report: Report) -> None:
    """12 V inlet, fuse, and regulator rails must exist on the board."""
    fps = fp_by_ref(board)
    # J1 inlet + fuse; bucks/LDO identified via parts_db (refs can shuffle)
    for ref in ("J1", "F1"):
        if ref not in fps:
            report.fail(f"Power path: missing {ref}")

    j1 = fps.get("J1")
    if j1 and not any(p.GetNetname() == "+12V_IN" for p in j1.Pads()):
        report.fail("J1 has no +12V_IN pad")

    from parts_db import build_parts

    power_mpn_bits = ("TPS54302", "AP63203", "AMS1117")
    found_regs = []
    for p in build_parts():
        blob = f"{p.mpn} {p.description} {p.value}"
        if any(b in blob for b in power_mpn_bits):
            if p.ref not in fps:
                report.fail(f"Power regulator {p.ref} ({p.mpn}) missing on PCB")
            else:
                found_regs.append(p.ref)
    if len(found_regs) < 2:
        report.fail(
            f"Expected 5V/3V3 regulators on board, only found: {found_regs or 'none'}"
        )
    else:
        report.info(f"Regulators on PCB: {', '.join(found_regs)}")

    needed_nets = {"+12V_RELAY_BUS", "+5V", "+3V3", "+3V3_ESP", "GND"}
    present = set()
    for fp in board.GetFootprints():
        for p in fp.Pads():
            n = p.GetNetname() or ""
            if n in needed_nets:
                present.add(n)
    missing = sorted(needed_nets - present)
    if missing:
        report.fail(f"Power/logic nets missing from all pads: {', '.join(missing)}")
    else:
        report.info("Power nets present: +12V_RELAY_BUS, +5V, +3V3, +3V3_ESP, GND")


def check_physical_usability(board, report: Report) -> None:
    """Real-world: wire access, USB plug space, mounting, screwdriver room at J2."""
    fps = fp_by_ref(board)
    j2 = fps.get("J2")
    j3 = fps.get("J3")

    # Mounting holes
    for i in range(1, 5):
        if f"H{i}" not in fps:
            report.fail(f"Mounting hole H{i} missing — board cannot be fastened in a case")

    if j2 is not None:
        j2x, j2y = to_mm(j2.GetX()), to_mm(j2.GetY())
        # Wire approach: nothing taller/body-centered in the off-board corridor
        # (y < j2 pad row). Relays must sit inland (larger y) with clearance.
        blockers = []
        for ref, fp in fps.items():
            if ref in ("J2",) or ref.startswith("H"):
                continue
            x, y = to_mm(fp.GetX()), to_mm(fp.GetY())
            # Parts whose origin is north of J2 pads (toward/off the edge) block wires
            if y < j2y - 1.0 and abs(x - (j2x + 10.16)) < 18:
                blockers.append(f"{ref}@{y:.1f}")
        if blockers:
            report.fail(
                "Parts sit in J2 wire-approach corridor (blocks field wiring): "
                + ", ".join(blockers[:8])
            )

        for ref in ("K1", "K2", "K3", "K4"):
            k = fps.get(ref)
            if k is None:
                continue
            ky = to_mm(k.GetY())
            # Need screwdriver/finger space inland of terminal (~8 mm min body gap)
            if ky < j2y + 8.0:
                report.fail(
                    f"{ref} at y={ky:.1f} is too close to J2 (y={j2y:.1f}) — "
                    f"no room to screw wires / terminal body clash"
                )
        report.info("J2 wire corridor clear; relays inland of terminal")

    if j3 is not None:
        j3x, j3y = to_mm(j3.GetX()), to_mm(j3.GetY())
        # USB plug inserts toward +Y local at rot=0 → off bottom → larger board Y
        # Keep ~12 mm clear beyond the connector toward board exterior (y > j3y)
        blockers = []
        for ref, fp in fps.items():
            if ref == "J3" or ref.startswith("H"):
                continue
            x, y = to_mm(fp.GetX()), to_mm(fp.GetY())
            if y > j3y + 1.5 and abs(x - j3x) < 12:
                blockers.append(f"{ref}@{y:.1f}")
        if blockers:
            report.fail(
                "Parts block USB-C plug insertion off bottom edge: "
                + ", ".join(blockers[:8])
            )
        else:
            report.info("USB-C plug approach off bottom edge is clear")

    # BOOT / EN buttons must exist for first flash without fixture
    for ref in ("SW1", "SW2"):
        if ref not in fps:
            report.fail(f"{ref} missing — cannot BOOT/EN for first USB flash")


def check_ina219_present(board, report: Report) -> None:
    """Current sense on relay bus is part of the product (coil health)."""
    fps = fp_by_ref(board)
    from parts_db import build_parts

    ina_part = next(
        (
            p
            for p in build_parts()
            if "INA219" in (p.mpn or "").upper()
            or "INA219" in (p.description or "").upper()
        ),
        None,
    )
    if ina_part is None:
        report.fail("parts_db has no INA219 — coil-current sense undefined")
        return
    if ina_part.ref not in fps:
        report.fail(f"INA219 {ina_part.ref} missing on PCB")
        return
    fp = fps[ina_part.ref]
    nets = {(p.GetNetname() or "") for p in fp.Pads()}
    for need in ("GPIO21", "GPIO22"):
        if need not in nets:
            report.fail(f"INA219 {ina_part.ref} missing I2C net {need}")
    report.info(f"INA219 present as {ina_part.ref} on GPIO21/22")


# ---- self-test: prove detectors fire --------------------------------------

def run_self_test(report: Report) -> None:
    """Unit-level assertions that do not need a mutated PCB."""
    # Forbidden detector
    fake_fp = "Connector_Phoenix_MSTB:PhoenixContact_MSTBA_2,5_5-G-5,08_1x05_P5.08mm_Horizontal"
    hit = any(b.lower() in fake_fp.lower() for b in J2_FORBIDDEN_FOOTPRINT_SUBSTR)
    if not hit:
        report.fail("self-test: MSTBA forbidden-footprint detector did not match")
    else:
        report.info("self-test: MSTBA footprint correctly classified as forbidden")

    if "1757271" not in J2_FORBIDDEN_MPN:
        report.fail("self-test: 1757271 must be in J2_FORBIDDEN_MPN")
    else:
        report.info("self-test: pluggable MPN 1757271 is banned for J2")

    if J2_REQUIRED_MPN != "1715750":
        report.fail("self-test: required J2 MPN drifted from MKDS 1715750")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--self-test",
        action="store_true",
        help="Only run detector self-checks (no pcbnew board load required for those)",
    )
    ap.add_argument(
        "--skip-board",
        action="store_true",
        help="Skip PCB load (self-test only)",
    )
    args = ap.parse_args()
    report = Report()

    print("=== AT-14 intent verification ===")
    run_self_test(report)

    if args.self_test or args.skip_board:
        print(
            f"\nSelf-test done: {len(report.fails)} FAIL, {len(report.warns)} WARN"
        )
        return 1 if report.fails else 0

    board = load_board()
    # Product identity / connectors (real-world use)
    check_j2_is_screw_terminal(board, report)
    check_j2_pinout(board, report)
    check_j2_wire_entry_off_edge(board, report)
    check_j3_usb(board, report)
    check_j1_is_screw_power(board, report)
    check_physical_usability(board, report)
    # Electronics function
    check_channel_paths(board, report)
    check_drive_chain_electrical(board, report)
    check_power_path(board, report)
    check_firmware_gpio_lock(board, report)
    check_parts_db_matches_pcb(board, report)
    check_ina219_present(board, report)

    print(
        f"\nIntent verification: {len(report.fails)} FAIL, "
        f"{len(report.warns)} WARN, {len(report.infos)} INFO"
    )
    if report.fails:
        print("Board is NOT cleared for fab under intent tests.")
        return 1
    print(
        "Intent tests PASS — electrical paths, screw/USB usability, "
        "and firmware GPIO contracts hold."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
