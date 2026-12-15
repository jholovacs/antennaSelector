"""Front = USB-C jack edge. Back = opposite board edge (J2). Both component-side."""
from __future__ import annotations

from pathlib import Path

import fitz
import numpy as np
import pyvista as pv
from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parents[1] / "production" / "previews"
GLB = OUT / "assembled.glb"


def banner(im: Image.Image, title: str, sub: str) -> Image.Image:
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, im.width, 64), fill=(0, 0, 0))
    d.text((14, 10), title, fill=(255, 220, 0))
    d.text((14, 36), sub, fill=(220, 220, 220))
    return im


def shot(mesh, name: str, pos, focus, up, title: str, sub: str) -> None:
    pl = pv.Plotter(off_screen=True, window_size=(2000, 1400))
    pl.set_background("white")
    pl.add_mesh(
        mesh,
        color="#5ec8c0",
        smooth_shading=False,
        show_edges=False,
        backface_culling=False,
    )
    pl.camera_position = [list(map(float, pos)), list(map(float, focus)), list(up)]
    path = OUT / name
    pl.show(screenshot=str(path))
    pl.close()
    im = banner(Image.open(path).convert("RGB"), title, sub)
    im.save(path)
    print(name, path.stat().st_size)


def svg_to_png(svg_name: str, png_name: str, title: str, sub: str, rotate_180: bool = False) -> None:
    doc = fitz.open(OUT / svg_name)
    pix = doc[0].get_pixmap(matrix=fitz.Matrix(3, 3), alpha=False)
    im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    if rotate_180:
        im = im.rotate(180)
    im = banner(im, title, sub)
    im.save(OUT / png_name)
    print(png_name, (OUT / png_name).stat().st_size)


def main() -> None:
    # KiCad GLB: board in XZ (Z = board Y). USB at high Z (~0.09), J2 at low Z (~0).
    # Components in +Y. Front/back here are EDGE views on the jack face (component side).
    mesh = pv.read(str(GLB)).combine().extract_surface()
    c = np.array(mesh.center)
    print("center", c, "bounds", mesh.bounds)

    # FRONT: stand at the USB-C edge, look toward the board center
    shot(
        mesh,
        "assembled_front.png",
        (c[0], c[1] + 0.06, c[2] + 0.16),
        c,
        (0, 1, 0),
        "FRONT = USB-C jack edge",
        "Camera at the jack edge, looking across the component side.",
    )

    # BACK: stand at the opposite edge (J2 / AT-14 header), look toward board center
    shot(
        mesh,
        "assembled_back.png",
        (c[0], c[1] + 0.06, c[2] - 0.16),
        c,
        (0, 1, 0),
        "BACK = opposite edge from USB-C (J2 side)",
        "Camera at the J2/header edge, looking across the component side.",
    )

    shot(
        mesh,
        "assembled_back_oblique.png",
        (c[0] - 0.08, c[1] + 0.10, c[2] - 0.14),
        c,
        (0, 1, 0),
        "BACK oblique = J2 edge",
        "Opposite the USB-C jack edge (still the component side).",
    )

    # 2D: same board artwork; back = rotated so J2 edge is toward the bottom of the image
    if (OUT / "top_assembly.svg").exists():
        svg_to_png(
            "top_assembly.svg",
            "front_2d.png",
            "FRONT 2D = USB-C jack edge at bottom of image",
            "Component side; jack edge toward you (bottom).",
            rotate_180=False,
        )
        svg_to_png(
            "top_assembly.svg",
            "back_2d.png",
            "BACK 2D = J2 edge at bottom of image (opposite USB-C)",
            "Same component side, rotated 180 — opposite edge toward you.",
            rotate_180=True,
        )
        import shutil

        shutil.copy2(OUT / "back_2d.png", OUT / "bottom_assembly.png")
        print("copied back_2d -> bottom_assembly.png")


if __name__ == "__main__":
    main()
