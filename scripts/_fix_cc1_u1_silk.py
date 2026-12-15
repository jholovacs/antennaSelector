"""Dogleg CC1 around R7; stitch U1.7; flip J2 silk labels.

Snapshot tracks before any Remove — KiCad SWIG iterators die after Remove.
"""
from __future__ import annotations

from pathlib import Path

import pcbnew

PCB = Path(__file__).resolve().parents[1] / "at14-wifi-controller.kicad_pcb"


def mm(v: float) -> int:
    return int(pcbnew.FromMM(v))


def to_mm(v: int) -> float:
    return float(pcbnew.ToMM(v))


def main() -> None:
    board = pcbnew.LoadBoard(str(PCB))
    tracks = list(board.GetTracks())
    drawings = list(board.GetDrawings())

    via_xy = None
    to_remove = []
    for t in tracks:
        net = t.GetNetname()
        if t.GetClass() == "PCB_VIA":
            if net == "CC1":
                x, y = to_mm(t.GetPosition().x), to_mm(t.GetPosition().y)
                if abs(x - 83.17) < 0.3 and abs(y - 81) < 0.3:
                    via_xy = (x, y)
            continue
        if net != "CC1" or t.GetLayer() != pcbnew.F_Cu:
            continue
        s, e = t.GetStart(), t.GetEnd()
        xs = [to_mm(s.x), to_mm(e.x)]
        ys = [to_mm(s.y), to_mm(e.y)]
        if abs(xs[0] - 83.17) < 0.25 and abs(xs[1] - 83.17) < 0.25 and min(ys) > 80:
            to_remove.append(t)
    for t in to_remove:
        board.Remove(t)
    print(f"removed {len(to_remove)} CC1 F.Cu vertical(s); via={via_xy}")

    r6 = board.FindFootprintByReference("R6")
    r6p = next(p for p in r6.Pads() if p.GetNetname() == "CC1")
    rx, ry = to_mm(r6p.GetX()), to_mm(r6p.GetY())
    if via_xy is None:
        raise SystemExit("CC1 via near R6 column not found")

    def add(a, b, nc, w=0.25):
        tr = pcbnew.PCB_TRACK(board)
        tr.SetStart(pcbnew.VECTOR2I(mm(a[0]), mm(a[1])))
        tr.SetEnd(pcbnew.VECTOR2I(mm(b[0]), mm(b[1])))
        tr.SetWidth(mm(w))
        tr.SetLayer(pcbnew.F_Cu)
        tr.SetNetCode(nc)
        board.Add(tr)

    vx, vy = via_xy
    lx = vx - 1.6
    nc = r6p.GetNetCode()
    add((vx, vy), (lx, vy), nc)
    add((lx, vy), (lx, ry), nc)
    add((lx, ry), (rx, ry), nc)
    print(f"CC1 dogleg -> ({rx:.2f},{ry:.2f})")

    mapping = {
        "GND": (75.32, 13.4),
        "10m": (70.24, 13.4),
        "20m": (65.16, 13.4),
        "VU-V": (60.08, 13.4),
        "VU-H": (55.00, 13.4),
    }
    for t in drawings:
        if t.GetClass() != "PCB_TEXT" or t.GetLayer() != pcbnew.F_SilkS:
            continue
        txt = t.GetText()
        if txt in mapping and to_mm(t.GetY()) < 16:
            x, y = mapping[txt]
            t.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
            print(f"silk {txt} -> ({x},{y})")
        if txt == "GND" and abs(to_mm(t.GetX()) - 49.0) < 1.5:
            t.SetPosition(pcbnew.VECTOR2I(mm(80.5), mm(7.0)))
            print("side GND -> (80.5,7)")

    u1 = board.FindFootprintByReference("U1")
    p7 = next(p for p in u1.Pads() if p.GetNumber() == "7")
    x, y = to_mm(p7.GetX()), to_mm(p7.GetY())
    add((x, y), (x, y - 1.2), p7.GetNetCode(), w=0.3)
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y - 1.2)))
    via.SetViaType(pcbnew.VIATYPE_THROUGH)
    via.SetDrill(mm(0.3))
    via.SetWidth(mm(0.55))
    via.SetNetCode(p7.GetNetCode())
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    board.Add(via)
    print(f"U1.7 via at ({x:.2f},{y - 1.2:.2f})")

    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    board.Save(str(PCB))
    print("saved")


if __name__ == "__main__":
    main()
