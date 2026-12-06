"""Extract KiCad symbols (resolving extends) for embedding into a schematic."""
from __future__ import annotations

import re
from pathlib import Path

from kicad_paths import SYMBOLS


def _extract_balanced(text: str, start: int) -> str:
    depth = 0
    for idx, ch in enumerate(text[start:], start=start):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return text[start : idx + 1]
    raise ValueError("Unbalanced s-expression")


def extract_symbol(lib_file: Path, name: str) -> str:
    text = lib_file.read_text(encoding="utf-8")
    key = f'(symbol "{name}"'
    i = text.find(key)
    if i < 0:
        raise KeyError(f"{name} not in {lib_file.name}")
    body = _extract_balanced(text, i)

    m = re.search(r'\(extends\s+"([^"]+)"\)', body)
    if m:
        parent_name = m.group(1)
        parent = extract_symbol(lib_file, parent_name)
        # Merge: take parent geometry/pins, override properties from child
        # Simplest reliable approach: rename parent symbol to child name and
        # overlay child property values.
        parent = re.sub(
            rf'\(symbol "{re.escape(parent_name)}"',
            f'(symbol "{name}"',
            parent,
            count=1,
        )
        parent = re.sub(
            rf'\(symbol "{re.escape(parent_name)}_',
            f'(symbol "{name}_',
            parent,
        )
        for prop in ("Value", "Footprint", "Datasheet", "Description", "ki_keywords", "ki_fp_filters"):
            cm = re.search(rf'\(property "{prop}" "([^"]*)"', body)
            if cm:
                parent = re.sub(
                    rf'(\(property "{prop}" ")[^"]*(")',
                    rf"\g<1>{cm.group(1)}\2",
                    parent,
                    count=1,
                )
        return parent
    return body


def collect_symbols(parts) -> dict[str, str]:
    """Map 'Lib:Symbol' -> symbol s-expr body (without outer lib wrapper)."""
    needed: dict[tuple[str, str], None] = {}
    for p in parts:
        if p.symbol_lib == "Mechanical":
            continue
        needed[(p.symbol_lib, p.symbol)] = None

    out: dict[str, str] = {}
    for lib, sym in needed:
        lib_file = SYMBOLS / f"{lib}.kicad_sym"
        if not lib_file.exists():
            raise FileNotFoundError(lib_file)
        body = extract_symbol(lib_file, sym)
        key = f"{lib}:{sym}"
        out[key] = body
    return out
