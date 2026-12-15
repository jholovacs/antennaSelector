"""Audit edge-facing parts: compare board placement to footprint 'PCB Edge' clues."""
from __future__ import annotations

import math
from pathlib import Path

import pcbnew

PCB = Path(__file__).resolve().parents[1] / "at14-wifi-controller.kicad_pcb"
W, H = 130.0, 90.0


def mm(v: int) -> float:
    return float(pcbnew.ToMM(v))


def nearest_edge(x: float, y: float):
    d = {"left": x, "right": W - x, "top": y, "bottom": H - y}
    e = min(d, key=d.get)
    return e, d[e]


def outward(edge: str):
    return {
        "left": (-1.0, 0.0),
        "right": (1.0, 0.0),
        "top": (0.0, -1.0),
        "bottom": (0.0, 1.0),
    }[edge]


def local_to_board(fp, lx: float, ly: float):
    """Footprint local mm -> board mm (KiCad: +rot CCW, Y down)."""
    ang = math.radians(fp.GetOrientationDegrees())
    # KiCad board: Y increases down; footprint local same after rotation about origin
    bx = mm(fp.GetX()) + lx * math.cos(ang) - ly * math.sin(ang)
    by = mm(fp.GetY()) + lx * math.sin(ang) + ly * math.cos(ang)
    return bx, by


def footprint_edge_clues(fp):
    """Return local-mm points that mark the intended board-edge / mating side."""
    clues = []
    # Graphical text "PCB Edge"
    for t in fp.GraphicalItems():
        try:
            txt = t.GetText()
        except Exception:
            txt = ""
        if txt and "pcb edge" in txt.lower():
            pos = t.GetPosition()
            # graphical item position is already board coords; convert to local
            ox, oy = mm(fp.GetX()), mm(fp.GetY())
            ang = math.radians(-fp.GetOrientationDegrees())
            dx, dy = mm(pos.x) - ox, mm(pos.y) - oy
            lx = dx * math.cos(ang) - dy * math.sin(ang)
            ly = dx * math.sin(ang) + dy * math.cos(ang)
            clues.append(("text:" + txt, lx, ly))
        # Dwgs.User horizontal/vertical edge lines near fab extremes
        try:
            layer = t.GetLayer()
        except Exception:
            continue
        if layer == pcbnew.Dwgs_User and t.GetClass() == "MGRAPHIC":
            pass
    # Also scan via GetReference drawings - use Fab bbox extremes as weak clue
    return clues


def pad_local_centroid(fp):
    xs, ys = [], []
    for p in fp.Pads():
        try:
            rel = p.GetPos0()
            xs.append(mm(rel.x))
            ys.append(mm(rel.y))
        except Exception:
            ox, oy = mm(fp.GetX()), mm(fp.GetY())
            ang = math.radians(-fp.GetOrientationDegrees())
            dx, dy = mm(p.GetX()) - ox, mm(p.GetY()) - oy
            xs.append(dx * math.cos(ang) - dy * math.sin(ang))
            ys.append(dx * math.sin(ang) + dy * math.cos(ang))
    if not xs:
        return 0.0, 0.0
    return sum(xs) / len(xs), sum(ys) / len(ys)


def main():
    board = pcbnew.LoadBoard(str(PCB))
    watch = {"J1", "J2", "J3", "U4", "SW1", "SW2", "F1"}
    print(f"{'Ref':4s} {'edge':6s} dist  rot   facing_out  PCB_Edge->edge?  notes")
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        x, y = mm(fp.GetX()), mm(fp.GetY())
        edge, dist = nearest_edge(x, y)
        if ref not in watch and dist > 10:
            continue
        if ref not in watch and dist > 6:
            continue

        cx_l, cy_l = pad_local_centroid(fp)
        # pad centroid board
        ang = math.radians(fp.GetOrientationDegrees())
        cx = x + cx_l * math.cos(ang) - cy_l * math.sin(ang)
        cy = y + cx_l * math.sin(ang) + cy_l * math.cos(ang)
        ox, oy = outward(edge)
        facing_out = ((x - cx) * ox + (y - cy) * oy) >= -0.2

        clues = footprint_edge_clues(fp)
        edge_ok = None
        note = fp.GetFPIDAsString().split(":")[-1][:48]
        if clues:
            # PCB Edge mark should be nearer the board edge than the origin
            _, lx, ly = clues[0]
            ex, ey = local_to_board(fp, lx, ly)
            mark_dist = nearest_edge(ex, ey)[1]
            origin_dist = dist
            edge_ok = mark_dist <= origin_dist + 0.3
            note = f"PCB Edge local=({lx:.2f},{ly:.2f}) mark_dist={mark_dist:.2f} vs origin {origin_dist:.2f}"

        # U4: antenna keepout / castellations should face off right edge
        if ref == "U4":
            # ESP32-WROOM: antenna is typically +Y end of module in KiCad FP, or check pad cloud
            # pads should be inland of module center relative to right edge
            pad_d = nearest_edge(cx, cy)[1]
            body_d = dist
            # For right-edge module, body/origin closer to edge than pad centroid is wrong
            # for ESP32: antenna overhangs edge, pads inland => pad_d > body_d roughly? 
            # Actually U4 at x=122, pads centroid ~117.6 => pads inland, body nearer right edge => antenna out
            edge_ok = cx < x  # pads left of origin when on right edge
            note = f"pads_cx={cx:.1f} origin_x={x:.1f} (want pads inland)"

        flag = ""
        if edge_ok is False:
            flag = " ** SUSPECT **"
        elif edge_ok is True:
            flag = " OK"
        elif not facing_out and ref.startswith("J"):
            flag = " ** check **"

        print(
            f"{ref:4s} {edge:6s} {dist:4.1f} {fp.GetOrientationDegrees():6.1f}  "
            f"{str(facing_out):5s}       {str(edge_ok):5s}          {note}{flag}"
        )

        for c in clues[1:]:
            print(f"       extra clue {c}")


if __name__ == "__main__":
    main()
