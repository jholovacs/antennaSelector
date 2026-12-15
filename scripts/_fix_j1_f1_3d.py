"""Point J1/F1 at existing KiCad 3D models so previews show the parts.

Edits the .kicad_pcb S-expression directly — KiCad 10 SWIG Models()/Remove3DModels
is unreliable after other board mutations.
"""
from __future__ import annotations

from pathlib import Path

PCB = Path(__file__).resolve().parents[1] / "at14-wifi-controller.kicad_pcb"

J1_OLD = (
    "${KICAD10_3DMODEL_DIR}/TerminalBlock.3dshapes/"
    "TerminalBlock_MaiXu_MX126-5.0-02P_1x02_P5.00mm.step"
)
J1_NEW = (
    "${KICAD10_3DMODEL_DIR}/TerminalBlock_Phoenix.3dshapes/"
    "TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal.step"
)
F1_OLD = (
    "${KICAD10_3DMODEL_DIR}/Fuse.3dshapes/"
    "Fuseholder_Clip-5x20mm_Keystone_3512_Inline_P23.62x7.27mm_D1.02x1.57mm_Horizontal.step"
)
F1_NEW = (
    "${KICAD10_3DMODEL_DIR}/Fuse.3dshapes/"
    "Fuseholder_Cylinder-5x20mm_Stelvio-Kontek_PTF78_Horizontal_Open.step"
)


def main() -> None:
    text = PCB.read_text(encoding="utf-8")
    changed = False
    for old, new, label in (
        (J1_OLD, J1_NEW, "J1"),
        (F1_OLD, F1_NEW, "F1"),
    ):
        if old in text:
            text = text.replace(old, new, 1)
            print(f"rewrote {label} 3D path")
            changed = True
        elif new in text:
            print(f"{label} already points at replacement model")
        else:
            print(f"WARNING: {label} model path not found")
    if changed:
        PCB.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
