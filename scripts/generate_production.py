"""Generate PCBWay BOM, CPL, Gerbers, and drill package."""
from __future__ import annotations

import csv
import math
import subprocess
import zipfile
from pathlib import Path

from kicad_paths import KICAD_CLI, PCB_PATH, PROD_DIR, PROJECT_NAME
from parts_db import accessory_rows, bom_rows, build_parts


def write_bom() -> Path:
    PROD_DIR.mkdir(parents=True, exist_ok=True)
    path = PROD_DIR / "BOM_at14_controller.csv"
    rows = bom_rows(build_parts())
    fields = [
        "Item #",
        "Designator",
        "Qty",
        "Manufacturer",
        "Mfg Part #",
        "Description / Value",
        "Package / Footprint",
        "Type (SMD/Through-Hole)",
    ]
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {path} ({len(rows)} line items)")
    return path


def write_accessories() -> Path:
    """Loose parts for the AT-14 5-wire run (mating plug, not SMT)."""
    PROD_DIR.mkdir(parents=True, exist_ok=True)
    path = PROD_DIR / "ACCESSORIES_at14.csv"
    rows = accessory_rows()
    fields = [
        "Designator",
        "Qty",
        "Manufacturer",
        "Mfg Part #",
        "Description",
        "Notes",
    ]
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {path} ({len(rows)} accessories)")
    return path


def write_cpl() -> Path:
    """Centroid / pick-and-place — prefer KiCad POS export, else parts_db."""
    PROD_DIR.mkdir(parents=True, exist_ok=True)
    path = PROD_DIR / "CPL_at14_controller.csv"
    fields = ["Designator", "Mid X (mm)", "Mid Y (mm)", "Layer (Top/Bottom)", "Rotation"]

    rows = []
    # 1) KiCad POS CSV if present
    pos_csv = PROD_DIR / "position_kicad.csv"
    if pos_csv.exists():
        with pos_csv.open(newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for r in reader:
                ref = r.get("Ref") or r.get("Designator") or r.get("reference")
                if not ref or str(ref).startswith("H"):
                    continue
                # KiCad POS columns vary slightly by version
                x = r.get("PosX") or r.get("Mid X") or r.get("X")
                y = r.get("PosY") or r.get("Mid Y") or r.get("Y")
                rot = r.get("Rot") or r.get("Rotation") or r.get("T") or "0"
                side = (r.get("Side") or r.get("Layer") or "top").lower()
                layer = "Bottom" if "bot" in side or side == "bottom" else "Top"
                rows.append(
                    {
                        "Designator": ref,
                        "Mid X (mm)": f"{float(x):.4f}",
                        "Mid Y (mm)": f"{float(y):.4f}",
                        "Layer (Top/Bottom)": layer,
                        "Rotation": f"{float(rot):.1f}",
                    }
                )
        print(f"CPL sourced from {pos_csv.name}")
    if not rows:
        for p in build_parts():
            if p.exclude_bom or p.ref.startswith("H"):
                continue
            rows.append(
                {
                    "Designator": p.ref,
                    "Mid X (mm)": f"{p.x:.4f}",
                    "Mid Y (mm)": f"{p.y:.4f}",
                    "Layer (Top/Bottom)": p.layer,
                    "Rotation": f"{p.rot:.1f}",
                }
            )

    rows.sort(key=lambda r: r["Designator"])
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {path} ({len(rows)} placements)")
    return path


def export_gerbers() -> Path:
    PROD_DIR.mkdir(parents=True, exist_ok=True)
    gerber_dir = PROD_DIR / "gerbers"
    if gerber_dir.exists():
        for f in gerber_dir.iterdir():
            f.unlink()
    else:
        gerber_dir.mkdir()

    layers = [
        "F.Cu",
        "In1.Cu",
        "In2.Cu",
        "B.Cu",
        "F.Paste",
        "B.Paste",
        "F.SilkS",
        "B.SilkS",
        "F.Mask",
        "B.Mask",
        "Edge.Cuts",
    ]
    cmd = [
        str(KICAD_CLI),
        "pcb",
        "export",
        "gerbers",
        "--output",
        str(gerber_dir) + "/",
        "--layers",
        ",".join(layers),
        "--subtract-soldermask",
        "--no-x2",
        str(PCB_PATH),
    ]
    print("Running:", " ".join(cmd))
    subprocess.run(cmd, check=True)

    drill_cmd = [
        str(KICAD_CLI),
        "pcb",
        "export",
        "drill",
        "--output",
        str(gerber_dir) + "/",
        "--format",
        "excellon",
        "--excellon-zeros-format",
        "decimal",
        "--excellon-units",
        "mm",
        "--generate-map",
        "--map-format",
        "gerberx2",
        str(PCB_PATH),
    ]
    print("Running:", " ".join(drill_cmd))
    subprocess.run(drill_cmd, check=True)

    zip_path = PROD_DIR / "gerbers.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(gerber_dir.iterdir()):
            zf.write(f, arcname=f.name)
    print(f"Wrote {zip_path}")
    return zip_path


def export_pos_from_kicad() -> Path | None:
    """Optional: KiCad-native position file for cross-check."""
    out = PROD_DIR / "position_kicad.csv"
    cmd = [
        str(KICAD_CLI),
        "pcb",
        "export",
        "pos",
        "--output",
        str(out),
        "--side",
        "both",
        "--format",
        "csv",
        "--units",
        "mm",
        "--use-drill-file-origin",
        str(PCB_PATH),
    ]
    try:
        subprocess.run(cmd, check=True)
        print(f"Wrote {out}")
        return out
    except subprocess.CalledProcessError as e:
        print(f"kicad pos export skipped/failed: {e}")
        return None


def run_drc() -> Path:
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
    print("Running:", " ".join(cmd))
    # DRC may return non-zero when violations exist — still save report
    subprocess.run(cmd, check=False)
    return report


def run_erc() -> Path:
    from kicad_paths import SCH_PATH

    report = PROD_DIR / "erc_report.json"
    cmd = [
        str(KICAD_CLI),
        "sch",
        "erc",
        "--format",
        "json",
        "--output",
        str(report),
        str(SCH_PATH),
    ]
    print("Running:", " ".join(cmd))
    subprocess.run(cmd, check=False)
    return report


def run_sanity_check() -> int:
    """Production gate — fails hard on pad opens / copper outside outline."""
    import subprocess
    import sys

    from kicad_paths import KICAD_PYTHON, SCRIPTS_DIR

    script = SCRIPTS_DIR / "sanity_check.py"
    cmd = [str(KICAD_PYTHON), str(script)]
    print("Running:", " ".join(cmd))
    return subprocess.call(cmd)


if __name__ == "__main__":
    write_bom()
    write_accessories()
    write_cpl()
    if PCB_PATH.exists():
        export_gerbers()
        export_pos_from_kicad()
        run_drc()
        run_erc()
        raise SystemExit(run_sanity_check())
