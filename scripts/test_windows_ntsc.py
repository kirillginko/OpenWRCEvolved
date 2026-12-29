"""Check the NTSC (60 Hz) mode of the Windows launch scripts."""
import os
import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


SCRIPTS = Path(__file__).parent
launch = runpy.run_path(str(SCRIPTS / "Run-PreparedWindows.py"))
pnach = runpy.run_path(str(SCRIPTS / "Pnach-Runtime.py"))

SAMPLE = "[NTSC]\npatch=1,EE,20200100,extended,00a0402d\n"


def make_backend(root):
    """A backend with a stand-in CRC tool and a boot program whose CRC it reports as CBBC2E7F."""
    (root / "scripts").mkdir()
    (root / "scripts" / "pnach.py").write_text("def crc(data):\n    return 0xCBBC2E7F\n")
    disc = root / "games" / "slot" / "disc"
    disc.mkdir(parents=True)
    (disc / "SCES_532.47").write_bytes(b"elf")


class InstallTests(unittest.TestCase):
    def install(self, name="SCES-53247_CBBC2E7F.pnach", serial="SCES-53247", text=SAMPLE):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        make_backend(root)
        source = root / name
        source.write_text(text)
        return pnach["install"](source, serial, root, "slot", "SCES_532.47", root / "data")

    def test_writes_the_runtime_list_named_by_its_contents(self):
        listed, key = self.install()
        self.assertEqual(listed.name, f"patches-{key}.txt")
        self.assertEqual(listed.read_bytes(), b"1 00200100 4 A0402D\n")
        self.assertRegex(key, r"^[0-9a-f]{16}$")

    def test_refuses_another_edition(self):
        with self.assertRaisesRegex(ValueError, "SCES-53247"):
            self.install(serial="SCES-53680")

    def test_refuses_a_file_made_for_another_program(self):
        with self.assertRaisesRegex(ValueError, "CRC 00000001"):
            self.install(name="SCES-53247_00000001.pnach")


class DirectLaunchTests(unittest.TestCase):
    def run_direct(self, ntsc=True, save=True, scale=None, existing_card=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        make_backend(root)
        source = root / "SCES-53247_CBBC2E7F.pnach"
        source.write_text(SAMPLE)
        build = root / "build" / "native-slot"
        build.mkdir(parents=True)
        (build / ".wrc-ready").write_text(launch["RUNNER_REVISION"])
        for name in ("ps2run.exe", "SDL2.dll"):
            (build / name).touch()
        compiler = root / "portable/llvm-mingw/bin/clang++.exe"
        compiler.parent.mkdir(parents=True)
        compiler.touch()
        data = root / "data"
        data.mkdir()
        (data / "wrc-sces-53247.ps2").write_bytes(b"pal card")
        if existing_card is not None:
            (data / "wrc-sces-53247-ntsc.ps2").write_bytes(existing_card)
        args = SimpleNamespace(SetupDirectory=root, DataDirectory=data, RenderScale=scale,
                               ControllerLayout=None, WindowSize=None, Fullscreen=False,
                               Widescreen=False, Headless=False, NoSave=not save, FrameLimit=0,
                               NtscPnach=source if ntsc else None)
        identity = dict(serial="SCES-53247", version="2.00", video="PAL", program="SCES_532.47")
        with patch.dict(os.environ, {}, clear=True), patch.object(
                subprocess, "run", return_value=SimpleNamespace(returncode=0)) as run, patch("builtins.print"), \
                patch.object(subprocess, "CREATE_NO_WINDOW", 0, create=True):
            self.assertEqual(launch["launch"](args, root / "game.iso", root, identity, "slot"), 0)
        self.command = run.call_args.args[0]
        self.env = run.call_args.kwargs["env"]
        self.data = data

    def test_runs_the_ntsc_mode_with_its_own_cache_and_card(self):
        self.run_direct()
        self.assertIn("--ntsc", self.command)
        self.assertNotIn("--pal", self.command)
        listed = Path(self.command[self.command.index("--patches") + 1])
        key = listed.stem.removeprefix("patches-")
        self.assertTrue(Path(self.env["PS2_EE_LIVE"]).parent.name.endswith(f"slot-ntsc-{key}"))
        card = self.data / "wrc-sces-53247-ntsc.ps2"
        self.assertEqual(self.command[self.command.index("--memcard") + 1], str(card))
        self.assertEqual(card.read_bytes(), b"pal card")
        for name, value in (("PS2_FULL_DISPLAY", "1"), ("PS2_EE_INTERACTIVE", "0"),
                            ("PS2_EE_LIVE_REPEATED_INTERPRET", "0"), ("PS2_TILE_THREAD", "1"),
                            ("PS2_GPU_SUBMIT_THREAD", "1")):
            self.assertEqual(self.env.get(name), value, name)
        self.assertEqual(self.env["PS2_EE_CXX"], self.env["PS2_VU_CXX"])

    def test_keeps_an_existing_ntsc_card(self):
        self.run_direct(existing_card=b"ntsc card")
        self.assertEqual((self.data / "wrc-sces-53247-ntsc.ps2").read_bytes(), b"ntsc card")

    def test_no_save_makes_no_card(self):
        self.run_direct(save=False)
        self.assertNotIn("--memcard", self.command)
        self.assertFalse((self.data / "wrc-sces-53247-ntsc.ps2").exists())

    def test_without_a_patch_file_the_disc_stays_pal(self):
        self.run_direct(ntsc=False)
        self.assertIn("--pal", self.command)
        self.assertNotIn("--patches", self.command)
        self.assertNotIn("PS2_FULL_DISPLAY", self.env)


BUNDLED = SCRIPTS.parent / "ntsc" / "SCES-53247_CBBC2E7F.pnach"


class BundledPatchTests(unittest.TestCase):
    def test_holds_only_the_ntsc_section_and_names_its_author(self):
        text = BUNDLED.read_text(encoding="utf-8")
        self.assertEqual([line for line in text.splitlines() if line.startswith("[")], ["[NTSC]"])
        self.assertIn("author=github.com/igorciz777", text)

    def test_converts_to_the_list_the_full_patch_file_gives(self):
        self.assertEqual(pnach["runtime_list"](BUNDLED, "NTSC"),
                         "2 00100240 0 01110000\n1 0010030C 4 A0402D\n2 004D9DC4 0 02010063\n"
                         "1 003064B0 4 24050200\n1 003064B8 4 24060200\n")


class PackagingTests(unittest.TestCase):
    def test_the_exe_carries_the_converter(self):
        build = (SCRIPTS / "New-WindowsPreview.ps1").read_text(encoding="utf-8")
        self.assertIn("support/scripts/Pnach-Runtime.py", build)
        self.assertIn("support/ntsc/SCES-53247_CBBC2E7F.pnach", build)


if __name__ == "__main__":
    unittest.main()
