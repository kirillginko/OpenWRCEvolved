import contextlib
import importlib.util
import io
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


spec = importlib.util.spec_from_file_location("stage", Path(__file__).with_name("Warm-Stage.py"))
stage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stage)


class StageTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.args = SimpleNamespace(cache=self.root, serial="SCES-53247", version="2.00",
                                    compiler="cc", disc="disc", runner="runner", progress=True)

    def simulate(self, command, work, env, log, progress):
        self.assertEqual(env["PS2_THREADS"], "0")
        self.assertEqual(env["PS2_VU_LIVE_DRAIN"], "1")
        for kind in ("ee", "vu"):
            (work / kind).mkdir()
            (work / kind / ("12345678-unit" + stage.LIBRARY_SUFFIX)).write_bytes(b"exe")
        (work / "ee/12345678-whole-unit.mark").touch()
        log.write_text("[iop-tty] Init Level\n" + stage.STAGE_PROOF + "\nstopped after 20000 frames\n")

    def test_ntsc_warmup_uses_patches_and_translates_repeated_misses(self):
        patches = self.root / "patches.txt"
        patches.write_text("1 0010030C 4 A0402D\n", encoding="ascii")
        self.args.ntsc_patches = patches
        calls = []

        def simulate(command, work, env, log, progress):
            calls.append((list(command), dict(env)))
            for kind in ("ee", "vu"):
                (work / kind).mkdir(exist_ok=True)
                (work / kind / f"0123abcd-{len(calls)}{stage.LIBRARY_SUFFIX}").write_bytes(b"x")
            log.write_text("[iop-tty] Init Level\n" + stage.STAGE_PROOF + "\nstopped after 20000 frames\n")

        with patch.object(stage, "run_bounded", side_effect=simulate):
            stage.warm(self.args)
        (boot, whole), (command, env), (replay, threaded), *others = calls
        self.assertEqual(len(others), len(stage.RALLIES) - 1)
        for extra, _ in others:
            self.assertEqual(extra[extra.index("--patches") + 1], str(patches))
        self.assertNotIn("--memcard", boot)
        self.assertEqual(boot[boot.index("--frames") + 1], "400")
        self.assertNotIn("--press", boot)
        self.assertEqual(boot[boot.index("--patches") + 1], str(patches))
        self.assertEqual((whole["PS2_EE_LIVE_REUSE"], whole["PS2_EE_LIVE_QUICK"]), ("0", "off"))
        self.assertNotIn("PS2_EE_LIVE_REUSE", env)
        self.assertIn("--ntsc", command)
        self.assertNotIn("--pal", command)
        self.assertEqual(command[command.index("--patches") + 1], str(patches))
        self.assertEqual(env["PS2_EE_LIVE_REPEATED_INTERPRET"], "0")
        # the second pass runs threaded like play, in a fresh guest folder, and both passes' libraries are kept
        self.assertEqual(env["PS2_THREADS"], "0")
        self.assertNotIn("PS2_THREADS", threaded)
        self.assertNotEqual(command[command.index("--game-dir") + 1], replay[replay.index("--game-dir") + 1])
        listed = (self.root / ".easy-setup-monte-carlo-v2-2.00").read_text(encoding="ascii").split()
        self.assertIn(f"ee/0123abcd-1{stage.LIBRARY_SUFFIX}", listed)
        self.assertIn(f"ee/0123abcd-2{stage.LIBRARY_SUFFIX}", listed)
        self.assertIn(f"ee/0123abcd-3{stage.LIBRARY_SUFFIX}", listed)

    def test_seed_copies_only_listed_cache_files(self):
        source, work = self.root / "pal", self.root / "work"
        (source / "ee").mkdir(parents=True)
        (source / "vu").mkdir()
        work.mkdir()
        suffix = stage.LIBRARY_SUFFIX
        (source / "ee" / f"0123abcd-1{suffix}").write_bytes(b"ee")
        (source / "ee" / "0123abcd-whole-00100000_0.mark").write_bytes(b"")
        (source / "vu" / f"89abcdef-2{suffix}").write_bytes(b"vu")
        (source / "ee" / f"0123abcd-stray{suffix}").write_bytes(b"not listed")
        self.assertEqual(stage.seed(work, source, "2.00"), 0)  # no finished marker: nothing to start from
        (source / ".easy-setup-monte-carlo-v2-2.00").write_text(
            f"ee/0123abcd-1{suffix}\nee/0123abcd-whole-00100000_0.mark\nvu/89abcdef-2{suffix}\n../outside\n", encoding="ascii")
        self.assertEqual(stage.seed(work, source, "2.00"), 3)
        self.assertEqual((work / "ee" / f"0123abcd-1{suffix}").read_bytes(), b"ee")
        self.assertTrue((work / "ee" / "0123abcd-whole-00100000_0.mark").is_file())
        self.assertEqual((work / "vu" / f"89abcdef-2{suffix}").read_bytes(), b"vu")
        self.assertFalse((work / "ee" / f"0123abcd-stray{suffix}").exists())
        self.assertEqual(stage.seed(work, None, "2.00"), 0)

    @unittest.skipUnless(os.name == "nt", "Windows cache preparation")
    def test_no_raster_only_for_automatic_private_warmup(self):
        for api in ("", "dx12", "vulkan"):
            with self.subTest(api=api), patch.dict(os.environ, PS2_GPU_BACKEND=api):
                self.args.cache = self.root / ("cache-" + (api or "default"))
                with patch.object(stage, "run_bounded", side_effect=self.simulate) as run:
                    stage.warm(self.args)
                command, work, env, *_ = run.call_args.args
                self.assertNotIn("--window", command)
                self.assertNotIn("--frames-dir", command)
                self.assertGreaterEqual(int(command[command.index("--frames") + 1]), 20000)
                if api:
                    self.assertEqual(env["PS2_GPU_BACKEND"], api)
                    self.assertNotIn("PS2_GS", env)
                    self.assertNotIn("PS2_WRC_CACHE_ONLY", env)
                else:
                    self.assertEqual(env["PS2_GS"], "software")
                    self.assertEqual(env["PS2_WRC_CACHE_ONLY"], "1")
                self.assertNotIn("PS2_WRC_CACHE_ONLY", os.environ)

    def test_interrupted_repair_preserves_manual_driver_and_clears_marker(self):
        with patch.object(stage, "run_bounded", side_effect=self.simulate):
            stage.warm(self.args)
        cache = self.args.cache
        marker, = cache.glob(".easy-setup-*")
        next((cache / "vu").glob("*")).write_bytes(b"")
        with patch.dict(os.environ, PS2_GPU_BACKEND="vulkan"):
            with patch.object(stage, "run_bounded", side_effect=OSError("test failure")) as run:
                with self.assertRaises(OSError):
                    stage.warm(self.args)
                self.assertEqual(run.call_args.args[2]["PS2_GPU_BACKEND"], "vulkan")
        self.assertFalse(marker.exists())
        with patch.object(stage, "run_bounded", side_effect=self.simulate) as run:
            stage.warm(self.args)
            stage.warm(self.args)
            self.assertEqual(run.call_count, len(stage.RALLIES))
        self.assertTrue(marker.exists())

    def test_each_rally_starts_from_a_fresh_guest_and_blank_card(self):
        cards, guests, rights = [], [], []

        def simulate(command, work, env, log, progress):
            card = Path(command[command.index("--memcard") + 1])
            self.assertFalse(card.exists())
            card.write_bytes(b"used")
            cards.append(card)
            guests.append(command[command.index("--game-dir") + 1])
            rights.append(sum(press.endswith(":right:12") for press in command))
            self.simulate(command, work, env, log, progress) if len(cards) == 1 else None

        with patch.object(stage, "run_bounded", side_effect=simulate):
            stage.warm(self.args)
        self.assertEqual(len(set(cards)), len(stage.RALLIES))
        self.assertEqual(len(set(guests)), len(stage.RALLIES))
        # Each rally is one more press to the right on the rally screen.
        self.assertEqual([count - rights[0] for count in rights], list(stage.RALLIES))

    def test_a_run_that_never_reaches_a_stage_is_not_a_prepared_cache(self):
        def menus_only(command, work, env, log, progress):
            self.simulate(command, work, env, log, progress)
            log.write_text("[iop-tty] Init Level\nstopped after 20000 frames\n")

        with patch.object(stage, "run_bounded", side_effect=menus_only):
            with self.assertRaisesRegex(OSError, "reach a stage"):
                stage.warm(self.args)
        self.assertFalse(list(self.root.glob(".easy-setup-*")))

    def test_a_later_rally_that_fails_keeps_the_first(self):
        calls = []

        def second_fails(command, work, env, log, progress):
            calls.append(command)
            if len(calls) == 2:
                raise subprocess.CalledProcessError(1, "runner")
            if len(calls) == 1:
                self.simulate(command, work, env, log, progress)
            else:
                log.write_text(stage.STAGE_PROOF)

        with patch.object(stage, "run_bounded", side_effect=second_fails), \
                contextlib.redirect_stderr(io.StringIO()) as errors:
            stage.warm(self.args)
        self.assertEqual(len(calls), len(stage.RALLIES))
        self.assertIn("rally 2", errors.getvalue())
        self.assertTrue(list(self.root.glob(".easy-setup-*")))

    def test_first_module_build_counts_as_progress_before_linking(self):
        src = self.root / "ee/work-1234/src"
        src.mkdir(parents=True)
        (src / "unit.o.tmp").touch()
        self.assertEqual(stage.build_counts(self.root), (0, 0))
        (src / "unit.o").touch()
        self.assertEqual(stage.build_counts(self.root), (0, 1))
        (src / "unit2.obj").touch()
        (self.root / "ee/12345678-unit.dll").touch()
        self.assertEqual(stage.build_counts(self.root), (1, 2))

    def test_progress_distinguishes_worker_drain_and_shutdown(self):
        stopped = b"[ee] stopped after 20000 frames, frame limit reached"
        self.assertEqual(stage.setup_phase(b"[iop-tty] Init Level"), "Preparing Monte Carlo caches")
        self.assertEqual(stage.setup_phase(stopped), "Finishing the last VU batch")
        finished = stopped + b"\n[vu-live] final compiler batch finished in 121 ms"
        self.assertEqual(stage.setup_phase(finished), "Closing the setup runner")

    def test_slow_drain_replays_once_with_private_cache(self):
        def slow(command, work, env, log, progress):
            if "rally-" in command[command.index("--game-dir") + 1]:
                log.write_text(stage.STAGE_PROOF)
                return
            if (work / "retry").is_dir():
                self.assertEqual(command[command.index("--game-dir") + 1], str(work / "retry"))
                self.assertTrue(list((work / "vu").glob("12345678-unit.*")))
                self.assertFalse(list(self.root.glob(".easy-setup-*")))
                log.write_text("[iop-tty] Init Level\n" + stage.STAGE_PROOF + "\nstopped after 20000 frames\n")
                return
            self.simulate(command, work, env, log, progress)
            raise subprocess.TimeoutExpired("runner", 1202)

        with patch.object(stage, "run_bounded", side_effect=slow) as run:
            stage.warm(self.args)
            self.assertEqual(run.call_count, 1 + len(stage.RALLIES))
        self.assertTrue(list(self.root.glob(".easy-setup-*")))

    def test_failed_retry_keeps_cache_unpublished(self):
        def stuck(command, work, env, log, progress):
            if not (work / "retry").exists():
                self.simulate(command, work, env, log, progress)
            raise subprocess.TimeoutExpired("runner", 1202)

        with patch.object(stage, "run_bounded", side_effect=stuck) as run:
            with self.assertRaises(subprocess.TimeoutExpired):
                stage.warm(self.args)
            self.assertEqual(run.call_count, 2)
        self.assertFalse(list(self.root.glob(".easy-setup-*")))

    @unittest.skipUnless(os.name == "nt", "Windows graphics driver recovery")
    def test_driver_fault_uses_fresh_cache_on_vulkan(self):
        self._check_driver_retry("[gpu] NVIDIA on Direct3D 12\n[crash] at: nvwgf2umx.dll+0x80EC56\n")

    @unittest.skipUnless(os.name == "nt", "Windows graphics driver recovery")
    def test_nvidia_fault_before_adapter_log(self):
        self._check_driver_retry("[crash] at: nvwgf2umx.dll+0x80EC56\n[crash] game: not started yet\n")

    def test_no_retry_for_explicit_api_or_unrelated_failure(self):
        early = "[crash] at: nvwgf2umx.dll+0x80EC56\n[crash] game: not started yet\n"

        def fail(command, work, env, log, progress):
            log.write_text(message)
            raise subprocess.CalledProcessError(1, "runner")

        for api, message in (("dx12", early), ("vulkan", early), ("", "[gpu] NVIDIA on Vulkan\n" + early),
                             ("", early.replace("nvwgf2umx", "other")), ("", early.splitlines()[0])):
            with self.subTest(api=api, message=message), patch.dict(os.environ, PS2_GPU_BACKEND=api):
                with patch.object(stage, "run_bounded", side_effect=fail) as run:
                    with self.assertRaises(subprocess.CalledProcessError):
                        stage.warm(self.args)
                    self.assertEqual(run.call_count, 1)
                    self.assertFalse((self.root / ".prefer-vulkan").exists())

    def _check_driver_retry(self, failure):
        def driver(command, work, env, log, progress):
            if work.name == "retry":
                self.assertEqual(env["PS2_GPU_BACKEND"], "vulkan")
                self.assertNotIn("PS2_WRC_CACHE_ONLY", env)
                self.assertNotIn("PS2_GS", env)
                self.assertEqual(env["PS2_EE_LIVE"], str(work / "ee"))
                self.assertEqual(env["PS2_VU_LIVE"], str(work / "vu"))
                self.simulate(command, work, env, log, progress)
                log.write_text("[gpu] adapter on Vulkan\n" + log.read_text())
                return
            (work / "ee").mkdir()
            (work / "ee/87654321-failed.dll").write_bytes(b"partial")
            log.write_text(failure)
            raise subprocess.CalledProcessError(1, "runner")

        with patch.dict(os.environ, PS2_GPU_BACKEND=""), patch.object(stage, "run_bounded", side_effect=driver) as run:
            stage.warm(self.args)
            self.assertEqual(run.call_count, 1 + len(stage.RALLIES))
        self.assertFalse((self.root / "ee/87654321-failed.dll").exists())
        self.assertTrue(list(self.root.glob(".easy-setup-*")))

        self.assertTrue((self.root / ".prefer-vulkan").exists())

    def test_warm_and_repair_incomplete_cache(self):
        with patch.object(stage, "run_bounded", side_effect=self.simulate) as run:
            stage.warm(self.args)
            stage.warm(self.args)
            self.assertEqual(run.call_count, len(stage.RALLIES))
            library = next((self.root / "ee").glob("*-unit.*"))
            library.write_bytes(b"")
            stage.warm(self.args)
            self.assertEqual(library.read_bytes(), b"exe")
            self.assertEqual(run.call_count, 2 * len(stage.RALLIES))

    def test_locked_source_and_stale_target_of_equal_size(self):
        source, target = self.root / "a.dll", self.root / "b.dll"
        source.write_bytes(b"new")
        target.write_bytes(b"old")
        replace = Path.replace
        attempts = []
        def busy(path, destination):
            self.assertNotEqual(path, source)
            self.assertEqual(target.read_bytes(), b"old")
            attempts.append(path)
            if len(attempts) < 3:
                raise PermissionError("busy")
            return replace(path, destination)
        with patch.object(stage.time, "sleep"), patch.object(Path, "replace", busy):
            stage.publish(source, target)
        self.assertEqual(len(attempts), 3)
        self.assertEqual(source.read_bytes(), target.read_bytes())
        self.assertFalse(list(self.root.glob("*.part")))

    def test_failed_publish_preserves_previous_dll(self):
        source, target = self.root / "a.dll", self.root / "b.dll"
        source.write_bytes(b"next")
        target.write_bytes(b"old")
        with patch.object(stage.time, "sleep"), patch.object(Path, "replace", side_effect=PermissionError()):
            with self.assertRaises(PermissionError):
                stage.publish(source, target)
        self.assertEqual(target.read_bytes(), b"old")
        self.assertFalse(list(self.root.glob("*.part")))

    def test_cleanup_does_not_hide_primary_error(self):
        with patch.object(stage.time, "sleep"), patch.object(stage.shutil, "rmtree", side_effect=PermissionError()), \
                contextlib.redirect_stderr(io.StringIO()), \
                patch.object(stage, "run_bounded", side_effect=subprocess.TimeoutExpired("runner", 240)):
            with self.assertRaises(subprocess.TimeoutExpired):
                stage.warm(self.args)
        self.assertFalse(list(self.root.glob(".easy-setup-*")))


if __name__ == "__main__":
    unittest.main()
