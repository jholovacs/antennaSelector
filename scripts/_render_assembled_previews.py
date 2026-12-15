"""Render assembled board preview PNGs from assembled.glb via PyVista."""
from __future__ import annotations

from pathlib import Path

import pyvista as pv

OUT = Path(__file__).resolve().parents[1] / "production" / "previews"
GLB = OUT / "assembled.glb"


def main() -> None:
    mb = pv.read(str(GLB))
    surf = mb.combine().extract_surface()
    c = surf.center
    print("center", c, "bounds", surf.bounds)

    views = {
        "assembled_iso.png": ((c[0] + 0.12, c[1] + 0.10, c[2] + 0.10), c, (0, 1, 0)),
        "assembled_overhead.png": ((c[0], c[1] + 0.18, c[2]), c, (0, 0, -1)),
        "assembled_usb_edge.png": ((0.095, 0.02, 0.14), (0.095, 0.003, 0.090), (0, 1, 0)),
        "assembled_module_edge.png": ((c[0] + 0.18, c[1] + 0.07, c[2]), c, (0, 1, 0)),
        # front = looking from bottom edge (+Z) toward board center
        "assembled_front.png": ((c[0], c[1] + 0.05, c[2] + 0.16), c, (0, 1, 0)),
        # side = from left (-X)
        "assembled_side.png": ((c[0] - 0.16, c[1] + 0.06, c[2]), c, (0, 1, 0)),
        # oblique = classic 3/4
        "assembled_oblique.png": ((c[0] + 0.10, c[1] + 0.12, c[2] + 0.14), c, (0, 1, 0)),
        # top-ish slightly tilted (not pure ortho — avoids empty frames)
        "assembled_top.png": ((c[0], c[1] + 0.20, c[2] + 0.02), c, (0, 0, -1)),
        # underside / back of board (slight tilt so the thin slab isn't empty)
        "assembled_back.png": ((c[0], c[1] - 0.12, c[2] + 0.04), c, (0, 0, -1)),
        "assembled_back_oblique.png": (
            (c[0] - 0.08, c[1] - 0.10, c[2] + 0.10),
            c,
            (0, 1, 0),
        ),
    }

    for name, (pos, focus, up) in views.items():
        pl = pv.Plotter(off_screen=True, window_size=(1800, 1200))
        pl.set_background("white")
        pl.add_mesh(surf, color="#5ec8c0", smooth_shading=False, show_edges=False)
        pl.camera_position = [pos, focus, up]
        path = OUT / name
        pl.show(screenshot=str(path))
        pl.close()
        print(name, path.stat().st_size)

    # Drop the blank 3D-PDF raster; GLB views replace it
    stale = OUT / "assembled_3d_page0.png"
    if stale.exists():
        stale.unlink()
        print("removed", stale.name)


if __name__ == "__main__":
    main()
