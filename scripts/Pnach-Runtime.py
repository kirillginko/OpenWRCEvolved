"""Convert one section of a player-supplied PCSX2 patch file into the runner's --patches list.

Each output line is "place address bytes value" (hex address and value), as runtime/src/system.cpp reads it:
place 0 writes once at boot, place 1 writes every frame, and place 2 is a guard taken from PCSX2's extended
code D, which lets the next lines apply only while a byte or 16-bit value in memory passes its test
(ps2-native-recomp-z-wrc-pnach-guards.patch). Lines this runtime cannot reproduce are rejected, so a
section is never applied in part.
"""

import argparse
import hashlib
import json
import re
import runpy
import sys
from pathlib import Path

PLAIN = {"byte": 1, "short": 2, "word": 4}
EXTENDED_WRITES = {0x0: 1, 0x1: 2, 0x2: 4}
LINE = re.compile(r"^patch\s*=\s*([01])\s*,\s*EE\s*,\s*([0-9A-Fa-f]{1,8})\s*,\s*(\w+)\s*,\s*([0-9A-Fa-f]{1,16})\s*$")


# The launcher's names for the sections it can add to a run, apart from NTSC.
MODS = {"debug-menu": "Enable Debug Menu", "motion-blur": "Disable Motion Blur", "ffb": "Improved FFB",
        "draw-distance": "Extend Draw Distance", "crowd": "Always Draw 3D Crowd",
        "16:10": "16:10", "21:9": "21:9", "32:9": "32:9"}
RATIOS = ("16:10", "21:9", "32:9")


class PnachError(ValueError):
    pass


def sections_for(mods, ntsc):
    """The patch file sections that the chosen options stand for, NTSC first."""
    unknown = [mod for mod in mods if mod not in MODS]
    if unknown:
        raise PnachError(f"There is no patch option called {unknown[0]}. Choose from {', '.join(MODS)}.")
    if sum(mod in RATIOS for mod in mods) > 1:
        raise PnachError("Choose only one aspect ratio.")
    return (["NTSC"] if ntsc else []) + [MODS[mod] for mod in mods]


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


def runtime_list(source, *sections):
    """The --patches list for sections of a patch file, as text."""
    text = source.read_text(encoding="utf-8-sig", errors="replace")
    entries = [entry for section in sections for entry in convert(text, section)]
    return "".join(f"{p} {a:08X} {s} {v:08X}\n" if p == 2 else f"{p} {a:08X} {s} {v:X}\n"
                   for p, a, s, v in entries)


def install(source, serial, backend, slot, program, data, sections=("NTSC",)):
    """Check a patch file and keep the runtime list of its sections under data/cache/ntsc, for Windows.

    Returns the list's path and the key that names it and the NTSC cache. MacRun does the same steps.
    """
    if serial != "SCES-53247":
        raise PnachError("The patches are for SCES-53247. This disc is a different edition.")
    # PCSX2 names patch files after the CRC of the executable they were written for.
    named = re.search(r"_([0-9A-Fa-f]{8})\.pnach$", source.name)
    if named:
        crc = runpy.run_path(str(backend / "scripts" / "pnach.py"))["crc"]
        actual = f"{crc((backend / 'games' / slot / 'disc' / program).read_bytes()):08X}"
        if named.group(1).upper() != actual:
            raise PnachError(f"The patch file is for CRC {named.group(1).upper()}, but this disc's program is {actual}.")
    listed = runtime_list(source, *sections).encode("ascii")
    key = hashlib.sha256(listed).hexdigest()[:16]
    folder = data / "cache" / "ntsc"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"patches-{key}.txt"
    target.write_bytes(listed)
    return target, key


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pnach", type=Path)
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--section", default="NTSC")
    parser.add_argument("--install", type=Path, metavar="DATA", help="keep the list under DATA and print its path")
    for name in ("serial", "backend", "slot", "program"):
        parser.add_argument("--" + name)
    parser.add_argument("--mods", help="with --install: patch options to add, separated by commas")
    parser.add_argument("--with-ntsc", action="store_true", help="with --mods: the NTSC section as well")
    args = parser.parse_args()
    if bool(args.output) == bool(args.install):
        parser.error("Give either an output file or --install.")
    try:
        if args.install:
            sections = sections_for(args.mods.split(","), args.with_ntsc) if args.mods else ["NTSC"]
            target, key = install(args.pnach, args.serial, Path(args.backend), args.slot, args.program, args.install,
                                  sections)
            print(json.dumps({"list": str(target), "key": key}))
        else:
            args.output.write_text(runtime_list(args.pnach, args.section), encoding="ascii")
    except (OSError, PnachError) as error:
        print(f"Cannot use the patch file: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
