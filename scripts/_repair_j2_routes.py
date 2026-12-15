"""J2 fanout at rot=0 — NO1 on B.Cu to avoid NO2 corridor clash."""
from __future__ import annotations

from pathlib import Path

import pcbnew

PCB = Path(__file__).resolve().parents[1] / "at14-wifi-controller.kicad_pcb"

ROUTES_F = {
    "GND": (6.0, 56.0, 12.0),
    "NO2": (8.4, 51.19, 15.16),
    "NO3": (9.6, 72.00, 12.44),
    "NO4": (10.8, 83.50, 15.00),
}
NO1_PAD_VIA = (60.08, 5.0)
NO1_CH_VIA = (40.0, 13.63)


def mm(v: float) -> int:
    return int(pcbnew.FromMM(v))


def to_mm(v: int) -> float:
    return float(pcbnew.ToMM(v))


def main() -> None:
    board = pcbnew.LoadBoard(str(PCB))
    j2 = board.FindFootprintByReference("J2")
    pads = {p.GetNetname(): p for p in j2.Pads()}
    nets = set(ROUTES_F) | {"NO1"}

    tracks = list(board.GetTracks())
    to_remove = []
    for t in tracks:
        net = t.GetNetname()
        if net not in nets:
            continue
        if t.GetClass() == "PCB_VIA":
            x, y = to_mm(t.GetPosition().x), to_mm(t.GetPosition().y)
            if y < 11.5 and 48 <= x <= 86:
                to_remove.append(t)
            if net == "NO1" and (
                (abs(x - 60.08) < 0.5 and y < 12)
                or (abs(x - 40.0) < 0.5 and abs(y - 13.63) < 0.5)
                or (abs(x - 70.24) < 0.5 and y < 12)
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
            or any(y < 14 and 35 <= x <= 72 for x, y in pts)
        ):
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
    print(f"cleared {len(uniq)}")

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
        print(f"{net}: rail y={rail_y} -> ({ax},{ay})")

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
    print(f"NO1: B.Cu {NO1_PAD_VIA} -> {NO1_CH_VIA}")

    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    board.Save(str(PCB))
    print("saved")


if __name__ == "__main__":
    main()
