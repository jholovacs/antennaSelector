"""Orient J2 so the MSTBA plug faces off the antenna-terminal (top) edge.

KiCad MSTBA Horizontal: body sits in +local Y (inland at rot=0 on the top
edge); mating face is toward -local Y (off the top edge). rot=0 is correct.
rot=180 put the openings inland — wrong for AT-14 cable exit.
"""
from __future__ import annotations

from pathlib import Path

import pcbnew

PCB = Path(__file__).resolve().parents[1] / "at14-wifi-controller.kicad_pcb"

J2_X = 55.0  # pin1 GND on the left
J2_Y = 2.2
J2_ROT = 0.0

# Channel anchors left by Freerouting (same hole Xs as rot=0 pads)
ANCHORS = {
    "GND": (56.0, 12.0),
    "NO1": (50.95, 13.63),
    "NO2": (51.19, 15.16),
    "NO3": (72.00, 12.44),
    "NO4": (83.50, 15.00),
}


def mm(v: float) -> int:
    return int(pcbnew.FromMM(v))


def to_mm(v: int) -> float:
    return float(pcbnew.ToMM(v))


def near_pad(x: float, y: float, holes: list[tuple[float, float]], r: float = 1.0) -> bool:
    return any((x - hx) ** 2 + (y - hy) ** 2 <= r * r for hx, hy in holes)


def main() -> None:
    board = pcbnew.LoadBoard(str(PCB))
    j2 = board.FindFootprintByReference("J2")
    print(
        f"Before: pos=({to_mm(j2.GetX()):.2f},{to_mm(j2.GetY()):.2f}) "
        f"rot={j2.GetOrientationDegrees()}"
    )

    j2.SetOrientation(pcbnew.EDA_ANGLE(J2_ROT, pcbnew.DEGREES_T))
    j2.SetPosition(pcbnew.VECTOR2I(mm(J2_X), mm(J2_Y)))
    pads = list(j2.Pads())
    holes = [(to_mm(p.GetX()), to_mm(p.GetY())) for p in pads]
    print(
        f"After: pos=({to_mm(j2.GetX()):.2f},{to_mm(j2.GetY()):.2f}) "
        f"rot={j2.GetOrientationDegrees()}"
    )
    for p in pads:
        print(
            f"  pad {p.GetNumber()} ({to_mm(p.GetX()):.2f},{to_mm(p.GetY()):.2f}) "
            f"{p.GetNetname()}"
        )

    j2_nets = set(ANCHORS)
    tracks = list(board.GetTracks())
    to_remove = []
    for t in tracks:
        net = t.GetNetname()
        if net not in j2_nets:
            continue
        if t.GetClass() == "PCB_VIA":
            x, y = to_mm(t.GetPosition().x), to_mm(t.GetPosition().y)
            if y < 11.5 and 48 <= x <= 86:
                to_remove.append(t)
            if net == "NO1" and abs(x - 70.24) < 0.5 and y < 12:
                to_remove.append(t)
            if net == "NO1" and abs(x - 40.0) < 0.5 and abs(y - 13.63) < 0.5:
                to_remove.append(t)
            continue
        s, e = t.GetStart(), t.GetEnd()
        pts = [(to_mm(s.x), to_mm(s.y)), (to_mm(e.x), to_mm(e.y))]
        if any(y < 11.5 and 48 <= x <= 86 for x, y in pts):
            to_remove.append(t)
            continue
        # prior NO1 B.Cu jumpers
        if net == "NO1" and t.GetLayer() == pcbnew.B_Cu:
            if any(y < 16 and 35 <= x <= 75 for x, y in pts):
                to_remove.append(t)
        if net == "NO1" and any(abs(x - 40.0) < 0.5 and abs(y - 13.63) < 0.5 for x, y in pts):
            to_remove.append(t)
        if any(near_pad(x, y, holes, r=0.9) for x, y in pts):
            to_remove.append(t)

    seen: set[int] = set()
    uniq = []
    for t in to_remove:
        i = id(t)
        if i not in seen:
            seen.add(i)
            uniq.append(t)
    for t in uniq:
        board.Remove(t)
    print(f"cleared {len(uniq)} fanout items")

    def add_track(a, b, netcode, lyr=None, w=0.5):
        tr = pcbnew.PCB_TRACK(board)
        tr.SetStart(pcbnew.VECTOR2I(mm(a[0]), mm(a[1])))
        tr.SetEnd(pcbnew.VECTOR2I(mm(b[0]), mm(b[1])))
        tr.SetWidth(mm(w))
        tr.SetLayer(pcbnew.F_Cu if lyr is None else lyr)
        tr.SetNetCode(netcode)
        board.Add(tr)

    # Staggered rails; pads already line up with channel Xs so spans stay short
    rail = {"GND": 6.0, "NO1": 7.2, "NO2": 8.4, "NO3": 9.6, "NO4": 10.8}
    for p in pads:
        net = p.GetNetname()
        if net not in ANCHORS:
            continue
        px, py = to_mm(p.GetX()), to_mm(p.GetY())
        ax, ay = ANCHORS[net]
        ry = rail[net]
        nc = p.GetNetCode()
        w = 0.5 if net == "GND" else 0.4
        add_track((px, py), (px, ry), nc, w=w)
        add_track((px, ry), (ax, ry), nc, w=w)
        add_track((ax, ry), (ax, ay), nc, w=w)
        print(f"  routed {net}: ({px:.2f},{py:.2f}) -> ({ax:.2f},{ay:.2f})")

    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    board.Save(str(PCB))
    print(f"Saved {PCB} (copper)")

    # Silk: original L→R order with pin1 GND on the left
    board = pcbnew.LoadBoard(str(PCB))
    mapping = {
        "GND": (55.00, 13.4),
        "10m": (60.08, 13.4),
        "20m": (65.16, 13.4),
        "VU-V": (70.24, 13.4),
        "VU-H": (75.32, 13.4),
    }
    for t in list(board.GetDrawings()):
        if t.GetClass() != "PCB_TEXT" or t.GetLayer() != pcbnew.F_SilkS:
            continue
        txt = t.GetText()
        if txt in mapping and to_mm(t.GetY()) < 16:
            x, y = mapping[txt]
            t.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
            print(f"  silk {txt!r} -> ({x},{y})")
        if txt == "GND" and abs(to_mm(t.GetX()) - 80.5) < 1.5:
            t.SetPosition(pcbnew.VECTOR2I(mm(49.0), mm(7.0)))
            print("  side GND -> (49,7)")
    board.Save(str(PCB))
    print(f"Saved {PCB} (silk)")


if __name__ == "__main__":
    main()
