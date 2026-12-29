"""Prepare local EE and VU1 caches from the player's WRC disc."""

import argparse
import filecmp
import os
import re
import signal
import shutil
import time
from contextlib import contextmanager
import subprocess
import sys
import tempfile
from pathlib import Path

# The runtime names compiled cache libraries after the host platform (live_build.cpp).
LIBRARY_SUFFIX = ".dll" if os.name == "nt" else ".dylib" if sys.platform == "darwin" else ".so"


# The rehearsal drives a single stage in these rallies, counted in presses of "right" on the rally
# screen from Monte Carlo: Monte Carlo, Sweden, Mexico and New Zealand. They built most of the graphics
# code that eight test runs found. Code that only other stages use is still compiled during play.
RALLIES = (0, 1, 2, 3)
RALLY_STEP = 120  # frames that each press on the rally screen adds to the route
# Printed when the game loads a stage's surface sounds. A route stuck in the menus never prints it.
STAGE_PROOF = "[iop-tty] SURFACEAUDIO: Loading samples"


def route(rally):
    """The pad presses from power-on to driving SS1 of one rally, on a blank memory card, and its length.

    Frame numbers were checked screen by screen, in PAL and in NTSC.
    """
    presses = [
        # English, no autosave, a three letter name, do not save the profile.
        "1900:cross:12", "2350:right:12", "2500:cross:12", "5300:cross:12", "5450:cross:12", "5600:cross:12",
        "5750:down:12", "5900:down:12", "6050:down:12", "6200:down:12", "6350:right:12", "6550:cross:12",
        "7200:cross:12",
        # Drive, Single Stage, the unformatted card notice, one player, WRC, the first car and driver.
        "8000:cross:12", "8400:down:12", "8550:down:12", "8750:cross:12", "9400:cross:12", "10100:cross:12",
        "10800:cross:12", "11500:cross:12", "12200:cross:12",
    ]
    presses += [f"{12800 + step * RALLY_STEP}:right:12" for step in range(1, rally + 1)]
    shift = rally * RALLY_STEP
    # The rally, its first stage and "race", then hold the throttle.
    presses += [f"{frame + shift}:cross:12" for frame in (13100, 13800, 14600, 15600)]
    presses.append(f"{16200 + shift}:cross:3600")
    return presses, 20000 + shift


def fresh_guest(command, guest):
    """The same run with its own empty guest folder and blank memory card."""
    guest.mkdir(exist_ok=True)
    again = list(command)
    again[again.index("--game-dir") + 1] = str(guest)
    again[again.index("--memcard") + 1] = str(guest / "card.ps2")
    return again


def retry_busy(operation):
    """Allow Windows to release an image mapping after the runner exits."""
    for pause in (0.05, 0.1, 0.2, 0.4, 0.8, 1.6):
        try:
            return operation()
        except OSError as exc:
            if not isinstance(exc, PermissionError) and getattr(exc, "winerror", None) not in (32, 33):
                raise
            time.sleep(pause)
    return operation()


def publish(source, target):
    # A mapped DLL can be readable while a rename still fails on Windows.
    # Do not expose a half-written library to a parallel player.
    if target.is_file() and retry_busy(lambda: filecmp.cmp(source, target, shallow=False)):
        return
    with tempfile.NamedTemporaryFile(dir=target.parent, suffix=".part", delete=False) as handle:
        pending = Path(handle.name)
    try:
        retry_busy(lambda: shutil.copyfile(source, pending))
        retry_busy(lambda: pending.replace(target))
    finally:
        if pending.exists():
            retry_busy(pending.unlink)


@contextmanager
def scratch(cache):
    folder = Path(tempfile.mkdtemp(prefix="warmup-", dir=cache))
    try:
        yield str(folder)
    finally:
        # Preserve the real failure if cleanup also fails.
        try:
            retry_busy(lambda: shutil.rmtree(folder))
        except OSError as exc:
            print(f"Temporary folder cleanup deferred ({folder.name}): {exc}", file=sys.stderr)


def seed(work, source, version):
    """Copy a finished cache (the PAL one) into the work folders before an NTSC warm-up.

    The NTSC patch list changes a few words of the code window, so the runtime keeps most of the PAL
    translation and re-translates only the changed functions. From an empty cache the NTSC run
    translated the whole window again at each stage-load miss and stalled in the interpreter.
    """
    if source is None:
        return 0
    marker = source / f".easy-setup-monte-carlo-v2-{version}"
    try:
        files = marker.read_text(encoding="ascii").splitlines()
    except (OSError, UnicodeError):
        return 0
    copied = 0
    for file in files:
        if not re.fullmatch(r"(ee|vu)/[0-9a-f]{8}-[A-Za-z0-9_.-]+", file) or not (source / file).is_file():
            continue
        target = work / file
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(source / file, target)
        copied += 1
    return copied


def whole_pass(command, work, env, log, progress):
    """Translate the patched NTSC code window as a whole before the scripted route.

    With the PAL translation in the cache, every later miss reused it and translated only what was
    missing. Code only the NTSC mode reaches then missed again on each new screen: about 50 stops on
    the route and 8 to 44 s stops in menus the route never opened. A short boot with reuse off
    translates the window as a whole once the patch is in (frames 28 and 93); views of those then
    served the whole route but one miss. Optimised (not quick) builds, as they run in every race.
    """
    boot = command[:command.index("--frames") + 1] + ["400"]
    if "--patches" in command:
        boot += ["--patches", command[command.index("--patches") + 1]]
    guest = work / "boot"
    guest.mkdir(exist_ok=True)
    boot[boot.index("--game-dir") + 1] = str(guest)
    # The command's --memcard comes after --frames, so the short boot has none.
    whole = dict(env, PS2_EE_LIVE_REUSE="0", PS2_EE_LIVE_QUICK="off")
    prefix = "progress 0.90 " if progress else ""
    print(prefix + "Translating the NTSC code window as a whole", flush=True)
    try:
        run_bounded(boot, work, whole, log, progress)
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError):
        pass  # the route still translates what it needs, only with more stops


def second_pass(command, work, env, log, cache, progress):
    """Replay the NTSC route once more with the threading of play, into the same work folders.

    The window image at the stage start depends on load timing. The single-threaded pass and play
    reached it at different frames with different images, and play then compiled for about 30 s at the
    start. A second run on the threaded setting adds that library; a failure keeps the first pass.
    """
    first = cache / "easy-setup-first-pass.log"
    shutil.copyfile(log, first)
    replay = fresh_guest(command, work / "second")
    threaded = {name: value for name, value in env.items()
                if name not in ("PS2_THREADS", "PS2_EE_LIVE_BG", "PS2_EE_LIVE_QUICK")}
    prefix = "progress 0.95 " if progress else ""
    print(prefix + "Second NTSC pass with the threading of play", flush=True)
    try:
        run_bounded(replay, work, threaded, log, progress)
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError):
        shutil.copyfile(first, log)


def build_counts(work):
    # The first EE module can spend minutes compiling before any DLL exists.
    # Only count completed objects. Temporary output may appear on every retry.
    ready = objects = 0
    for kind in ("ee", "vu"):
        folder = work / kind
        ready += sum(1 for _ in folder.glob("????????-*"))
        for _, _, names in os.walk(folder):
            objects += sum(name.endswith((".o", ".obj")) for name in names)
    return ready, objects


def setup_phase(output):
    if b"[vu-live] final compiler batch finished in " in output:
        return "Closing the setup runner"
    if b"[ee] stopped after " in output:
        return "Finishing the last VU batch"
    return "Preparing Monte Carlo caches"


def run_bounded(command, work, env, log, progress=False):
    windows = os.name == "nt"
    with log.open("wb") as output, subprocess.Popen(
        command, cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=output,
        stderr=subprocess.STDOUT, start_new_session=not windows,
        creationflags=subprocess.CREATE_NO_WINDOW if windows else 0,
    ) as process:
        start = time.monotonic()
        # Bound both stalls and total runtime. A slow but productive compiler
        # can exceed eight minutes on the first run, especially while linking.
        last_change = start
        previous = None
        while True:
            try:
                status = process.wait(timeout=20)
                break
            except subprocess.TimeoutExpired:
                now = time.monotonic()
                ready, objects = build_counts(work)
                state = (os.fstat(output.fileno()).st_size, ready, objects)
                if state != previous:
                    previous, last_change = state, now
                report = log.read_bytes()
                crashed = b"[crash] the program crashed:" in report
                if not crashed and now - start < 1800 and now - last_change < 240:
                    prefix = "progress 0.90 " if progress else ""
                    detail = f", {ready} cache files, {objects} object files"
                    print(f"{prefix}{setup_phase(report)} ({int(now - start)}s{detail})", flush=True)
                    continue
                if windows:
                    try:
                        subprocess.run(
                            [str(Path(os.environ["SystemRoot"]) / "System32" / "taskkill.exe"),
                             "/PID", str(process.pid), "/T", "/F"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            creationflags=subprocess.CREATE_NO_WINDOW, check=False, timeout=15,
                        )
                    finally:
                        if process.poll() is None:
                            process.kill()
                else:
                    os.killpg(process.pid, signal.SIGKILL)
                process.wait()
                raise subprocess.TimeoutExpired(command[0], int(now-start)) from None
        if status:
            raise subprocess.CalledProcessError(status, command[0])


def warm(args):
    if args.serial != "SCES-53247" or args.version not in {"1.01", "2.00"}:
        return

    cache = args.cache
    marker = cache / f".easy-setup-monte-carlo-v2-{args.version}"
    if marker.is_file():
        try:
            files = marker.read_text(encoding="ascii").splitlines()
        except UnicodeError:
            files = []
        types = {file.partition("/")[0] for file in files}
        suffix = LIBRARY_SUFFIX
        if types == {"ee", "vu"} and all(
            any(f.startswith(kind + "/") and f.endswith(suffix) for f in files) for kind in types
        ) and all(
            re.fullmatch(r"(ee|vu)/[0-9a-f]{8}-[A-Za-z0-9_.-]+", file)
            and (cache / file).is_file()
            and (file.endswith(".mark") or (cache / file).stat().st_size > 0) for file in files
        ):
            return
        retry_busy(lambda: marker.unlink(missing_ok=True))

    if args.progress:
        print("progress 0.90 Preparing Monte Carlo code caches", flush=True)
    else:
        print("Preparing four rallies, so that play does not stop to compile. The game window will open "
              "after setup. This can take 10 to 30 minutes, once.", flush=True)
    cache.mkdir(parents=True, exist_ok=True)
    log = cache / "easy-setup-warmup.log"
    recovery = cache / ".prefer-vulkan"
    requested = os.environ.get("PS2_GPU_BACKEND")
    driver_fault = False
    with scratch(cache) as directory:
        work = Path(directory)
        env = {name: value for name, value in os.environ.items()
               if not name.upper().startswith(("PS2_", "SDL_"))}
        if requested:
            env["PS2_GPU_BACKEND"] = requested
        elif recovery.is_file():
            env["PS2_GPU_BACKEND"] = "vulkan"
        env.update(
            PS2_EE_LIVE=str(work / "ee"), PS2_VU_LIVE=str(work / "vu"),
            PS2_EE_CXX=str(args.compiler), PS2_VU_CXX=str(args.compiler),
            PS2_EE_LIVE_BG="0", PS2_EE_LIVE_QUICK="off",
            PS2_EE_LIVE_REPEATED_INTERPRET="1", PS2_VU_DEFER_XGKICK="1",
            PS2_INTERP_RANGE="00257220,00257600", PS2_VU_LIVE_DRAIN="1",
            # Threaded headless runs call _Exit before the VU setup drain.
            PS2_LANGUAGE="1", PS2_THREADS="0", TEMP=directory, TMP=directory, TMPDIR=directory,
        )

        # Only the private, headless Windows rehearsal can skip pixel shading.
        # Keep explicit API preferences and any previous recovery choice.
        if os.name == "nt" and not env.get("PS2_GPU_BACKEND"):
            env.update(PS2_GS="software", PS2_WRC_CACHE_ONLY="1")

        # Navigate with an empty profile in a disposable guest. All game data comes from the DVD.
        presses, limit = route(RALLIES[0])
        command = [str(args.runner), "--disc", str(args.disc), "--game-dir", directory,
                   "--no-record", "--pal", "--frames", str(limit), "--memcard", str(work / "card.ps2")]
        if getattr(args, "ntsc_patches", None):
            # The game's own NTSC mode, switched on by the player's patch list (Pnach-Runtime.py), runs
            # on 60 Hz timing and translates different code, so it warms a cache of its own.
            command[command.index("--pal")] = "--ntsc"
            command.extend(("--patches", str(args.ntsc_patches)))
            # Code only the NTSC mode reaches (0x0043EB80 in the stage) is not in the PAL whole-window
            # translation, so each new image of the window misses it again. Interpreting it after the
            # second miss made the stage crawl (8 frames in five minutes); translate it each time instead.
            env["PS2_EE_LIVE_REPEATED_INTERPRET"] = "0"
        base = list(command)
        for press in presses:
            command.extend(("--press", press))
        suffix = LIBRARY_SUFFIX
        seeded = seed(work, getattr(args, "seed_cache", None), args.version)
        if seeded:
            prefix = "progress 0.90 " if args.progress else ""
            print(f"{prefix}Starting from {seeded} files of the PAL cache", flush=True)
        if getattr(args, "ntsc_patches", None):
            whole_pass(command, work, env, log, args.progress)
        try:
            run_bounded(command, work, env, log, args.progress)
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as error:
            # The runner logs the frame limit before waiting for its last VU batch.
            # Replay once with the same private compiler outputs but fresh game state.
            # Never promote files on a timeout or accept a crash as a successful run.
            if not log.is_file():
                raise
            output = log.read_text(encoding="utf-8", errors="replace")
            # A Windows display driver can fault before boot and hang on exit.
            # Discard that attempt entirely. Change graphics API only for setup.
            # NVIDIA can crash before the adapter line reaches the log.
            automatic = os.name == "nt" and not env.get("PS2_GPU_BACKEND")
            early_failure = "[crash] game: not started yet" in output and "[gpu]" not in output
            driver_fault = (automatic and "[crash] at: nvwgf2umx.dll" in output
                            and ("on Direct3D 12" in output or early_failure))
            finished = ("[crash]" not in output and "[iop-tty] Init Level" in output
                        and f"stopped after {limit} frames" in output
                        and ("setup did not finish compiling" in output
                             or isinstance(error, subprocess.TimeoutExpired))
                        and all(any((work / kind).glob(f"????????-*{suffix}")) for kind in ("ee", "vu")))
            if not (driver_fault or finished):
                raise
            retry = work / "retry"
            command = fresh_guest(command, retry)
            shutil.copyfile(log, cache / "easy-setup-first-pass.log")
            prefix = "progress 0.90 " if args.progress else ""
            if driver_fault or (automatic and "on Direct3D 12" in output):
                env.pop("PS2_WRC_CACHE_ONLY", None)
                env.pop("PS2_GS", None)
                env["PS2_GPU_BACKEND"] = "vulkan"
            if driver_fault:
                work = retry
                env.update(PS2_EE_LIVE=str(work / "ee"), PS2_VU_LIVE=str(work / "vu"))
                print(prefix + "Retrying cache preparation on Vulkan", flush=True)
            else:
                print(prefix + "Verifying compiled libraries after a slow final batch", flush=True)
            run_bounded(command, work, env, log, args.progress)
        if getattr(args, "ntsc_patches", None):
            second_pass(command, work, env, log, cache, args.progress)
        libraries = {kind: sorted((work / kind).glob(f"????????-*{suffix}")) for kind in ("ee", "vu")}
        output = log.read_text(encoding="utf-8", errors="replace")
        if (not all(libraries.values())
                or any(not f.stat().st_size for batch in libraries.values() for f in batch)
                or "[iop-tty] Init Level" not in output
                or f"stopped after {limit} frames" not in output
                or STAGE_PROOF not in output):
            raise OSError("The setup run did not reach a stage and produce both code caches.")

        # The other rallies add to the same work folders. One that fails leaves the earlier ones good.
        for number, rally in enumerate(RALLIES[1:], 2):
            presses, limit = route(rally)
            again = fresh_guest(base, work / f"rally-{number}")
            again[again.index("--frames") + 1] = str(limit)
            for press in presses:
                again.extend(("--press", press))
            prefix = "progress 0.95 " if args.progress else ""
            print(f"{prefix}Preparing rally {number} of {len(RALLIES)}", flush=True)
            extra = cache / f"easy-setup-rally-{number}.log"
            try:
                run_bounded(again, work, env, extra, args.progress)
                reached = STAGE_PROOF in extra.read_text(encoding="utf-8", errors="replace")
            except (OSError, subprocess.SubprocessError):
                reached = False
            if not reached:
                print(f"Could not prepare rally {number}; play compiles it instead. See {extra.name}.", file=sys.stderr)
        libraries = {kind: sorted((work / kind).glob(f"????????-*{suffix}")) for kind in ("ee", "vu")}

        written = []
        for kind, generated in libraries.items():
            destination = cache / kind
            destination.mkdir(exist_ok=True)
            # EE whole-window markers prevent another whole-window build for the same overlay.
            if kind == "ee":
                generated += sorted((work / kind).glob("????????-whole-*.mark"))
            for file in generated:
                target = destination / file.name
                publish(file, target)
                written.append(target.relative_to(cache).as_posix())
        if driver_fault and "on Vulkan" in output:
            preference = work / recovery.name
            preference.write_text("Setup recovered on Vulkan.\n", encoding="ascii")
            retry_busy(lambda: preference.replace(recovery))
        complete = work / marker.name
        complete.write_text("\n".join(written) + "\n", encoding="ascii")
        retry_busy(lambda: complete.replace(marker))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for path in ("disc", "runner", "compiler", "cache"):
        parser.add_argument("--" + path, required=True, type=lambda value: Path(value).resolve())
    parser.add_argument("--serial", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--ntsc-patches", type=lambda value: Path(value).resolve(),
                        help="warm the cache for the game's NTSC mode with this --patches list")
    parser.add_argument("--seed-cache", type=lambda value: Path(value).resolve(),
                        help="a finished cache (the PAL one) to start the work folders from")
    try:
        warm(parser.parse_args())
    except (OSError, UnicodeError, subprocess.SubprocessError) as error:
        print(f"WRC warm-up did not finish. Live compilation remains available. {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
