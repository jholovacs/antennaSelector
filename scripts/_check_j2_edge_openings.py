"""Fail if J2 wire openings do not face the top-edge camera (--side back)."""
from __future__ import annotations
import subprocess
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PCB = ROOT / "at14-wifi-controller.kicad_pcb"
OUT = ROOT / "production" / "previews" / "_j2_edge_gate.png"
KICAD = Path(r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe")

def main() -> int:
    subprocess.check_call([
        str(KICAD), "pcb", "render", "-o", str(OUT),
        "--side", "back", "--zoom", "1.5", "--quality", "high",
        "--width", "1600", "--height", "1000",
        "--background", "opaque", "--perspective", str(PCB),
    ])
    im = np.array(Image.open(OUT).convert("RGB"))
    h, w, _ = im.shape
    crop = im[int(h * 0.2) : int(h * 0.75), int(w * 0.3) : int(w * 0.7)]
    g = (
        (crop[:, :, 1] > 80)
        & (crop[:, :, 1] > crop[:, :, 0] + 20)
        & (crop[:, :, 1] > crop[:, :, 2] + 15)
        & (crop[:, :, 0] < 200)
    )
    ys, xs = np.where(g)
    if len(ys) < 200:
        print("FAIL: no green J2 body in edge render")
        return 1
    body = crop[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    lum = body.mean(axis=2)
    std = float(lum.std())
    dark = float((lum < 70).mean())
    print(f"J2 edge openings metric: std={std:.1f} dark={dark:.3f}")
    # Solid wall ~std 6; openings ~std 30+
    if std < 20 or dark < 0.05:
        print("FAIL: J2 openings do not face off the top edge (looks like solid wall)")
        return 1
    print("PASS: J2 wire openings face the top-edge camera")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
