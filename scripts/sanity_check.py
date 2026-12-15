"""Production sanity gate for the AT-14 controller board.

Fails hard on issues that will waste fab money:
  - copper / pads / vias outside Edge.Cuts (or too close)
  - pad-level opens and DRC shorts
  - footprints / pad nets disagree with parts_db
  - edge connectors not facing off-board
  - silk refs covered by pads or stranded far from parts
  - orphan copper (tracks/vias that touch no pads)
  - BOM missing MPNs
  - production package (gerbers/BOM/CPL) does not build

Zone↔zone DRC noise is WARN only.

Run:
  python scripts/sanity_check.py
  python scripts/sanity_check.py --fix   # remove orphan copper, then re-check
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import subprocess
import sys
import zipfile
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from kicad_paths import (  # noqa: E402
    KICAD_CLI,
    KICAD_PYTHON,
    PCB_PATH,
    PROD_DIR,
    PROJECT_ROOT,
)
from parts_db import build_parts  # noqa: E402

EDGE_CLEARANCE_MM = 0.25
BOARD_W_MM = 130.0
BOARD_H_MM = 90.0
EDGE_BAND_MM = 12.0  # connectors must sit near the edge they serve
SILK_MAX_DIST_MM = 12.0  # ref label vs footprint center
SILK_MIN_DIST_FROM_PAD_MM = 0.15

# External I/O — mating face must point off-board toward listed edge(s).
# When the footprint has a "PCB Edge" Dwgs.User mark, that mark (not parts_db rot)
# is the source of truth for facing — avoids circular validation against a bad seed.
EDGE_CONNECTORS = {
    "J1": {
        "edges": ("left", "bottom"),
        "fp_must_contain": "MX126",
        "min_pads": 2,
        # Vertical screw terminal — wire access from board edge preferred but no PCB Edge mark
    },
    "J2": {
        "edges": ("top",),
        "fp_must_contain": "MKDS",
        "min_pads": 5,
        # MKDS mouth = local +Y; rot=180 on top edge → openings off-board
        "expected_rot_deg": 180.0,
        "body_inland": True,
    },
    "J3": {
        "edges": ("bottom",),
        "fp_must_contain": "USB4105",
        "min_pads": 16,
        "expected_rot_deg": 0.0,
        "require_pcb_edge_mark": True,
    },
    "U4": {
        "edges": ("right",),
        "fp_must_contain": "ESP32-WROOM",
        "min_pads": 38,
        # Antenna end overhangs right edge; pad cloud must stay inland of origin
        "pads_inland": True,
    },
}


@dataclass
class Finding:
    severity: str  # FAIL | WARN | INFO
    check: str
    message: str


@dataclass
class Report:
    ok: bool = True
    findings: list[Finding] = field(default_factory=list)

    def add(self, severity: str, check: str, message: str) -> None:
        self.findings.append(Finding(severity, check, message))
        if severity == "FAIL":
            self.ok = False


def ensure_kicad_python() -> None:
    if "pcbnew" in sys.modules:
        return
    try:
        import pcbnew  # noqa: F401

        return
    except ImportError:
        pass
    cmd = [str(KICAD_PYTHON), str(Path(__file__).resolve()), *sys.argv[1:]]
    raise SystemExit(subprocess.call(cmd))


def mm(v: float) -> int:
    import pcbnew

    return int(pcbnew.FromMM(v))


def to_mm(v: int) -> float:
    import pcbnew

    return float(pcbnew.ToMM(v))


def run_drc_json() -> Path:
    PROD_DIR.mkdir(parents=True, exist_ok=True)
    report = PROD_DIR / "drc_report.json"
    cmd = [
        str(KICAD_CLI),
        "pcb",
        "drc",
        "--format",
        "json",
        "--output",
        str(report),
        str(PCB_PATH),
    ]
    subprocess.run(cmd, check=False)
    return report


def board_outline_bbox(board) -> tuple[float, float, float, float]:
    import pcbnew

    xs: list[float] = []
    ys: list[float] = []
    for d in board.GetDrawings():
        if d.GetLayer() != pcbnew.Edge_Cuts:
            continue
        if hasattr(d, "GetStart"):
            s, e = d.GetStart(), d.GetEnd()
            xs.extend([to_mm(s.x), to_mm(e.x)])
            ys.extend([to_mm(s.y), to_mm(e.y)])
    if not xs:
        return 0.0, 0.0, BOARD_W_MM, BOARD_H_MM
    return min(xs), min(ys), max(xs), max(ys)


def inside_outline(
    x: float,
    y: float,
    bbox: tuple[float, float, float, float],
    margin: float,
) -> bool:
    xmin, ymin, xmax, ymax = bbox
    return (xmin + margin) <= x <= (xmax - margin) and (ymin + margin) <= y <= (
        ymax - margin
    )


def nearest_edge(x: float, y: float, bbox: tuple[float, float, float, float]) -> tuple[str, float]:
    xmin, ymin, xmax, ymax = bbox
    candidates = {
        "left": x - xmin,
        "right": xmax - x,
        "top": y - ymin,
        "bottom": ymax - y,
    }
    edge = min(candidates, key=candidates.get)
    return edge, candidates[edge]


def fp_orientation_deg(fp) -> float:
    if hasattr(fp, "GetOrientationDegrees"):
        return float(fp.GetOrientationDegrees())
    return float(fp.GetOrientation().AsDegrees())


def fp_by_ref(board) -> dict:
    out = {}
    for fp in board.GetFootprints():
        out[fp.GetReference()] = fp
    return out


# ----- checks -----


def check_geometry(board, report: Report) -> None:
    import pcbnew

    bbox = board_outline_bbox(board)
    xmin, ymin, xmax, ymax = bbox
    report.add(
        "INFO",
        "outline",
        f"Edge.Cuts bbox ({xmin:.2f},{ymin:.2f})-({xmax:.2f},{ymax:.2f}) mm; "
        f"required copper inset ≥{EDGE_CLEARANCE_MM} mm",
    )

    pad_hits = 0
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        for pad in fp.Pads():
            p = pad.GetPosition()
            x, y = to_mm(p.x), to_mm(p.y)
            size = pad.GetSize()
            half = max(to_mm(size.x), to_mm(size.y)) / 2.0
            for cx, cy in (
                (x - half, y - half),
                (x - half, y + half),
                (x + half, y - half),
                (x + half, y + half),
                (x, y),
            ):
                if not inside_outline(cx, cy, bbox, 0.0):
                    pad_hits += 1
                    report.add(
                        "FAIL",
                        "edge_copper",
                        f"{ref} pad {pad.GetNumber()} extends outside outline "
                        f"near ({x:.3f},{y:.3f})",
                    )
                    break
            else:
                if not inside_outline(x, y, bbox, EDGE_CLEARANCE_MM):
                    pad_hits += 1
                    report.add(
                        "FAIL",
                        "edge_clearance",
                        f"{ref} pad {pad.GetNumber()} center ({x:.3f},{y:.3f}) "
                        f"closer than {EDGE_CLEARANCE_MM} mm to outline",
                    )
    if pad_hits == 0:
        report.add("INFO", "edge_copper", "All pads inside outline with clearance")

    track_hits = via_hits = 0
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            p = t.GetPosition()
            x, y = to_mm(p.x), to_mm(p.y)
            try:
                r = to_mm(t.GetWidth(pcbnew.F_Cu)) / 2.0
            except TypeError:
                r = to_mm(t.GetDrill()) / 2.0 + 0.15
            if not inside_outline(x, y, bbox, r) or not inside_outline(
                x, y, bbox, EDGE_CLEARANCE_MM
            ):
                via_hits += 1
                report.add(
                    "FAIL",
                    "edge_copper",
                    f"Via at ({x:.3f},{y:.3f}) outside outline or clearance",
                )
            continue
        for end in (t.GetStart(), t.GetEnd()):
            x, y = to_mm(end.x), to_mm(end.y)
            if not inside_outline(x, y, bbox, 0.0) or not inside_outline(
                x, y, bbox, EDGE_CLEARANCE_MM
            ):
                track_hits += 1
                report.add(
                    "FAIL",
                    "edge_copper",
                    f"Track endpoint ({x:.3f},{y:.3f}) net={t.GetNetname()!r} "
                    f"outside outline/clearance",
                )
                break
    if track_hits == 0 and via_hits == 0:
        report.add("INFO", "edge_copper", "All tracks/vias inside outline with clearance")


def check_pad_connectivity(board, report: Report) -> None:
    board.BuildConnectivity()
    conn = board.GetConnectivity()

    pads_by_net: dict[str, list] = defaultdict(list)
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        for pad in fp.Pads():
            net = pad.GetNetname()
            if not net or net.upper() in {"UNCONNECTED", "NO_CONNECT", "NC"}:
                continue
            if "unconnected" in net.lower():
                continue
            pads_by_net[net].append((ref, pad.GetNumber(), pad))

    isolated = 0
    for net, pads in sorted(pads_by_net.items()):
        if len(pads) < 2:
            continue
        for ref, num, pad in pads:
            items = list(conn.GetConnectedItems(pad))
            touches_zone = any(it.GetClass() == "ZONE" for it in items)
            other_pads = 0
            for it in items:
                if it.GetClass() != "PAD":
                    continue
                p = it.GetPosition()
                if (
                    abs(to_mm(p.x) - to_mm(pad.GetPosition().x)) < 0.01
                    and abs(to_mm(p.y) - to_mm(pad.GetPosition().y)) < 0.01
                    and it.GetNumber() == num
                ):
                    continue
                other_pads += 1
            if touches_zone or other_pads > 0:
                continue
            isolated += 1
            report.add(
                "FAIL",
                "pad_open",
                f"Net {net!r}: {ref}.{num} has no copper to a zone or other pad",
            )
    if isolated == 0:
        report.add("INFO", "pad_open", "All multi-pad nets touch zone or sibling copper")


def check_drc_json(report: Report, path: Path) -> None:
    if not path.exists():
        report.add("FAIL", "drc", f"Missing DRC report: {path}")
        return
    data = json.loads(path.read_text(encoding="utf-8"))

    shorts = 0
    for v in data.get("violations") or []:
        vtype = (v.get("type") or "").lower()
        desc = (v.get("description") or "").lower()
        if "short" in vtype or "short" in desc:
            shorts += 1
            items = ", ".join(i.get("description", "?") for i in (v.get("items") or [])[:3])
            report.add("FAIL", "short", f"{v.get('description', vtype)} :: {items}")
    if shorts == 0:
        report.add("INFO", "short", "No DRC shorting violations")

    pad_opens = zone_only = 0
    for u in data.get("unconnected_items") or []:
        descs = [i.get("description", "") for i in (u.get("items") or [])]
        if any("Pad" in d for d in descs):
            pad_opens += 1
            report.add("FAIL", "drc_unconnected_pad", " | ".join(descs))
        else:
            zone_only += 1
    if pad_opens == 0:
        report.add("INFO", "drc_unconnected_pad", "No pad-level DRC unconnected items")
    if zone_only:
        report.add(
            "WARN",
            "drc_unconnected_zone",
            f"{zone_only} zone↔zone unconnected reports (ignored for pass/fail)",
        )


def check_footprints_vs_parts_db(board, report: Report) -> None:
    """Pads / footprint names must match the parts database used for BOM."""
    parts = {p.ref: p for p in build_parts() if not p.exclude_bom}
    fps = fp_by_ref(board)

    missing = sorted(set(parts) - set(fps))
    extra = sorted(r for r in fps if r in parts or not r[0].isalpha())
    # extras that look like real refs but not in DB
    unexpected = sorted(r for r in fps if r not in parts and r[0].isalpha() and not r.startswith("H"))
    if missing:
        report.add("FAIL", "footprint_db", f"Parts in DB missing on PCB: {', '.join(missing[:20])}")
    else:
        report.add("INFO", "footprint_db", f"All {len(parts)} parts_db refs present on PCB")

    mismatches = 0
    for ref, part in sorted(parts.items()):
        fp = fps.get(ref)
        if fp is None:
            continue
        fpid = fp.GetFPIDAsString() if hasattr(fp, "GetFPIDAsString") else str(fp.GetFPID())
        if part.footprint not in fpid:
            mismatches += 1
            report.add(
                "FAIL",
                "footprint_db",
                f"{ref}: PCB footprint {fpid!r} does not contain expected {part.footprint!r}",
            )
        # pad count floor for known packages
        if part.pads and fp.GetPadCount() < len(part.pads):
            mismatches += 1
            report.add(
                "FAIL",
                "footprint_db",
                f"{ref}: only {fp.GetPadCount()} pads, parts_db expects ≥{len(part.pads)}",
            )
        # net assignment check for explicitly mapped pads
        for pad_num, expect_net in part.pads.items():
            if expect_net.lower().startswith("unconnected"):
                continue
            pad = None
            for p in fp.Pads():
                if p.GetNumber() == pad_num:
                    pad = p
                    break
            if pad is None:
                mismatches += 1
                report.add(
                    "FAIL",
                    "pad_net",
                    f"{ref}.{pad_num}: pad missing (expected net {expect_net!r})",
                )
                continue
            got = pad.GetNetname() or ""
            if got != expect_net:
                # allow GPIO aliases vs named nets for ESP — exact match for connectors/power
                if ref.startswith(("J", "U", "K", "Q", "R", "C", "L", "D", "ISO", "SW", "LED", "F")):
                    mismatches += 1
                    report.add(
                        "FAIL",
                        "pad_net",
                        f"{ref}.{pad_num}: net {got!r} != parts_db {expect_net!r}",
                    )
    if mismatches == 0:
        report.add("INFO", "footprint_db", "Footprints and mapped pad nets match parts_db")
    if unexpected:
        report.add(
            "WARN",
            "footprint_db",
            f"PCB refs not in parts_db: {', '.join(unexpected[:15])}",
        )


def _pcb_edge_mark_board_xy(fp) -> tuple[float, float] | None:
    """Board coords of footprint 'PCB Edge' Dwgs.User text, if present."""
    import pcbnew

    for t in fp.GraphicalItems():
        try:
            txt = t.GetText()
        except Exception:
            continue
        if not txt or "pcb edge" not in txt.lower():
            continue
        p = t.GetPosition()
        return to_mm(p.x), to_mm(p.y)
    return None


def check_edge_connector_orientation(board, report: Report) -> None:
    """Jacks / headers / RF modules must sit on the edge and face off-board."""
    bbox = board_outline_bbox(board)
    fps = fp_by_ref(board)
    bad = 0
    for ref, spec in EDGE_CONNECTORS.items():
        fp = fps.get(ref)
        if fp is None:
            bad += 1
            report.add("FAIL", "orientation", f"{ref}: missing on PCB")
            continue
        fpid = fp.GetFPIDAsString() if hasattr(fp, "GetFPIDAsString") else ""
        if spec["fp_must_contain"] not in fpid:
            bad += 1
            report.add(
                "FAIL",
                "orientation",
                f"{ref}: footprint {fpid!r} missing {spec['fp_must_contain']!r}",
            )
        if fp.GetPadCount() < spec["min_pads"]:
            bad += 1
            report.add(
                "FAIL",
                "orientation",
                f"{ref}: {fp.GetPadCount()} pads < expected {spec['min_pads']}",
            )
        pos = fp.GetPosition()
        x, y = to_mm(pos.x), to_mm(pos.y)
        edge, dist = nearest_edge(x, y, bbox)
        if edge not in spec["edges"]:
            bad += 1
            report.add(
                "FAIL",
                "orientation",
                f"{ref} at ({x:.1f},{y:.1f}): nearest edge is {edge}, "
                f"expected one of {spec['edges']}",
            )
        elif dist > EDGE_BAND_MM:
            bad += 1
            report.add(
                "FAIL",
                "orientation",
                f"{ref} at ({x:.1f},{y:.1f}): {dist:.1f} mm from {edge} edge "
                f"(need ≤{EDGE_BAND_MM} mm)",
            )

        use_edge = edge if edge in spec["edges"] else spec["edges"][0]
        outward = {
            "left": (-1.0, 0.0),
            "right": (1.0, 0.0),
            "top": (0.0, -1.0),
            "bottom": (0.0, 1.0),
        }
        ox, oy = outward[use_edge]

        pad_xs, pad_ys = [], []
        for pad in fp.Pads():
            pad_xs.append(to_mm(pad.GetPosition().x))
            pad_ys.append(to_mm(pad.GetPosition().y))
        cx = cy = None
        if pad_xs:
            cx, cy = sum(pad_xs) / len(pad_xs), sum(pad_ys) / len(pad_ys)
            pad_edge_dist = nearest_edge(cx, cy, bbox)[1]
            body_edge_dist = dist
            facing_out = ((x - cx) * ox + (y - cy) * oy) >= -0.2

            # Source of truth when the library footprint labels the mating edge.
            mark = _pcb_edge_mark_board_xy(fp)
            if mark is not None:
                mark_dist = nearest_edge(mark[0], mark[1], bbox)[1]
                # Mark must be at/ past the board edge relative to the origin
                if mark_dist > body_edge_dist + 0.35:
                    bad += 1
                    report.add(
                        "FAIL",
                        "orientation",
                        f"{ref}: footprint 'PCB Edge' mark faces inland "
                        f"(mark_dist={mark_dist:.2f}, origin_dist={body_edge_dist:.2f} "
                        f"on {use_edge}) — receptacle would be backwards",
                    )
            elif spec.get("require_pcb_edge_mark"):
                bad += 1
                report.add(
                    "FAIL",
                    "orientation",
                    f"{ref}: expected footprint 'PCB Edge' mark missing",
                )
            elif spec.get("pads_inland"):
                # RF module: pad cloud inland of origin along outward axis
                if ((cx - x) * ox + (cy - y) * oy) > 0.5:
                    bad += 1
                    report.add(
                        "FAIL",
                        "orientation",
                        f"{ref}: pads not inland of body on {use_edge} edge "
                        f"(antenna/module facing wrong way)",
                    )
            elif spec.get("body_inland"):
                # Horizontal screw terminal: F.Fab body must sit inland of the pad row.
                # On the top edge that means fab centroid Y > pad Y (board Y grows inland).
                fab_ys = []
                for g in fp.GraphicalItems():
                    try:
                        if g.GetLayer() != pcbnew.F_Fab:
                            continue
                        s, e = g.GetStart(), g.GetEnd()
                        fab_ys.extend([to_mm(s.y), to_mm(e.y)])
                    except Exception:
                        continue
                if fab_ys and pad_ys:
                    fab_c = sum(fab_ys) / len(fab_ys)
                    pad_c = sum(pad_ys) / len(pad_ys)
                    if use_edge == "top" and fab_c < pad_c - 1.0:
                        bad += 1
                        report.add(
                            "FAIL",
                            "orientation",
                            f"{ref}: terminal body hangs off top edge "
                            f"(fab_y={fab_c:.1f}, pad_y={pad_c:.1f}) — wire entry would face inland",
                        )
                    elif use_edge == "bottom" and fab_c > pad_c + 1.0:
                        bad += 1
                        report.add(
                            "FAIL",
                            "orientation",
                            f"{ref}: terminal body not inland of pads on bottom edge",
                        )
                    elif pad_edge_dist > body_edge_dist + 2.0:
                        bad += 1
                        report.add(
                            "FAIL",
                            "orientation",
                            f"{ref}: terminal body not inland of pads on {use_edge}",
                        )
            elif not facing_out and body_edge_dist > pad_edge_dist + 1.0:
                bad += 1
                report.add(
                    "FAIL",
                    "orientation",
                    f"{ref}: connector body not facing off-board on {use_edge} edge",
                )

        exp_rot = spec.get("expected_rot_deg")
        if exp_rot is not None:
            got = fp_orientation_deg(fp) % 360
            exp = exp_rot % 360
            if abs((got - exp + 180) % 360 - 180) > 1.0:
                bad += 1
                report.add(
                    "FAIL",
                    "orientation",
                    f"{ref}: rotation {got:.1f}° != expected {exp:.1f}°",
                )

        report.add(
            "INFO",
            "orientation",
            f"{ref} at ({x:.1f},{y:.1f}) rot={fp_orientation_deg(fp):.0f}° "
            f"nearest={edge}@{dist:.1f}mm fp={fpid.split(':')[-1] if fpid else '?'}",
        )
    if bad == 0:
        report.add("INFO", "orientation", "Edge connectors face off-board with correct footprints")


def check_silk_labels(board, report: Report) -> None:
    """Reference designators near parts, not sitting on pads."""
    import pcbnew

    bad_far = bad_cover = 0
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if ref.startswith("H"):
            continue
        # Reference field text position
        try:
            # KiCad 10
            text = None
            for t in fp.GraphicalItems():
                pass
            ref_item = fp.Reference() if hasattr(fp, "Reference") else None
            if ref_item is None and hasattr(fp, "GetFieldByName"):
                ref_item = fp.GetFieldByName("Reference")
            if ref_item is None:
                continue
            tp = ref_item.GetPosition()
            tx, ty = to_mm(tp.x), to_mm(tp.y)
        except Exception:
            continue
        if ref_item.IsVisible() is False if hasattr(ref_item, "IsVisible") else False:
            continue
        fp_pos = fp.GetPosition()
        fx, fy = to_mm(fp_pos.x), to_mm(fp_pos.y)
        dist = math.hypot(tx - fx, ty - fy)
        if dist > SILK_MAX_DIST_MM:
            bad_far += 1
            report.add(
                "FAIL",
                "silk",
                f"{ref} silk at ({tx:.1f},{ty:.1f}) is {dist:.1f} mm from part "
                f"(max {SILK_MAX_DIST_MM} mm)",
            )
        # covered by a pad of this (or any) footprint?
        covered = False
        for pad in fp.Pads():
            pp = pad.GetPosition()
            px, py = to_mm(pp.x), to_mm(pp.y)
            size = pad.GetSize()
            hx, hy = to_mm(size.x) / 2 + SILK_MIN_DIST_FROM_PAD_MM, to_mm(size.y) / 2 + SILK_MIN_DIST_FROM_PAD_MM
            if abs(tx - px) <= hx and abs(ty - py) <= hy:
                covered = True
                break
        if covered:
            bad_cover += 1
            report.add(
                "FAIL",
                "silk",
                f"{ref} silk label sits on/over its own pad copper",
            )
    if bad_far == 0 and bad_cover == 0:
        report.add("INFO", "silk", "Reference labels are near parts and clear of their pads")


def check_orphan_copper(board, report: Report) -> list:
    """Tracks/vias that do not copper-connect to any pad — cosmetic leftovers."""
    board.BuildConnectivity()
    conn = board.GetConnectivity()
    orphans = []
    for t in board.GetTracks():
        net = t.GetNetname() or ""
        if not net or "unconnected" in net.lower():
            # keep truly no-connect intentional? still orphan if no pad
            pass
        try:
            items = list(conn.GetConnectedItems(t))
        except Exception:
            continue
        has_pad = any(it.GetClass() == "PAD" for it in items)
        if has_pad:
            continue
        # ignore if connected to a zone of a real net (pour-only stitching)
        has_zone = any(it.GetClass() == "ZONE" for it in items)
        if has_zone and net in {"GND", "+12V_PROT", "+12V_FUSED", "+12V_IN", "+5V", "+3V3", "+12V_RELAY_BUS"}:
            continue
        orphans.append(t)
        if t.GetClass() == "PCB_VIA":
            p = t.GetPosition()
            msg = f"Orphan via net={net!r} at ({to_mm(p.x):.3f},{to_mm(p.y):.3f})"
        else:
            s, e = t.GetStart(), t.GetEnd()
            msg = (
                f"Orphan track net={net!r} "
                f"({to_mm(s.x):.2f},{to_mm(s.y):.2f})->({to_mm(e.x):.2f},{to_mm(e.y):.2f})"
            )
        report.add("FAIL", "orphan_copper", msg)
    if not orphans:
        report.add("INFO", "orphan_copper", "No orphan tracks/vias (all touch a pad or power pour)")
    return orphans


def remove_orphans(board, orphans: list) -> int:
    n = 0
    for t in orphans:
        board.Remove(t)
        n += 1
    return n


def fix_silk_labels(board) -> int:
    """Pull stranded reference designators next to their footprints."""
    import pcbnew

    moved = 0
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if ref.startswith("H"):
            continue
        ref_item = fp.Reference() if hasattr(fp, "Reference") else None
        if ref_item is None:
            continue
        tp = ref_item.GetPosition()
        tx, ty = to_mm(tp.x), to_mm(tp.y)
        fp_pos = fp.GetPosition()
        fx, fy = to_mm(fp_pos.x), to_mm(fp_pos.y)
        dist = math.hypot(tx - fx, ty - fy)
        covered = False
        for pad in fp.Pads():
            pp = pad.GetPosition()
            px, py = to_mm(pp.x), to_mm(pp.y)
            size = pad.GetSize()
            hx = to_mm(size.x) / 2 + SILK_MIN_DIST_FROM_PAD_MM
            hy = to_mm(size.y) / 2 + SILK_MIN_DIST_FROM_PAD_MM
            if abs(tx - px) <= hx and abs(ty - py) <= hy:
                covered = True
                break
        if dist <= SILK_MAX_DIST_MM and not covered:
            continue
        # Place just above footprint center (toward decreasing Y), clear of pads
        nx, ny = fx, fy - 2.5
        # If that lands on a pad, try below / left / right
        candidates = [
            (fx, fy - 2.5),
            (fx, fy + 2.5),
            (fx - 3.0, fy),
            (fx + 3.0, fy),
            (fx - 2.0, fy - 2.0),
        ]
        chosen = candidates[0]
        for cx, cy in candidates:
            ok = True
            for pad in fp.Pads():
                pp = pad.GetPosition()
                px, py = to_mm(pp.x), to_mm(pp.y)
                size = pad.GetSize()
                hx = to_mm(size.x) / 2 + 0.4
                hy = to_mm(size.y) / 2 + 0.4
                if abs(cx - px) <= hx and abs(cy - py) <= hy:
                    ok = False
                    break
            if ok:
                chosen = (cx, cy)
                break
        ref_item.SetPosition(pcbnew.VECTOR2I(mm(chosen[0]), mm(chosen[1])))
        moved += 1
    return moved


def check_bom(report: Report) -> None:
    bom = PROD_DIR / "BOM_at14_controller.csv"
    if not bom.exists():
        report.add("FAIL", "bom", f"BOM missing at {bom}")
        return
    missing = []
    with bom.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            pn = (row.get("Mfg Part #") or "").strip()
            des = row.get("Designator") or "?"
            if not pn:
                missing.append(des)
    if missing:
        report.add("FAIL", "bom", f"BOM rows missing Mfg Part #: {', '.join(missing)}")
    else:
        report.add("INFO", "bom", "All BOM rows have Mfg Part #")


def check_production_build(report: Report) -> None:
    """Gerbers + BOM + CPL must build and look non-empty."""
    from generate_production import export_gerbers, write_bom, write_cpl

    try:
        bom = write_bom()
        cpl = write_cpl()
        zpath = export_gerbers()
    except Exception as e:
        report.add("FAIL", "build", f"Production export failed: {e}")
        return

    for label, path in (("BOM", bom), ("CPL", cpl), ("gerbers.zip", zpath)):
        if not path.exists() or path.stat().st_size < 64:
            report.add("FAIL", "build", f"{label} missing or tiny: {path}")
        else:
            report.add("INFO", "build", f"{label} OK ({path.stat().st_size} bytes)")

    if zpath.exists():
        try:
            with zipfile.ZipFile(zpath, "r") as zf:
                names = zf.namelist()
            need = (".gtl", ".gbl", ".g1", ".g2", ".gm1", ".drl")
            missing = [ext for ext in need if not any(n.lower().endswith(ext) for n in names)]
            if missing:
                report.add("FAIL", "build", f"gerbers.zip missing layers: {missing}")
            else:
                report.add("INFO", "build", f"gerbers.zip has {len(names)} files, required layers present")
        except zipfile.BadZipFile:
            report.add("FAIL", "build", "gerbers.zip is not a valid zip")


def write_reports(report: Report) -> tuple[Path, Path]:
    PROD_DIR.mkdir(parents=True, exist_ok=True)
    jpath = PROD_DIR / "sanity_report.json"
    tpath = PROD_DIR / "sanity_report.txt"
    payload = {
        "ok": report.ok,
        "edge_clearance_mm": EDGE_CLEARANCE_MM,
        "pcb": str(PCB_PATH),
        "findings": [asdict(f) for f in report.findings],
    }
    jpath.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    lines = [
        f"AT-14 sanity check: {'PASS' if report.ok else 'FAIL'}",
        f"PCB: {PCB_PATH}",
        f"Edge clearance required: {EDGE_CLEARANCE_MM} mm",
        "",
    ]
    for f in report.findings:
        lines.append(f"[{f.severity}] {f.check}: {f.message}")
    fails = sum(1 for f in report.findings if f.severity == "FAIL")
    warns = sum(1 for f in report.findings if f.severity == "WARN")
    lines += ["", f"Summary: {fails} FAIL, {warns} WARN"]
    tpath.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return jpath, tpath


def run_checks(board, report: Report, *, do_build: bool) -> list:
    print("Checking geometry vs Edge.Cuts ...")
    check_geometry(board, report)

    print("Checking footprints / pad nets vs parts_db ...")
    check_footprints_vs_parts_db(board, report)

    print("Checking edge-connector orientation ...")
    check_edge_connector_orientation(board, report)

    print("Checking pad-level net continuity ...")
    check_pad_connectivity(board, report)

    print("Checking silk labels ...")
    check_silk_labels(board, report)

    print("Checking orphan copper ...")
    orphans = check_orphan_copper(board, report)

    print("Running KiCad DRC ...")
    drc_path = run_drc_json()
    check_drc_json(report, drc_path)

    print("Checking BOM ...")
    check_bom(report)

    if do_build:
        print("Building production package ...")
        check_production_build(report)

    print("Checking product intent (screw J2, USB, channels, firmware) ...")
    try:
        import verify_intent

        intent = verify_intent.Report()
        verify_intent.check_j2_is_screw_terminal(board, intent)
        verify_intent.check_j2_pinout(board, intent)
        verify_intent.check_j2_wire_entry_off_edge(board, intent)
        verify_intent.check_j3_usb(board, intent)
        verify_intent.check_j1_is_screw_power(board, intent)
        verify_intent.check_physical_usability(board, intent)
        verify_intent.check_channel_paths(board, intent)
        verify_intent.check_drive_chain_electrical(board, intent)
        verify_intent.check_power_path(board, intent)
        verify_intent.check_firmware_gpio_lock(board, intent)
        verify_intent.check_parts_db_matches_pcb(board, intent)
        verify_intent.check_ina219_present(board, intent)
        for msg in intent.fails:
            report.add("FAIL", "intent", msg)
        for msg in intent.warns:
            report.add("WARN", "intent", msg)
        if not intent.fails:
            report.add("INFO", "intent", "Product-intent contracts hold")
    except Exception as exc:
        report.add("FAIL", "intent", f"verify_intent crashed: {exc}")

    return orphans


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fix",
        action="store_true",
        help="Remove orphan copper leftovers, save board, re-check",
    )
    parser.add_argument(
        "--skip-build",
        action="store_true",
        help="Skip gerber/BOM/CPL rebuild (faster iterate)",
    )
    args = parser.parse_args()

    ensure_kicad_python()
    import pcbnew

    if not PCB_PATH.exists():
        print(f"FAIL: PCB not found: {PCB_PATH}", file=sys.stderr)
        return 2

    report = Report()
    print(f"Loading {PCB_PATH} ...")
    board = pcbnew.LoadBoard(str(PCB_PATH))

    orphans = run_checks(board, report, do_build=not args.skip_build)

    if args.fix:
        changed = False
        if orphans:
            print(f"--fix: removing {len(orphans)} orphan copper items ...")
            n = remove_orphans(board, orphans)
            print(f"Removed {n} orphan items")
            changed = True
        print("--fix: repositioning stranded silk refs ...")
        nsilk = fix_silk_labels(board)
        print(f"Moved {nsilk} silk labels")
        if nsilk:
            changed = True
        if changed:
            filler = pcbnew.ZONE_FILLER(board)
            filler.Fill(board.Zones())
            board.Save(str(PCB_PATH))
            print(f"Saved {PCB_PATH}")
        report = Report()
        board = pcbnew.LoadBoard(str(PCB_PATH))
        run_checks(board, report, do_build=not args.skip_build)

    jpath, tpath = write_reports(report)
    print(tpath.read_text(encoding="utf-8"))
    print(f"Wrote {tpath}")
    print(f"Wrote {jpath}")
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
