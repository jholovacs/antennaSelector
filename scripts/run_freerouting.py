"""Export Specctra DSN → Freerouting → import SES → finish locals → refill zones → save."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

import pcbnew  # noqa: E402
from kicad_paths import PCB_PATH, PROD_DIR  # noqa: E402

FREEROUTING = Path(r"C:\Users\jholo\AppData\Local\freerouting\freerouting.exe")


def main() -> int:
    if not FREEROUTING.exists():
        print(f"Freerouting not found: {FREEROUTING}")
        return 1
    if not PCB_PATH.exists():
        print(f"PCB not found: {PCB_PATH}")
        return 1

    PROD_DIR.mkdir(parents=True, exist_ok=True)
    dsn = PROD_DIR / "at14-wifi-controller.dsn"
    ses = PROD_DIR / "at14-wifi-controller.ses"

    print(f"Loading {PCB_PATH}")
    board = pcbnew.LoadBoard(str(PCB_PATH))

    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())

    print(f"Exporting Specctra DSN → {dsn}")
    ok = pcbnew.ExportSpecctraDSN(board, str(dsn))
    if not ok:
        print("ExportSpecctraDSN failed")
        return 1

    cmd = [
        str(FREEROUTING),
        "-de",
        str(dsn),
        "-do",
        str(ses),
        "-mp",
        "40",
        "-mt",
        "16",
        "-l",
        "en",
    ]
    print("Running Freerouting:", " ".join(cmd))
    proc = subprocess.run(cmd, cwd=str(PROD_DIR))
    print(f"Freerouting exit code: {proc.returncode}")
    if not ses.exists():
        print(f"No session file produced at {ses}")
        return 1

    print(f"Importing Specctra SES ← {ses}")
    board = pcbnew.LoadBoard(str(PCB_PATH))
    ok = pcbnew.ImportSpecctraSES(board, str(ses))
    if not ok:
        print("ImportSpecctraSES failed")
        return 1

    hand_route_leftovers(board)

    print("Refilling zones...")
    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())

    board.Save(str(PCB_PATH))
    print(f"Saved routed board → {PCB_PATH}")
    return 0


def _mm(x: float) -> int:
    return int(round(pcbnew.FromMM(float(x))))


def _to_mm(v: int) -> float:
    return float(pcbnew.ToMM(v))


def _add_track(board, x1, y1, x2, y2, width_mm, layer, net):
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(pcbnew.VECTOR2I(_mm(x1), _mm(y1)))
    t.SetEnd(pcbnew.VECTOR2I(_mm(x2), _mm(y2)))
    t.SetWidth(_mm(width_mm))
    t.SetLayer(layer)
    t.SetNet(net)
    board.Add(t)
    return t


def _add_via(board, x, y, net, drill=0.3, diameter=0.6):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(pcbnew.VECTOR2I(_mm(x), _mm(y)))
    v.SetDrill(_mm(drill))
    v.SetWidth(_mm(diameter))
    v.SetNet(net)
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    board.Add(v)
    return v


def _pad(fp, num):
    for p in fp.Pads():
        if p.GetNumber() == num:
            return p
    return None


def _add_zone(board, net, layer, pts, clearance=0.25, min_w=0.25, pri=2):
    z = pcbnew.ZONE(board)
    z.SetNet(net)
    z.SetLayer(layer)
    z.SetLocalClearance(_mm(clearance))
    z.SetMinThickness(_mm(min_w))
    z.SetAssignedPriority(pri)
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    o = z.Outline()
    o.NewOutline()
    for x, y in pts:
        o.Append(pcbnew.VECTOR2I(_mm(x), _mm(y)))
    board.Add(z)
    return z


def hand_route_leftovers(board) -> None:
    """Pours + tiny VBUS ties. CH340 VCC is on +5V so no USB ratsnest to U6."""
    fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
    net_by_name = {}
    try:
        for name, ni in board.GetNetInfo().NetsByName().items():
            net_by_name[str(name)] = ni
    except Exception:
        for i in range(board.GetNetCount()):
            ni = board.FindNet(i)
            if ni and ni.GetNetname():
                net_by_name[ni.GetNetname()] = ni

    def net(name):
        return net_by_name.get(name)

    # J3 VBUS columns left untied here: USB-C pad field shorts any scripted bridge.
    # A/B pairs share pad sites; one VBUS column is enough for this host-side port.

    n5 = net("+5V")
    if n5:
        _add_zone(
            board, n5, pcbnew.F_Cu,
            [(18, 28), (107, 28), (107, 54), (18, 54)],
            clearance=0.3, min_w=0.4, pri=3,
        )
        print("hand_route: +5V pour")

    nbus = net("+12V_RELAY_BUS")
    if nbus:
        xs, ys = [], []
        for n in range(1, 5):
            fp = fps.get(f"K{n}")
            p = _pad(fp, "3") if fp else None
            if not p:
                continue
            x, y = _to_mm(p.GetPosition().x), _to_mm(p.GetPosition().y)
            xs.append(x)
            ys.append(y)
            _add_via(board, x, y + 3.0, nbus)
            _add_track(board, x, y, x, y + 3.0, 0.5, pcbnew.F_Cu, nbus)
        if xs:
            _add_zone(
                board, nbus, pcbnew.F_Cu,
                [(min(xs) - 2, min(ys) - 1), (max(xs) + 2, min(ys) - 1),
                 (max(xs) + 2, max(ys) + 4), (min(xs) - 2, max(ys) + 4)],
                clearance=0.3, min_w=0.5, pri=3,
            )
            print("hand_route: relay bus pour")

    ng = net("GND")
    if ng:
        for x, y in [(24, 48), (46, 48), (68, 48), (90, 48), (70, 72), (100, 72)]:
            _add_via(board, float(x), float(y), ng)
        print("hand_route: GND stitch vias")


if __name__ == "__main__":
    raise SystemExit(main())
