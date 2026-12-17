import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("pnach_runtime", Path(__file__).with_name("Pnach-Runtime.py"))
pnach = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pnach)

# A synthetic patch file in PCSX2's format. The addresses and values are made up for the test.
SAMPLE = """gametitle=Test
[Other]
patch=1,EE,20200000,extended,11111111

[NTSC]
author=test
// wait until the unpacked code is there
patch=1,EE,D0200040,extended,01110000
patch=1,EE,20200100,extended,00a0402d
# a second guard for two lines
patch=1,EE,D0400010,extended,02010063
patch=1,EE,10300004,extended,0258
patch=0,EE,00300008,extended,7
patch=1,EE,00300010,word,DEADBEEF
"""


class ConvertTests(unittest.TestCase):
    def test_guards_and_writes_keep_their_order(self):
        self.assertEqual(pnach.convert(SAMPLE, "NTSC"), [
            (2, 0x200040, 0, 0x01110000),
            (1, 0x200100, 4, 0x00A0402D),
            (2, 0x400010, 0, 0x02010063),
            (1, 0x300004, 2, 0x0258),
            (0, 0x300008, 1, 0x07),
            (1, 0x300010, 4, 0xDEADBEEF),
        ])

    def test_other_sections_are_left_out(self):
        self.assertEqual(pnach.convert(SAMPLE, "Other"), [(1, 0x200000, 4, 0x11111111)])

    def test_missing_section(self):
        with self.assertRaisesRegex(pnach.PnachError, r"no \[60fps\] section"):
            pnach.convert(SAMPLE, "60fps")

    def test_unsupported_codes_are_rejected(self):
        for line in ("patch=1,EE,60200000,extended,00000001",  # pointer write
                     "patch=1,EE,E0020063,extended,00200000",  # other conditional
                     "patch=1,EE,D0200040,extended,01510000",  # unknown comparison
                     "patch=1,EE,00200000,double,1",
                     "patch=1,IOP,00200000,word,1"):
            with self.subTest(line=line), self.assertRaises(pnach.PnachError):
                pnach.convert(f"[NTSC]\n{line}\n", "NTSC")

    def test_guard_needs_its_lines(self):
        with self.assertRaisesRegex(pnach.PnachError, "ends before"):
            pnach.convert("[NTSC]\npatch=1,EE,D0200040,extended,02110000\npatch=1,EE,20200100,extended,1\n", "NTSC")

    def test_unaligned_word(self):
        with self.assertRaisesRegex(pnach.PnachError, "unaligned"):
            pnach.convert("[NTSC]\npatch=1,EE,20200102,extended,1\n", "NTSC")

    def test_output_matches_the_runner_format(self):
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder) / "game.pnach", Path(folder) / "runtime.txt"
            source.write_text(SAMPLE, encoding="utf-8")
            argv, sys.argv = sys.argv, ["Pnach-Runtime.py", str(source), str(target)]
            try:
                self.assertEqual(pnach.main(), 0)
            finally:
                sys.argv = argv
            self.assertEqual(target.read_text(encoding="ascii").splitlines()[:2],
                             ["2 00200040 0 01110000", "1 00200100 4 A0402D"])


if __name__ == "__main__":
    unittest.main()
