"""Replace J2 MSTBA pluggable header with MKDS screw wire terminal.

Same 5.08 mm pad pattern — keep position/nets/routing. Wire entry is -local Y
(off the top/antenna edge at rot=0).
"""
from __future__ import annotations

from pathlib import Path

import pcbnew

PCB = Path(__file__).resolve().parents[1] / "at14-wifi-controller.kicad_pcb"
FP_LIB = "TerminalBlock_Phoenix"
FP_NAME = "TerminalBlock_Phoenix_MKDS-1,5-5-5.08_1x05_P5.08mm_Horizontal"


def mm(v: float) -> int:
    return int(pcbnew.FromMM(v))


def to_mm(v: int) -> float:
    return float(pcbnew.ToMM(v))


def main() -> None:
    board = pcbnew.LoadBoard(str(PCB))
    old = board.FindFootprintByReference("J2")
    if old is None:
        raise SystemExit("J2 missing")

    pos = old.GetPosition()
    rot = old.GetOrientation()
    nets = {p.GetNumber(): p.GetNetCode() for p in old.Pads()}
    print(
        f"old: {old.GetFPIDAsString()} at ({to_mm(pos.x):.2f},{to_mm(pos.y):.2f}) "
        f"rot={old.GetOrientationDegrees()}"
    )

    lib = Path(r"C:\Program Files\KiCad\10.0\share\kicad\footprints") / f"{FP_LIB}.pretty"
    new = pcbnew.FootprintLoad(str(lib), FP_NAME)
    if new is None:
        raise SystemExit(f"Could not load {lib}/{FP_NAME}")

    new.SetReference("J2")
    new.SetValue("Screw_Terminal_01x05")
    new.SetPosition(pos)
    new.SetOrientation(rot)
    for p in new.Pads():
        nc = nets.get(p.GetNumber())
        if nc is not None:
            p.SetNetCode(nc)

    # Fix silk before Remove — SWIG iterators die after footprint surgery
    drawings = list(board.GetDrawings())
    for t in drawings:
        if t.GetClass() != "PCB_TEXT" or t.GetLayer() != pcbnew.F_SilkS:
            continue
        txt = t.GetText()
        if "plug" in txt.lower() or "MSTB" in txt:
            t.SetText("J2 AT-14 OUT  (screw terminal)")
            print(f"silk updated: {txt!r} -> {t.GetText()!r}")

    board.Remove(old)
    board.Add(new)
    print(
        f"new: {new.GetFPIDAsString()} at ({to_mm(new.GetX()):.2f},{to_mm(new.GetY()):.2f}) "
        f"rot={new.GetOrientationDegrees()}"
    )
    for p in new.Pads():
        print(
            f"  pad {p.GetNumber()} ({to_mm(p.GetX()):.2f},{to_mm(p.GetY()):.2f}) "
            f"{p.GetNetname()}"
        )

    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    board.Save(str(PCB))
    print(f"Saved {PCB}")


if __name__ == "__main__":
    main()
