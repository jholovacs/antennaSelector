"""Export Specctra DSN → Freerouting → import SES → refill zones → save."""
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

    # Fill zones before export so power planes are present
    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())

    print(f"Exporting Specctra DSN → {dsn}")
    ok = pcbnew.ExportSpecctraDSN(board, str(dsn))
    if not ok:
        print("ExportSpecctraDSN failed")
        return 1

    # Freerouting batch: autoroute then write .ses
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
    # Freerouting writes progress to stdout/stderr; allow long runtime
    proc = subprocess.run(cmd, cwd=str(PROD_DIR))
    print(f"Freerouting exit code: {proc.returncode}")
    if not ses.exists():
        print(f"No session file produced at {ses}")
        return 1

    print(f"Importing Specctra SES ← {ses}")
    # Reload clean board then import session tracks
    board = pcbnew.LoadBoard(str(PCB_PATH))
    ok = pcbnew.ImportSpecctraSES(board, str(ses))
    if not ok:
        print("ImportSpecctraSES failed")
        return 1

    print("Refilling zones...")
    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())

    board.Save(str(PCB_PATH))
    print(f"Saved routed board → {PCB_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
