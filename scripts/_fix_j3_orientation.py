"""Flip J3 USB-C so the receptacle opening faces off the bottom edge."""
from __future__ import annotations

from pathlib import Path

import pcbnew

PCB = Path(__file__).resolve().parents[1] / "at14-wifi-controller.kicad_pcb"
# Outer SH pads are 1.8 mm tall @ +1.075 from origin → origin ≤87.775 for 0.25 mm inset
J3_X, J3_Y = 95.0, 87.7


def mm(v: float) -> int:
    return int(pcbnew.FromMM(v))


def to_mm(v: int) -> float:
    return float(pcbnew.ToMM(v))


def main() -> None:
    board = pcbnew.LoadBoard(str(PCB))
    fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
    j3 = fps.get("J3")
    if j3 is None:
        raise SystemExit("J3 missing")
    r6, r7, u6 = fps.get("R6"), fps.get("R7"), fps.get("U6")
    if not all((r6, r7, u6)):
        raise SystemExit("Missing R6/R7/U6")

    pad_list = list(j3.Pads())
    r6_pads = list(r6.Pads())
    r7_pads = list(r7.Pads())
    u6_pads = list(u6.Pads())

    j3_nets = set()
    for pad in pad_list:
        n = pad.GetNetname()
        if n and "unconnected" not in n.lower():
            j3_nets.add(n)
    print("J3 nets:", sorted(j3_nets))

    # Full rebuild of connector-local + USB data nets (only J3↔U6)
    rebuild = {"+5V_USB", "CC1", "CC2", "USB_DP", "USB_DN"}
    removed = 0
    old_x, old_y = to_mm(j3.GetX()), to_mm(j3.GetY())
    for t in list(board.GetTracks()):
        net = t.GetNetname()
        if net in rebuild:
            board.Remove(t)
            removed += 1
            continue
        if net == "GND":
            if t.GetClass() == "PCB_VIA":
                x, y = to_mm(t.GetPosition().x), to_mm(t.GetPosition().y)
                if abs(x - old_x) < 14 and y > 78:
                    board.Remove(t)
                    removed += 1
                continue
            s, e = t.GetStart(), t.GetEnd()
            pts = [(to_mm(s.x), to_mm(s.y)), (to_mm(e.x), to_mm(e.y))]
            if any(abs(x - old_x) < 14 and y > 78 for x, y in pts):
                board.Remove(t)
                removed += 1
    print(f"Removed {removed} copper items")

    j3.SetOrientation(pcbnew.EDA_ANGLE(0, pcbnew.DEGREES_T))
    j3.SetPosition(pcbnew.VECTOR2I(mm(J3_X), mm(J3_Y)))
    pad_ys = [to_mm(p.GetY()) for p in pad_list]
    print(
        f"J3 at ({J3_X}, {J3_Y}) rot={j3.GetOrientationDegrees()} "
        f"pad Y [{min(pad_ys):.3f}, {max(pad_ys):.3f}]"
    )

    pads = {pad.GetNumber(): pad for pad in pad_list}
    for name in ("A4", "A5", "A6", "A7", "A9", "B5"):
        pad = pads[name]
        print(
            f"  {name} ({to_mm(pad.GetX()):.3f},{to_mm(pad.GetY()):.3f}) {pad.GetNetname()}"
        )

    def add_track(a, b, netcode, layer=None, w=0.25):
        if layer is None:
            layer = pcbnew.F_Cu
        tr = pcbnew.PCB_TRACK(board)
        tr.SetStart(pcbnew.VECTOR2I(mm(a[0]), mm(a[1])))
        tr.SetEnd(pcbnew.VECTOR2I(mm(b[0]), mm(b[1])))
        tr.SetWidth(mm(w))
        tr.SetLayer(layer)
        tr.SetNetCode(netcode)
        board.Add(tr)

    def add_via(x, y, netcode):
        via = pcbnew.PCB_VIA(board)
        via.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
        via.SetViaType(pcbnew.VIATYPE_THROUGH)
        via.SetDrill(mm(0.3))
        via.SetWidth(mm(0.55))
        via.SetNetCode(netcode)
        via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        board.Add(via)

    def xy(pad):
        return to_mm(pad.GetX()), to_mm(pad.GetY())

    def path(pts, netcode, layer=None, w=0.25):
        for p0, p1 in zip(pts, pts[1:]):
            if abs(p0[0] - p1[0]) < 0.01 and abs(p0[1] - p1[1]) < 0.01:
                continue
            add_track(p0, p1, netcode, layer=layer, w=w)

    # +5V_USB U-path just inland of pad row
    a4, a9 = pads["A4"], pads["A9"]
    p4, p9 = xy(a4), xy(a9)
    y_rail = min(p4[1], p9[1]) - 1.4
    path([p4, (p4[0], y_rail), (p9[0], y_rail), p9], a4.GetNetCode(), w=0.4)
    print(f"VBUS U-path at y={y_rail:.2f}")

    # CC1 A5 -> R6: B.Cu rail, via under R6 x
    r6_pad = next(p for p in r6_pads if p.GetNetname() == "CC1")
    a5 = pads["A5"]
    pa, pr = xy(a5), xy(r6_pad)
    y_cc1 = 81.0
    path([pa, (pa[0], y_cc1)], a5.GetNetCode())
    add_via(pa[0], y_cc1, a5.GetNetCode())
    path([(pa[0], y_cc1), (pr[0], y_cc1)], a5.GetNetCode(), layer=pcbnew.B_Cu)
    add_via(pr[0], y_cc1, a5.GetNetCode())
    path([(pr[0], y_cc1), pr], a5.GetNetCode())
    print("CC1 @ B.Cu y=81")

    # CC2 B5 -> R7: stagger via X so F stub does not hit CC1 via at same X
    r7_pad = next(p for p in r7_pads if p.GetNetname() == "CC2")
    b5 = pads["B5"]
    pb, pr7 = xy(b5), xy(r7_pad)
    y_cc2 = 79.0
    via_x = pr7[0] - 1.2  # left of R7 pad column / CC1 via
    path([pb, (pb[0], y_cc2)], b5.GetNetCode())
    add_via(pb[0], y_cc2, b5.GetNetCode())
    path([(pb[0], y_cc2), (via_x, y_cc2)], b5.GetNetCode(), layer=pcbnew.B_Cu)
    add_via(via_x, y_cc2, b5.GetNetCode())
    path([(via_x, y_cc2), (via_x, pr7[1]), pr7], b5.GetNetCode())
    print(f"CC2 @ B.Cu y=79 via_x={via_x:.2f}")

    u6_dp = next(p for p in u6_pads if p.GetNetname() == "USB_DP")
    u6_dn = next(p for p in u6_pads if p.GetNetname() == "USB_DN")
    dp_j, dn_j = xy(pads["A6"]), xy(pads["A7"])
    dp_u, dn_u = xy(u6_dp), xy(u6_dn)

    # Stay left of U6 pin column (x=97.525); enter each pad horizontally only
    # DP above DN vertically so paths never share a y-lane near U6
    path(
        [
            dp_j,
            (dp_j[0], 76.0),
            (95.5, 76.0),
            (95.5, dp_u[1]),
            (dp_u[0] - 0.15, dp_u[1]),
            dp_u,
        ],
        pads["A6"].GetNetCode(),
        w=0.2,
    )
    path(
        [
            dn_j,
            (dn_j[0], 73.5),
            (96.0, 73.5),
            (96.0, dn_u[1]),
            (dn_u[0] - 0.15, dn_u[1]),
            dn_u,
        ],
        pads["A7"].GetNetCode(),
        w=0.2,
    )
    print("USB_DP / USB_DN re-routed")

    # Dual-row bridges dogleg inland (avoid skimming sibling pads)
    for a_name, b_name in (("A6", "B6"), ("A7", "B7"), ("A4", "B9"), ("A9", "B4")):
        pa_, pb_ = xy(pads[a_name]), xy(pads[b_name])
        yb = min(pa_[1], pb_[1]) - 0.9
        path([pa_, (pa_[0], yb), (pb_[0], yb), pb_], pads[a_name].GetNetCode(), w=0.2)

    # GND stitch inland; keep clear of CC rails at 81 / 79
    for pad in pad_list:
        if pad.GetNetname() != "GND":
            continue
        x, y = xy(pad)
        if y > 89.5:
            continue
        vy = min(y - 1.2, 83.0)
        if abs(vy - 81.0) < 0.9 or abs(vy - 79.0) < 0.9:
            vy = 83.0
        path([(x, y), (x, vy)], pad.GetNetCode(), w=0.3)
        add_via(x, vy, pad.GetNetCode())
    print("GND shield vias added")

    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    board.Save(str(PCB))
    print(f"Saved {PCB}")


if __name__ == "__main__":
    main()
