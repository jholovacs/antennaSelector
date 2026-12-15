"""Build complete AT-14 Wi-Fi controller KiCad project + PCBWay package."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from kicad_paths import (  # noqa: E402
    KICAD_PYTHON,
    PCB_PATH,
    PRO_PATH,
    PROJECT_ROOT,
    SCH_PATH,
)
from generate_project import generate_project  # noqa: E402
from generate_schematic import generate_schematic  # noqa: E402
from generate_production import (  # noqa: E402
    export_gerbers,
    export_pos_from_kicad,
    run_drc,
    run_erc,
    write_accessories,
    write_bom,
    write_cpl,
)


def write_lib_tables() -> None:
    """Point project at global KiCad footprint/symbol tables."""
    (PROJECT_ROOT / "fp-lib-table").write_text(
        '(fp_lib_table\n  (version 7)\n)\n',
        encoding="utf-8",
    )
    (PROJECT_ROOT / "sym-lib-table").write_text(
        '(sym_lib_table\n  (version 7)\n)\n',
        encoding="utf-8",
    )


def patch_project_sheet_uuid() -> None:
    text = SCH_PATH.read_text(encoding="utf-8")
    m = re.search(r'\(uuid\s+"([^"]+)"\)', text)
    if not m:
        return
    sheet_uuid = m.group(1)
    pro = PRO_PATH.read_text(encoding="utf-8")
    pro = pro.replace('["PLACEHOLDER", "Root"]', f'["{sheet_uuid}", "Root"]')
    PRO_PATH.write_text(pro, encoding="utf-8")


def generate_pcb_with_kicad_python() -> None:
    script = SCRIPT_DIR / "generate_pcb.py"
    cmd = [str(KICAD_PYTHON), str(script)]
    print("Running PCB generator:", " ".join(cmd))
    subprocess.run(cmd, check=True, cwd=str(SCRIPT_DIR))


def main() -> int:
    PROJECT_ROOT.mkdir(parents=True, exist_ok=True)
    write_lib_tables()
    generate_project()
    print("Generating schematic...")
    generate_schematic()
    patch_project_sheet_uuid()
    print("Generating PCB via KiCad pcbnew...")
    generate_pcb_with_kicad_python()
    print("Generating production package...")
    write_bom()
    write_accessories()
    write_cpl()
    export_gerbers()
    export_pos_from_kicad()
    erc = run_erc()
    drc = run_drc()
    from generate_production import run_sanity_check  # noqa: E402

    sanity_rc = run_sanity_check()
    print("\n=== Build complete ===")
    print(f"Project: {PRO_PATH}")
    print(f"Schematic: {SCH_PATH}")
    print(f"PCB: {PCB_PATH}")
    print(f"ERC report: {erc}")
    print(f"DRC report: {drc}")
    print(f"Sanity: {'PASS' if sanity_rc == 0 else 'FAIL'}")
    return sanity_rc


if __name__ == "__main__":
    raise SystemExit(main())
