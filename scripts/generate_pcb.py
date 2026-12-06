"""
4-layer AT-14 Wi-Fi controller PCB via pcbnew.
Board: 120 x 80 mm (100x80 target expanded for ESP32 antenna keep-out + 4x SRD).
"""
from __future__ import annotations

import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

import pcbnew  # noqa: E402
from kicad_paths import FOOTPRINTS, PCB_PATH  # noqa: E402
from parts_db import BOARD_H_MM, BOARD_W_MM, CHANNELS, build_parts  # noqa: E402


def mm(x: float) -> int:
    return int(round(pcbnew.FromMM(float(x))))


def to_mm(v: int) -> float:
    return float(pcbnew.ToMM(v))


def add_track(board, x1, y1, x2, y2, width_mm, layer, net):
    if abs(x1 - x2) < 0.02 and abs(y1 - y2) < 0.02:
        return None
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(pcbnew.VECTOR2I(mm(x1), mm(y1)))
    t.SetEnd(pcbnew.VECTOR2I(mm(x2), mm(y2)))
    t.SetWidth(mm(width_mm))
    t.SetLayer(layer)
    if net is not None:
        t.SetNet(net)
    board.Add(t)
    return t


def add_via(board, x, y, net, drill=0.3, diameter=0.6):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
    v.SetDrill(mm(drill))
    v.SetWidth(mm(diameter))
    if net is not None:
        v.SetNet(net)
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    board.Add(v)
    return v


def add_text(board, text, x, y, size=0.85):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(text)
    t.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
    t.SetLayer(pcbnew.F_SilkS)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(0.12))
    board.Add(t)


def make_zone(board, net, layer, x0, y0, x1, y1, clearance=0.3, min_w=0.25, pri=0):
    z = pcbnew.ZONE(board)
    if net is not None:
        z.SetNet(net)
    z.SetLayer(layer)
    z.SetLocalClearance(mm(clearance))
    z.SetMinThickness(mm(min_w))
    z.SetAssignedPriority(pri)
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(mm(0.4))
    z.SetThermalReliefSpokeWidth(mm(0.4))
    o = z.Outline()
    o.NewOutline()
    for c in [
        pcbnew.VECTOR2I(mm(x0), mm(y0)),
        pcbnew.VECTOR2I(mm(x1), mm(y0)),
        pcbnew.VECTOR2I(mm(x1), mm(y1)),
        pcbnew.VECTOR2I(mm(x0), mm(y1)),
    ]:
        o.Append(c)
    board.Add(z)
    return z


def manhattan(board, net, x1, y1, x2, y2, w, layer, bend="hv"):
    if bend == "hv":
        add_track(board, x1, y1, x2, y1, w, layer, net)
        add_track(board, x2, y1, x2, y2, w, layer, net)
    else:
        add_track(board, x1, y1, x1, y2, w, layer, net)
        add_track(board, x1, y2, x2, y2, w, layer, net)


def pad_xy(fp, num: str):
    for pad in fp.Pads():
        if pad.GetNumber() == num:
            p = pad.GetPosition()
            return to_mm(p.x), to_mm(p.y), pad.GetNet()
    return None


def generate_pcb() -> Path:
    if PCB_PATH.exists():
        PCB_PATH.unlink()

    board = pcbnew.NewBoard(str(PCB_PATH))
    board.SetCopperLayerCount(4)
    board.SetLayerName(pcbnew.In1_Cu, "GND")
    board.SetLayerName(pcbnew.In2_Cu, "+12V_PWR")

    ds = board.GetDesignSettings()
    ds.m_TrackMinWidth = mm(0.15)
    ds.m_MinClearance = mm(0.2)
    ds.m_ViasMinSize = mm(0.6)
    ds.m_ViasMinDrill = mm(0.3)
    ds.m_CopperEdgeClearance = mm(0.4)
    ds.m_HoleClearance = mm(0.25)

    w, h = BOARD_W_MM, BOARD_H_MM

    def edge(x1, y1, x2, y2):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(pcbnew.VECTOR2I(mm(x1), mm(y1)))
        s.SetEnd(pcbnew.VECTOR2I(mm(x2), mm(y2)))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(mm(0.1))
        board.Add(s)

    edge(0, 0, w, 0)
    edge(w, 0, w, h)
    edge(w, h, 0, h)
    edge(0, h, 0, 0)

    nets: dict[str, pcbnew.NETINFO_ITEM] = {}

    def get_net(name: str):
        if not name or name == "unconnected":
            return None
        if name not in nets:
            ni = pcbnew.NETINFO_ITEM(board, name)
            board.Add(ni)
            nets[name] = ni
        return nets[name]

    # Floorplan on 120x90 — keep clear band above J2 for Freerouting
    # ESP at right, rot 270°, antenna keepout off right edge
    place = {
        "J1": (10, 82), "F1": (28, 82), "D1": (46, 84), "Q1": (42, 76),
        "C1": (54, 84), "C2": (48, 80),
        "U2": (10, 64), "L1": (20, 64), "C3": (28, 67), "C4": (5, 67), "C5": (5, 61),
        "R1": (28, 61), "R2": (32, 61),
        "U3": (10, 52), "L2": (20, 52), "C6": (28, 55), "C7": (5, 55), "C8": (5, 49),
        "R3": (28, 49),
        "U1": (42, 64), "R100": (42, 71), "R4": (50, 60), "R5": (50, 57), "C9": (50, 67),
        "U5": (62, 74), "C10": (70, 77), "C11": (70, 73), "C12": (56, 70),
        "J3": (82, 84), "R6": (74, 85), "R7": (74, 82),
        "U6": (74, 64),
        "Q2": (78, 58), "Q3": (78, 53), "R8": (74, 58), "R9": (74, 53),
        "SW1": (62, 48), "SW2": (70, 48),
        "U4": (100, 50),
        # Pluggable MSTBA on bottom edge (body ~+10.5 mm into board); keep clear band
        "J2": (50.0, 2.2),
        "H1": (3.5, 3.5), "H2": (116.5, 3.5), "H3": (3.5, 86.5), "H4": (116.5, 86.5),
    }
    rotations = {"U4": 270.0}

    for ch in CHANNELS:
        n = ch["n"]
        # 22 mm pitch keeps K4 clear of ESP body; columns stay left of x≈80
        x = 12.0 + (n - 1) * 22.0
        # Driver row — spread R / opto / FET to avoid SOP-4 courtyards
        place[f"R{9+n}"] = (x - 7.0, 44)
        place[f"U{6+n}"] = (x, 44)
        place[f"Q{3+n}"] = (x + 8.0, 44)
        place[f"R{13+n}"] = (x + 8.0, 39.5)
        place[f"K{n}"] = (x, 28)
        place[f"D{1+n}"] = (x + 12.5, 32)  # flyback clear of relay + FET
        # Feedback isolators — clear of MSTBA body (~y≤13) and SRD courtyards
        place[f"R{17+n}"] = (x - 7.0, 21)
        place[f"ISO{n}"] = (x, 21)
        place[f"R{21+n}"] = (x + 7.0, 21)
        # Output clamp / RF / LED just above J2 body
        place[f"D{5+n}"] = (x - 7.5, 16.5)
        place[f"C{12+n}"] = (x - 2.5, 16.5)
        place[f"LED{n}"] = (x + 2.5, 16.5)
        place[f"R{25+n}"] = (x + 7.5, 16.5)

    fps = {}
    for p in build_parts():
        fp = pcbnew.FootprintLoad(str(FOOTPRINTS / f"{p.footprint_lib}.pretty"), p.footprint)
        if fp is None:
            print("WARN missing", p.ref)
            continue
        x, y = place.get(p.ref, (p.x, p.y))
        rot = rotations.get(p.ref, p.rot)
        fp.SetReference(p.ref)
        fp.SetValue(p.value)
        fp.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
        fp.SetOrientation(pcbnew.EDA_ANGLE(rot, pcbnew.DEGREES_T))
        try:
            fp.Value().SetVisible(False)
            if p.ref[0] in "RCD" and p.ref not in {"R100", "D1"}:
                fp.Reference().SetVisible(False)
        except Exception:
            pass
        for pad in fp.Pads():
            nn = p.pads.get(pad.GetNumber())
            if nn == "unconnected":
                pad.SetNet(None)
            elif nn:
                pad.SetNet(get_net(nn))
        if p.ref == "J3":
            for pad in fp.Pads():
                if pad.GetNumber() in {"S1", "S2", "S3", "S4", "SH", "0"}:
                    pad.SetNet(get_net("GND"))
        board.Add(fp)
        fps[p.ref] = fp

    add_text(board, "+12V", 4, 76)
    add_text(board, "GND", 12, 76)
    add_text(board, "J1", 8, 74, 0.7)
    # J2 pinout on pad centers (5.08 mm): 1=GND, 2..5 = ant coils
    j2_x0, j2_pitch = 50.0, 5.08
    for i, lab in enumerate(["1 GND", "2 ant1", "3 ant2", "4 ant3", "5 ant4"]):
        add_text(board, lab, j2_x0 + i * j2_pitch, 0.7, 0.55)
    add_text(board, "J2 AT-14 OUT  (plug MSTB 2,5/5-ST)", 60.16, 14.2, 0.75)
    add_text(board, "10m", j2_x0 + 1 * j2_pitch, 13.4, 0.55)
    add_text(board, "20m", j2_x0 + 2 * j2_pitch, 13.4, 0.55)
    add_text(board, "VU-V", j2_x0 + 3 * j2_pitch, 13.4, 0.55)
    add_text(board, "VU-H", j2_x0 + 4 * j2_pitch, 13.4, 0.55)
    add_text(board, "AT-14 WiFi Controller  KJ5SKJ  Rev A  120x90", 40, 88.5, 0.95)
    add_text(board, "ESP ANT", 112, 48, 0.7)
    for ch in CHANNELS:
        add_text(board, ch["name"], 12 + (ch["n"] - 1) * 22, 32, 0.65)

    gnd = get_net("GND")
    p12 = get_net("+12V_PROT")
    relay = get_net("+12V_RELAY_BUS")
    p5 = get_net("+5V")
    p33 = get_net("+3V3")

    xmax = 92.0
    make_zone(board, gnd, pcbnew.In1_Cu, 1, 1, xmax, h - 1)
    make_zone(board, p12, pcbnew.In2_Cu, 1, 48, 78, h - 1, clearance=0.35, min_w=0.4)
    make_zone(board, relay, pcbnew.In2_Cu, 1, 18, xmax, 30, clearance=0.35, min_w=0.5, pri=1)
    make_zone(board, gnd, pcbnew.F_Cu, 1, 1, xmax, h - 1)
    make_zone(board, p33, pcbnew.B_Cu, 1, 1, 72, h - 1)
    make_zone(board, gnd, pcbnew.B_Cu, 72, 1, xmax, h - 1)
    # Wide +5V pour covering bucks + relay coils (helps Freerouting power nets)
    make_zone(board, p5, pcbnew.F_Cu, 4, 24, xmax, 48, clearance=0.3, min_w=0.4, pri=1)
    make_zone(board, relay, pcbnew.F_Cu, 4, 20, xmax, 33, clearance=0.3, min_w=0.5, pri=2)

    for x in range(10, 90, 14):
        for y in (16.0, 36.0, 52.0, 68.0, 80.0):
            add_via(board, float(x), float(y), gnd)

    # Leave coil / USB / shunt as ratsnest — Freerouting handles them better than fixed stubs
    # that collide with nearby pads (DRV / USB clearance).

    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    board.Save(str(PCB_PATH))
    print(f"Wrote {PCB_PATH} {w}x{h}mm fp={len(fps)} nets={len(nets)}")
    return PCB_PATH


if __name__ == "__main__":
    generate_pcb()
