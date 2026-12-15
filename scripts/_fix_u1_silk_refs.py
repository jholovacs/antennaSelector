"""Fix U1.7 GND stitch (avoid +3V3 pad) and pull stray ref silk closer."""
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

    u1 = board.FindFootprintByReference("U1")
    p7 = next(p for p in u1.Pads() if p.GetNumber() == "7")
    px, py = to_mm(p7.GetX()), to_mm(p7.GetY())

    # Remove prior bad stub/via near U1.7 (went south into +3V3)
    to_remove = []
    for t in tracks:
        if t.GetNetname() != "GND":
            continue
        if t.GetClass() == "PCB_VIA":
            x, y = to_mm(t.GetPosition().x), to_mm(t.GetPosition().y)
            if abs(x - px) < 0.3 and abs(y - (py - 1.2)) < 0.3:
                to_remove.append(t)
            continue
        s, e = t.GetStart(), t.GetEnd()
        pts = [(to_mm(s.x), to_mm(s.y)), (to_mm(e.x), to_mm(e.y))]
        if any(abs(x - px) < 0.3 and abs(y - py) < 0.3 for x, y in pts) and any(
            abs(y - (py - 1.2)) < 0.3 for _, y in pts
        ):
            to_remove.append(t)
    for t in to_remove:
        board.Remove(t)
    print(f"removed {len(to_remove)} bad U1.7 stubs")

    # Stitch east of the SOIC, clear of pin 8 (+3V3 south) and pin 6 (north)
    vx, vy = px + 1.6, py
    tr = pcbnew.PCB_TRACK(board)
    tr.SetStart(pcbnew.VECTOR2I(mm(px), mm(py)))
    tr.SetEnd(pcbnew.VECTOR2I(mm(vx), mm(vy)))
    tr.SetWidth(mm(0.3))
    tr.SetLayer(pcbnew.F_Cu)
    tr.SetNetCode(p7.GetNetCode())
    board.Add(tr)
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(pcbnew.VECTOR2I(mm(vx), mm(vy)))
    via.SetViaType(pcbnew.VIATYPE_THROUGH)
    via.SetDrill(mm(0.3))
    via.SetWidth(mm(0.55))
    via.SetNetCode(p7.GetNetCode())
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    board.Add(via)
    print(f"U1.7 via east at ({vx:.2f},{vy:.2f})")

    # Ref silk: nudge toward body centers
    targets = {
        "U4": (118.0, 45.0),
        "F1": (24.0, 82.0),
        "K1": (28.0, 38.0),
        "K2": (50.0, 38.0),
        "K3": (72.0, 38.0),
        "K4": (94.0, 38.0),
    }
    for ref, (x, y) in targets.items():
        fp = board.FindFootprintByReference(ref)
        fp.Reference().SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
        print(f"{ref} silk -> ({x},{y})")

    # Ensure J2 inland GND silk exists at pin1
    has_gnd = False
    for t in list(board.GetDrawings()):
        if t.GetClass() != "PCB_TEXT" or t.GetLayer() != pcbnew.F_SilkS:
            continue
        if t.GetText() == "GND" and abs(to_mm(t.GetY()) - 13.4) < 1.0:
            t.SetPosition(pcbnew.VECTOR2I(mm(75.32), mm(13.4)))
            has_gnd = True
    if not has_gnd:
        txt = pcbnew.PCB_TEXT(board)
        txt.SetText("GND")
        txt.SetPosition(pcbnew.VECTOR2I(mm(75.32), mm(13.4)))
        txt.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8)))
        txt.SetTextThickness(mm(0.12))
        txt.SetLayer(pcbnew.F_SilkS)
        board.Add(txt)
        print("added inland GND silk")

    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    board.Save(str(PCB))
    print("saved")


if __name__ == "__main__":
    main()
