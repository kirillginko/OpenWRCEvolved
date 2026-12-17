"""Convert one section of a player-supplied PCSX2 patch file into the runner's --patches list.

Each output line is "place address bytes value" (hex address and value), as runtime/src/system.cpp reads it:
place 0 writes once at boot, place 1 writes every frame, and place 2 is a guard taken from PCSX2's extended
code D, which lets the next lines apply only while a byte or 16-bit value in memory passes its test
(ps2-native-recomp-z-wrc-pnach-guards.patch). Lines this runtime cannot reproduce are rejected, so a
section is never applied in part.
"""

import argparse
import re
import sys
from pathlib import Path

PLAIN = {"byte": 1, "short": 2, "word": 4}
EXTENDED_WRITES = {0x0: 1, 0x1: 2, 0x2: 4}
LINE = re.compile(r"^patch\s*=\s*([01])\s*,\s*EE\s*,\s*([0-9A-Fa-f]{1,8})\s*,\s*(\w+)\s*,\s*([0-9A-Fa-f]{1,16})\s*$")


class PnachError(ValueError):
    pass


def section_lines(text, section):
    """The patch lines of [section], with their line numbers. Comments start with // or #."""
    current = None
    found = False
    lines = []
    for number, raw in enumerate(text.splitlines(), 1):
        line = re.split(r"//|#", raw, maxsplit=1)[0].strip()
        header = re.fullmatch(r"\[(.+)\]", line)
        if header:
            current = header.group(1).strip()
            found = found or current == section
            continue
        if current == section and line.lower().startswith("patch"):
            lines.append((number, line))
    if not found:
        raise PnachError(f"The patch file has no [{section}] section.")
    if not lines:
        raise PnachError(f"The [{section}] section has no patch lines.")
    return lines


def convert(text, section):
    entries = []
    guarded = 0
    for number, line in section_lines(text, section):
        match = LINE.match(line)
        if not match:
            raise PnachError(f"Line {number} is not an EE patch line this launcher understands.")
        place, address, kind, value = int(match.group(1)), int(match.group(2), 16), match.group(3).lower(), int(match.group(4), 16)
        if kind in PLAIN:
            size = PLAIN[kind]
            target = address & 0x01FFFFFF
        elif kind == "extended":
            code = address >> 28
            target = address & 0x01FFFFFF
            if code == 0xD:
                lines = value >> 24
                if not lines or (value >> 20) & 0xF > 3 or (value >> 16) & 0xF > 1:
                    raise PnachError(f"Line {number} has a conditional this launcher cannot evaluate.")
                entries.append((2, target, 0, value & 0xFFFFFFFF))
                guarded = max(guarded, lines)
                continue
            if code not in EXTENDED_WRITES:
                raise PnachError(f"Line {number} uses extended code {code:X}, which this launcher cannot apply.")
            size = EXTENDED_WRITES[code]
        else:
            raise PnachError(f"Line {number} uses the '{kind}' type, which this launcher cannot apply.")
        if size > 1 and target % size:
            raise PnachError(f"Line {number} writes {size} bytes at an unaligned address.")
        value &= (1 << (8 * size)) - 1
        entries.append((place, target, size, value))
        guarded = max(guarded - 1, 0)
    if guarded:
        raise PnachError(f"The [{section}] section ends before all lines of its last conditional.")
    return entries


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pnach", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--section", default="NTSC")
    args = parser.parse_args()
    try:
        text = args.pnach.read_text(encoding="utf-8-sig", errors="replace")
        entries = convert(text, args.section)
    except (OSError, PnachError) as error:
        print(f"Cannot use the patch file: {error}", file=sys.stderr)
        return 2
    args.output.write_text("".join(f"{p} {a:08X} {s} {v:08X}\n" if p == 2 else f"{p} {a:08X} {s} {v:X}\n"
                                   for p, a, s, v in entries), encoding="ascii")
    return 0


if __name__ == "__main__":
    sys.exit(main())
