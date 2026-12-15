"""Make J2 GND silk obvious: out from under MKDS body + side callout at pin1."""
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
    drawings = list(board.GetDrawings())
    moved: list[str] = []

    for t in drawings:
        if t.GetClass() != "PCB_TEXT" or t.GetLayer() != pcbnew.F_SilkS:
            continue
        txt = t.GetText()
        x, y = to_mm(t.GetX()), to_mm(t.GetY())

        # Pin legends were under the MKDS body (y≈0.7)
        if txt == "1 GND" and y < 8:
            t.SetPosition(pcbnew.VECTOR2I(mm(55.0), mm(9.2)))
            t.SetTextSize(pcbnew.VECTOR2I(mm(1.0), mm(1.0)))
            t.SetTextThickness(mm(0.15))
            moved.append("1 GND -> (55, 9.2)")
        elif txt.startswith(("2 ant", "3 ant", "4 ant", "5 ant")) and y < 8:
            t.SetPosition(pcbnew.VECTOR2I(mm(x), mm(9.2)))
            t.SetTextSize(pcbnew.VECTOR2I(mm(0.7), mm(0.7)))
            t.SetTextThickness(mm(0.12))
            moved.append(f"{txt!r} -> ({x:.2f}, 9.2)")
        elif txt == "GND" and abs(y - 13.4) < 1.0 and abs(x - 55.0) < 1.0:
            t.SetPosition(pcbnew.VECTOR2I(mm(55.0), mm(11.6)))
            t.SetTextSize(pcbnew.VECTOR2I(mm(1.2), mm(1.2)))
            t.SetTextThickness(mm(0.18))
            moved.append("band GND -> (55, 11.6) larger")

    has_side = False
    for t in drawings:
        if t.GetClass() != "PCB_TEXT" or t.GetLayer() != pcbnew.F_SilkS:
            continue
        if t.GetText() != "GND":
            continue
        x, y = to_mm(t.GetX()), to_mm(t.GetY())
        if abs(x - 49.0) < 3 and y < 12 and abs(x - 55.0) > 2:
            t.SetPosition(pcbnew.VECTOR2I(mm(48.5), mm(2.2)))
            t.SetTextSize(pcbnew.VECTOR2I(mm(1.3), mm(1.3)))
            t.SetTextThickness(mm(0.2))
            has_side = True
            moved.append("side GND -> (48.5, 2.2)")
            break

    if not has_side:
        txt = pcbnew.PCB_TEXT(board)
        txt.SetText("GND")
        txt.SetPosition(pcbnew.VECTOR2I(mm(48.5), mm(2.2)))
        txt.SetTextSize(pcbnew.VECTOR2I(mm(1.3), mm(1.3)))
        txt.SetTextThickness(mm(0.2))
        txt.SetLayer(pcbnew.F_SilkS)
        board.Add(txt)
        moved.append("added side GND at (48.5, 2.2)")

    board.Save(str(PCB))
    print("saved:", "; ".join(moved) if moved else "(no moves)")

    board = pcbnew.LoadBoard(str(PCB))
    print("--- GND / pin silk near J2 ---")
    for t in board.GetDrawings():
        if t.GetClass() != "PCB_TEXT" or t.GetLayer() != pcbnew.F_SilkS:
            continue
        if "GND" not in t.GetText() and not t.GetText().startswith(
            ("1 ", "2 ", "3 ", "4 ", "5 ")
        ):
            continue
        x, y = to_mm(t.GetX()), to_mm(t.GetY())
        if y < 20 and 40 < x < 90:
            print(repr(t.GetText()), round(x, 2), round(y, 2))


if __name__ == "__main__":
    main()
