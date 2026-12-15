"""Flip J2 so MKDS wire openings face off the top edge.

KiCad Phoenix MKDS Horizontal: wire-entry mouth is footprint-local +Y
(Fab front at ~+4.6 mm). On the top edge that means rot=180, not rot=0.

Pad1 stays AT-14 pin1 (GND). After 180°, place origin at old pad5 X so the
pad row stays in the same board span (55..75.32) with pin order mirrored.

Do NOT Y-mirror the STEP — that undoes the 180° flip in previews.
"""
from __future__ import annotations

from pathlib import Path

import pcbnew

PCB = Path(__file__).resolve().parents[1] / "at14-wifi-controller.kicad_pcb"

# Keep pad cloud centered on the same span as before (55.00 .. 75.32).
J2_X = 75.32  # pad1 origin after 180° → pad5 lands at 55.00
J2_Y = 2.2
J2_ROT = 180.0

# Inland pin legends (board Y larger = toward relays). Keys = silk text.
PIN_SILK = {
    "1 GND": (75.32, 9.2),
    "2 ant1": (70.24, 9.2),
    "3 ant2": (65.16, 9.2),
    "4 ant3": (60.08, 9.2),
    "5 ant4": (55.00, 9.2),
}
GND_CALLOUTS = {
    # large inland under pin1
    (55.0, 11.6): (75.32, 11.6),
    # side callout at pad height — move to right of new pin1
    (48.5, 2.2): (82.0, 2.2),
}

# Fanout rails (unchanged channel anchors); NO1 via follows new pad2 X.
ROUTES_F = {
    "GND": (6.0, 56.0, 12.0),
    "NO2": (8.4, 51.19, 15.16),
    "NO3": (9.6, 72.00, 12.44),
    "NO4": (10.8, 83.50, 15.00),
}
NO1_PAD_VIA = (70.24, 5.0)
NO1_CH_VIA = (40.0, 13.63)


def mm(v: float) -> int:
    return int(pcbnew.FromMM(v))


def to_mm(v: int) -> float:
    return float(pcbnew.ToMM(v))


def main() -> None:
    board = pcbnew.LoadBoard(str(PCB))
    j2 = board.FindFootprintByReference("J2")
    if j2 is None:
        raise SystemExit("J2 missing")

    print(
        f"before J2 ({to_mm(j2.GetX()):.2f},{to_mm(j2.GetY()):.2f}) "
        f"rot={j2.GetOrientationDegrees()}"
    )
    j2.SetOrientation(pcbnew.EDA_ANGLE(J2_ROT, pcbnew.DEGREES_T))
    j2.SetPosition(pcbnew.VECTOR2I(mm(J2_X), mm(J2_Y)))
    print(
        f"after  J2 ({to_mm(j2.GetX()):.2f},{to_mm(j2.GetY()):.2f}) "
        f"rot={j2.GetOrientationDegrees()}"
    )
    for p in j2.Pads():
        print(
            f"  pad {p.GetNumber()} {p.GetNetname():8} "
            f"@ ({to_mm(p.GetX()):.2f},{to_mm(p.GetY()):.2f})"
        )

    # --- silk ---
    for t in board.GetDrawings():
        if t.GetClass() != "PCB_TEXT" or t.GetLayer() != pcbnew.F_SilkS:
            continue
        txt = t.GetText()
        if txt in PIN_SILK:
            x, y = PIN_SILK[txt]
            t.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
            print(f"silk {txt!r} -> {x},{y}")
            continue
        if txt == "GND":
            ox, oy = round(to_mm(t.GetX()), 1), round(to_mm(t.GetY()), 1)
            for (sx, sy), (nx, ny) in GND_CALLOUTS.items():
                if abs(ox - sx) < 0.6 and abs(oy - sy) < 0.6:
                    t.SetPosition(pcbnew.VECTOR2I(mm(nx), mm(ny)))
                    print(f"silk GND ({ox},{oy}) -> ({nx},{ny})")
                    break

    # --- clear old J2 fanout, re-lay ---
    pads = {p.GetNetname(): p for p in j2.Pads()}
    nets = set(ROUTES_F) | {"NO1"}
    to_remove = []
    for t in board.GetTracks():
        net = t.GetNetname()
        if net not in nets:
            continue
        if t.GetClass() == "PCB_VIA":
            x, y = to_mm(t.GetPosition().x), to_mm(t.GetPosition().y)
            if y < 11.5 and 48 <= x <= 86:
                to_remove.append(t)
            if net == "NO1" and (
                (y < 12 and 55 <= x <= 76)
                or (abs(x - 40.0) < 0.5 and abs(y - 13.63) < 0.5)
            ):
                to_remove.append(t)
            continue
        s, e = t.GetStart(), t.GetEnd()
        pts = [(to_mm(s.x), to_mm(s.y)), (to_mm(e.x), to_mm(e.y))]
        if any(y < 11.5 and 48 <= x <= 86 for x, y in pts):
            to_remove.append(t)
            continue
        if net == "NO1" and (
            t.GetLayer() == pcbnew.B_Cu
            or any(y < 14 and 35 <= x <= 76 for x, y in pts)
        ):
            to_remove.append(t)

    seen: set[int] = set()
    for t in to_remove:
        i = id(t)
        if i in seen:
            continue
        seen.add(i)
        board.Remove(t)
    print(f"cleared {len(seen)} old J2 fanout items")

    def add_track(a, b, netcode, lyr, w=0.4):
        tr = pcbnew.PCB_TRACK(board)
        tr.SetStart(pcbnew.VECTOR2I(mm(a[0]), mm(a[1])))
        tr.SetEnd(pcbnew.VECTOR2I(mm(b[0]), mm(b[1])))
        tr.SetWidth(mm(w))
        tr.SetLayer(lyr)
        tr.SetNetCode(netcode)
        board.Add(tr)

    def add_via(x, y, netcode):
        via = pcbnew.PCB_VIA(board)
        via.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
        via.SetViaType(pcbnew.VIATYPE_THROUGH)
        via.SetDrill(mm(0.3))
        via.SetWidth(mm(0.55))
        via.SetNetCode(netcode)
        via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        board.Add(via)

    for net, (rail_y, ax, ay) in ROUTES_F.items():
        p = pads[net]
        px, py = to_mm(p.GetX()), to_mm(p.GetY())
        nc = p.GetNetCode()
        w = 0.5 if net == "GND" else 0.4
        add_track((px, py), (px, rail_y), nc, pcbnew.F_Cu, w)
        add_track((px, rail_y), (ax, rail_y), nc, pcbnew.F_Cu, w)
        add_track((ax, rail_y), (ax, ay), nc, pcbnew.F_Cu, w)
        print(f"{net}: ({px:.2f},{py:.2f}) rail y={rail_y} -> ({ax},{ay})")

    p = pads["NO1"]
    px, py = to_mm(p.GetX()), to_mm(p.GetY())
    nc = p.GetNetCode()
    vx, vy = NO1_PAD_VIA
    cx, cy = NO1_CH_VIA
    add_track((px, py), (vx, vy), nc, pcbnew.F_Cu, 0.4)
    add_via(vx, vy, nc)
    add_track((vx, vy), (cx, cy), nc, pcbnew.B_Cu, 0.4)
    add_via(cx, cy, nc)
    add_track((cx, cy), (26.61, cy), nc, pcbnew.F_Cu, 0.5)
    print(f"NO1: ({px:.2f},{py:.2f}) B.Cu {NO1_PAD_VIA} -> {NO1_CH_VIA}")

    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    board.Save(str(PCB))
    print("saved")


if __name__ == "__main__":
    main()
