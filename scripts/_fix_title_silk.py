"""Move board title silk into the open center belt (between drivers and MCU)."""
from __future__ import annotations

from pathlib import Path

import pcbnew

PCB = Path(__file__).resolve().parents[1] / "at14-wifi-controller.kicad_pcb"

# Open belt ~x=35-80, y=54-61 (no footprints). Keep title readable, one size line.
PLACEMENTS = {
    "AT-14 WiFi Controller": (65.0, 55.5),
    "KJ5SKJ  Rev A": (65.0, 58.5),
    "130 x 90 mm": (65.0, 61.0),
}


def main() -> None:
    board = pcbnew.LoadBoard(str(PCB))
    seen_size = False
    for t in list(board.GetDrawings()):
        if t.GetClass() != "PCB_TEXT" or t.GetLayer() != pcbnew.F_SilkS:
            continue
        txt = t.GetText()
        if txt == "130 x 90 mm":
            if seen_size:
                board.Remove(t)
                print("removed duplicate size silk")
                continue
            seen_size = True
        if txt in PLACEMENTS:
            x, y = PLACEMENTS[txt]
            t.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
            print(f"moved {txt!r} -> {x},{y}")

    board.Save(str(PCB))


if __name__ == "__main__":
    main()
