"""Diagnose J2 (and J1) mating direction vs board edges."""
from __future__ import annotations

import math

import pcbnew

board = pcbnew.LoadBoard(r"d:\Code\antennaSelector\at14-wifi-controller.kicad_pcb")
W, H = 130.0, 90.0


def mm(v: int) -> float:
    return float(pcbnew.ToMM(v))


def main() -> None:
    for ref in ("J1", "J2", "J3"):
        fp = next(f for f in board.GetFootprints() if f.GetReference() == ref)
        x, y = mm(fp.GetX()), mm(fp.GetY())
        rot = fp.GetOrientationDegrees()
        print(f"\n=== {ref} pos=({x:.2f},{y:.2f}) rot={rot} fp={fp.GetFPIDAsString()}")

        # Pad cloud in board coords
        pads = []
        for p in fp.Pads():
            pads.append((p.GetNumber(), mm(p.GetX()), mm(p.GetY()), p.GetNetname()))
        pads.sort(key=lambda t: (t[2], t[1]))
        for row in pads:
            print(f"  pad {row[0]:>3} ({row[1]:7.2f},{row[2]:7.2f}) {row[3]}")

        # Local pad centroid
        lxs, lys = [], []
        for p in fp.Pads():
            try:
                r = p.GetPos0()
                lxs.append(mm(r.x))
                lys.append(mm(r.y))
            except Exception:
                ang = math.radians(-rot)
                dx, dy = mm(p.GetX()) - x, mm(p.GetY()) - y
                lxs.append(dx * math.cos(ang) - dy * math.sin(ang))
                lys.append(dx * math.sin(ang) + dy * math.cos(ang))
        print(f"  local pad centroid ({sum(lxs)/len(lxs):.2f},{sum(lys)/len(lys):.2f})")
        print(f"  local pad Y range {min(lys):.2f} .. {max(lys):.2f}")

        # Fab / silk graphics extremes in board space
        fab_ys, silk_ys = [], []
        for g in fp.GraphicalItems():
            try:
                layer = g.GetLayer()
            except Exception:
                continue
            try:
                s, e = g.GetStart(), g.GetEnd()
                pts = [(mm(s.x), mm(s.y)), (mm(e.x), mm(e.y))]
            except Exception:
                continue
            for px, py in pts:
                if layer == pcbnew.F_Fab:
                    fab_ys.append(py)
                if layer == pcbnew.F_SilkS:
                    silk_ys.append(py)
        if fab_ys:
            print(f"  F.Fab Y board range {min(fab_ys):.2f} .. {max(fab_ys):.2f}")
            # Body mostly inland of pads?
            pad_ys = [p[2] for p in pads]
            print(
                f"  pads Y {min(pad_ys):.2f}..{max(pad_ys):.2f}  "
                f"origin Y {y:.2f}  nearest edges: top={y:.2f} bottom={H-y:.2f}"
            )

        if ref == "J2":
            # MSTBA Horizontal: body in +local Y; mating face toward -local Y (chevron/edge).
            # At rot=0 on the top edge: body inland, plug off the top — correct for AT-14.
            print("  EXPECT: plug mates from TOP edge (off-board); plastic body inland (+Y)")
            print("  At rot=0: local -Y → board top (off-board) → plug OK; rot=180 opens inland")
            body_inland = (sum(fab_ys) / len(fab_ys) > y) if fab_ys else None
            print(f"  fab centroid south of origin (inland)? {body_inland}")
            if body_inland is False and abs(rot - 0.0) < 1.0:
                print("  WARN: fab centroid not inland at rot=0 — check 3D vs Fab")
            if body_inland is True and abs(rot - 180.0) < 1.0:
                print("  WARN: rot=180 with inland fab → plug likely faces inland (wrong)")

        if ref == "J1":
            print("  EXPECT: MX126 vertical screws; wire entry typically from open face")
            print(f"  nearest edge bottom dist={H-y:.1f} — may be too far inland for edge access")


if __name__ == "__main__":
    main()
