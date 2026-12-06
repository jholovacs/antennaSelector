"""Generate at14-wifi-controller.kicad_sch with embedded symbols and net labels."""
from __future__ import annotations

import uuid
from pathlib import Path

from kicad_paths import SCH_PATH, PROJECT_NAME
from parts_db import build_parts
from symbol_extract import collect_symbols


def uid() -> str:
    return str(uuid.uuid4())


def pin_offsets(symbol_body: str) -> dict[str, tuple[float, float]]:
    """Best-effort pin number -> (x,y) offset from symbol origin (schematic units mm)."""
    import re

    offsets: dict[str, tuple[float, float]] = {}
    for m in re.finditer(
        r'\(pin\s+\w+\s+\w+\s+\(at\s+([-\d.]+)\s+([-\d.]+)(?:\s+[-\d.]+)?\)[\s\S]*?\(number\s+"([^"]+)"',
        symbol_body,
    ):
        offsets[m.group(3)] = (float(m.group(1)), float(m.group(2)))
    if not offsets:
        for m in re.finditer(
            r'\(pin\s+\w+\s+\w+\s+\(at\s+([-\d.]+)\s+([-\d.]+)(?:\s+[-\d.]+)?\)[\s\S]*?\(name\s+"[^"]*"[\s\S]*?\(number\s+"([^"]+)"',
            symbol_body,
        ):
            offsets[m.group(3)] = (float(m.group(1)), float(m.group(2)))
    return offsets


def generate_schematic() -> Path:
    parts = [p for p in build_parts() if not p.exclude_bom or p.ref.startswith("H")]
    # Drop mounting holes from schematic electrical (keep optional note)
    parts = [p for p in parts if not p.ref.startswith("H")]
    symbols = collect_symbols(parts)

    lib_symbols_blocks = []
    pin_map: dict[str, dict[str, tuple[float, float]]] = {}
    for key, body in symbols.items():
        lib_symbols_blocks.append(body)
        pin_map[key] = pin_offsets(body)

    instances = []
    labels = []
    texts = []

    # Title block texts
    texts.append(
        f'''\t(text "AT-14 Wi-Fi Antenna Switch Controller\\nKJ5SKJ / PCBWay Turnkey PCBA\\nGPIO map: 25/26/27/33 relays, 16/17/18/19 FB, 21/22 I2C"
\t\t(exclude_from_sim no)
\t\t(at 150 200 0)
\t\t(effects (font (size 2.54 2.54)) (justify left bottom))
\t\t(uuid "{uid()}")
\t)'''
    )

    for p in parts:
        key = f"{p.symbol_lib}:{p.symbol}"
        if key not in symbols:
            continue
        sx, sy = p.sch_x, p.sch_y
        # Place symbol instance
        instances.append(
            f'''\t(symbol
\t\t(lib_id "{key}")
\t\t(at {sx} {sy} {int(p.sch_rot)})
\t\t(unit 1)
\t\t(exclude_from_sim no)
\t\t(in_bom yes)
\t\t(on_board yes)
\t\t(dnp no)
\t\t(uuid "{uid()}")
\t\t(property "Reference" "{p.ref}" (at {sx} {sy + 7.62} 0)
\t\t\t(effects (font (size 1.27 1.27)))
\t\t)
\t\t(property "Value" "{p.value}" (at {sx} {sy + 5.08} 0)
\t\t\t(effects (font (size 1.27 1.27)))
\t\t)
\t\t(property "Footprint" "{p.footprint_lib}:{p.footprint}" (at {sx} {sy} 0)
\t\t\t(effects (font (size 1.27 1.27)) hide)
\t\t)
\t\t(property "Datasheet" "" (at {sx} {sy} 0)
\t\t\t(effects (font (size 1.27 1.27)) hide)
\t\t)
\t\t(property "Description" "{p.description}" (at {sx} {sy} 0)
\t\t\t(effects (font (size 1.27 1.27)) hide)
\t\t)
\t\t(property "Manufacturer" "{p.mfr}" (at {sx} {sy} 0)
\t\t\t(effects (font (size 1.27 1.27)) hide)
\t\t)
\t\t(property "MPN" "{p.mpn}" (at {sx} {sy} 0)
\t\t\t(effects (font (size 1.27 1.27)) hide)
\t\t)
\t\t(instances
\t\t\t(project "{PROJECT_NAME}"
\t\t\t\t(path "/{uid()}" (reference "{p.ref}") (unit 1))
\t\t\t)
\t\t)
\t)'''
        )

        # Global labels at each connected pad
        offsets = pin_map.get(key, {})
        for pad, net in p.pads.items():
            if net == "unconnected":
                continue
            ox, oy = offsets.get(pad, (0.0, -2.54 * (hash(pad) % 5)))
            # Approximate label position at pin tip
            lx = sx + ox
            ly = sy - oy  # schematic Y grows up in some versions; KiCad sch Y increases downward
            # KiCad schematic: +Y is down. Symbol pin at coords are relative with +Y up in symbol editor...
            # Symbol pin (at x y) uses +Y up; instance at (sx,sy) — pin absolute ≈ (sx+x, sy-y)
            ly = sy - oy
            labels.append(
                f'''\t(label "{net}"
\t\t(at {lx:.3f} {ly:.3f} 0)
\t\t(effects (font (size 1.27 1.27)) (justify left))
\t\t(uuid "{uid()}")
\t)'''
            )

    # Sheet-level documentation labels for GPIO map
    gpio_docs = [
        (20, 10, "GPIO25=IN1 ant1 10m"),
        (20, 15, "GPIO26=IN2 ant2 20m"),
        (20, 20, "GPIO27=IN3 ant3 V/U Vert"),
        (20, 25, "GPIO33=IN4 ant4 V/U Horiz"),
        (80, 10, "GPIO16=FB_10M"),
        (80, 15, "GPIO17=FB_20M"),
        (80, 20, "GPIO18=FB_VU_VERT"),
        (80, 25, "GPIO19=FB_VU_HORIZ"),
        (140, 10, "GPIO21=INA219_SDA"),
        (140, 15, "GPIO22=INA219_SCL"),
    ]
    for x, y, t in gpio_docs:
        texts.append(
            f'''\t(text "{t}"
\t\t(exclude_from_sim no)
\t\t(at {x} {y} 0)
\t\t(effects (font (size 1.27 1.27)) (justify left bottom))
\t\t(uuid "{uid()}")
\t)'''
        )

    sheet_uuid = uid()
    content = f'''(kicad_sch
\t(version 20250114)
\t(generator "at14_generator")
\t(generator_version "1.0")
\t(uuid "{sheet_uuid}")
\t(paper "A2")
\t(title_block
\t\t(title "AT-14 Wi-Fi Antenna Switch Controller")
\t\t(date "2026-05-06")
\t\t(rev "A")
\t\t(company "KJ5SKJ")
\t\t(comment 1 "PCBWay Turnkey PCB + SMT Assembly")
\t\t(comment 2 "4-layer FR-4 100x80mm ENIG")
\t)
\t(lib_symbols
{chr(10).join(lib_symbols_blocks)}
\t)
{chr(10).join(texts)}
{chr(10).join(instances)}
{chr(10).join(labels)}
\t(sheet_instances
\t\t(path "/" (page "1"))
\t)
\t(embedded_fonts no)
)
'''
    SCH_PATH.write_text(content, encoding="utf-8")
    return SCH_PATH


if __name__ == "__main__":
    path = generate_schematic()
    print(f"Wrote {path}")
