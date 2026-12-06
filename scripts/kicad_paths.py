"""KiCad installation and project paths."""
from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROJECT_NAME = "at14-wifi-controller"
PROD_DIR = PROJECT_ROOT / "production"
SCRIPTS_DIR = PROJECT_ROOT / "scripts"

# Prefer KiCad 10, then 9, then 8
_KICAD_CANDIDATES = [
    Path(r"C:\Program Files\KiCad\10.0"),
    Path(r"C:\Program Files\KiCad\9.0"),
    Path(r"C:\Program Files\KiCad\8.0"),
]


def find_kicad_root() -> Path:
    for p in _KICAD_CANDIDATES:
        if (p / "bin" / "kicad-cli.exe").exists():
            return p
    raise FileNotFoundError("KiCad 8/9/10 not found under Program Files")


KICAD_ROOT = find_kicad_root()
KICAD_CLI = KICAD_ROOT / "bin" / "kicad-cli.exe"
KICAD_PYTHON = KICAD_ROOT / "bin" / "python.exe"
SYMBOLS = KICAD_ROOT / "share" / "kicad" / "symbols"
FOOTPRINTS = KICAD_ROOT / "share" / "kicad" / "footprints"

SCH_PATH = PROJECT_ROOT / f"{PROJECT_NAME}.kicad_sch"
PCB_PATH = PROJECT_ROOT / f"{PROJECT_NAME}.kicad_pcb"
PRO_PATH = PROJECT_ROOT / f"{PROJECT_NAME}.kicad_pro"
