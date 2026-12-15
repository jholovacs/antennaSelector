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

    # Floorplan 130x90 — bucks stay LEFT; channels start at x=28 so they don't collide.
    # ESP @ (110,50) rot 270° → body ~x≥96.
    place = {
        "J1": (10, 82), "F1": (20, 85), "D1": (50, 88), "Q1": (36, 76),
        "C1": (60, 88), "C2": (54, 82),
        "U2": (10, 70), "L1": (20, 70), "C3": (26, 73), "C4": (5, 73), "C5": (5, 67),
        "R1": (26, 67), "R2": (30, 67),
        "U3": (10, 60), "L2": (20, 60), "C6": (26, 63), "C7": (5, 63), "C8": (5, 57),
        "R3": (26, 57),
        "U1": (40, 70), "R100": (46, 76), "R4": (48, 66), "R5": (48, 63), "C9": (48, 73),
        "U5": (64, 78), "C10": (74, 82), "C11": (74, 77), "C12": (58, 74),
        "J3": (95, 86), "R6": (84, 88), "R7": (84, 84),
        "U6": (100, 68),
        "Q2": (90, 64), "R8": (86, 64),
        "Q3": (90, 58), "R9": (86, 58),
        "SW1": (108, 82), "SW2": (118, 80),
        "U4": (122, 50),
        "J2": (75.32, 2.2),
        "H1": (3.5, 3.5), "H2": (126.5, 3.5), "H3": (3.5, 86.5), "H4": (126.5, 86.5),
    }
    # MKDS mouth = local +Y → rot=180 on top edge aims openings off-board
    rotations = {"U4": 270.0, "J2": 180.0}

    for ch in CHANNELS:
        n = ch["n"]
        x = 22.0 + (n - 1) * 22.0  # 22,44,66,88
        place[f"R{9+n}"] = (x - 6.0, 50)
        place[f"U{6+n}"] = (x, 50)
        place[f"Q{3+n}"] = (x + 8.0, 50)
        place[f"R{13+n}"] = (x + 8.0, 45.5)
        place[f"K{n}"] = (x, 30)
        place[f"D{1+n}"] = (x + 1.95, 41.5)
        place[f"R{17+n}"] = (x - 6.0, 19.5)
        place[f"ISO{n}"] = (x, 19.5)
        place[f"R{21+n}"] = (x + 6.0, 19.5)
        place[f"D{5+n}"] = (x - 6.5, 15.0)
        place[f"C{12+n}"] = (x - 1.5, 17.0)
        place[f"LED{n}"] = (x + 3.5, 15.0)
        place[f"R{25+n}"] = (x + 8.0, 17.0)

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
    # J2 rot=180: pad1 GND at 75.32, pad5 at 55 — labels inland of body
    j2_pitch = 5.08
    pin_x = {1: 75.32, 2: 70.24, 3: 65.16, 4: 60.08, 5: 55.00}
    add_text(board, "1 GND", pin_x[1], 9.2, 1.0)
    add_text(board, "2 ant1", pin_x[2], 9.2, 0.7)
    add_text(board, "3 ant2", pin_x[3], 9.2, 0.7)
    add_text(board, "4 ant3", pin_x[4], 9.2, 0.7)
    add_text(board, "5 ant4", pin_x[5], 9.2, 0.7)
    add_text(board, "GND", pin_x[1], 11.6, 1.2)
    add_text(board, "GND", 82.0, 2.2, 1.3)  # side callout right of pin1
    add_text(board, "J2 AT-14 OUT  (screw terminal)", 65.16, 14.2, 0.75)
    add_text(board, "10m", pin_x[2], 13.4, 0.55)
    add_text(board, "20m", pin_x[3], 13.4, 0.55)
    add_text(board, "VU-V", pin_x[4], 13.4, 0.55)
    add_text(board, "VU-H", pin_x[5], 13.4, 0.55)
    add_text(board, "BOOT", 100, 77, 0.7)
    add_text(board, "EN", 114, 77, 0.7)
    # Open belt below drivers / above power+USB — not under components
    add_text(board, "AT-14 WiFi Controller", 65, 55.5, 1.6)
    add_text(board, "KJ5SKJ  Rev A", 65, 58.5, 1.3)
    add_text(board, "130 x 90 mm", 65, 61.0, 1.0)
    add_text(board, "ESP ANT", 122, 48, 0.7)
    for ch in CHANNELS:
        add_text(board, ch["name"], 22 + (ch["n"] - 1) * 22, 34, 0.65)

    gnd = get_net("GND")
    p12 = get_net("+12V_PROT")
    relay = get_net("+12V_RELAY_BUS")
    p5 = get_net("+5V")
    p33 = get_net("+3V3")

    xmax = 107.0  # stop before ESP body (~x≥108.4 at U4=122)
    make_zone(board, gnd, pcbnew.In1_Cu, 1, 1, xmax, h - 1)
    make_zone(board, p12, pcbnew.In2_Cu, 1, 55, 80, h - 1, clearance=0.35, min_w=0.4)
    make_zone(board, relay, pcbnew.In2_Cu, 18, 24, xmax, 40, clearance=0.35, min_w=0.5, pri=1)
    zg = make_zone(board, gnd, pcbnew.F_Cu, 1, 1, xmax, h - 1)
    try:
        zg.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    except Exception:
        pass
    make_zone(board, p33, pcbnew.B_Cu, 1, 1, 90, h - 1)
    make_zone(board, gnd, pcbnew.B_Cu, 90, 1, w - 1, h - 1)
    make_zone(board, p5, pcbnew.F_Cu, 18, 28, xmax, 55, clearance=0.35, min_w=0.4, pri=1)
    make_zone(board, relay, pcbnew.F_Cu, 18, 26, xmax, 40, clearance=0.35, min_w=0.5, pri=2)

    for x in (12, 34, 56, 78, 100):
        for y in (12.0, 22.0, 36.0, 56.0, 74.0, 82.0):
            add_via(board, float(x), float(y), gnd)

    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    board.Save(str(PCB_PATH))
    print(f"Wrote {PCB_PATH} {w}x{h}mm fp={len(fps)} nets={len(nets)}")
    return PCB_PATH


if __name__ == "__main__":
    generate_pcb()
