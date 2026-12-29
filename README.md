# WRC: Rally Evolved Recomp

## Wide race camera

Choose **Picture format → Wide race camera (fit window)** in RecompLauncher or run the EXE with `--wide-camera --fullscreen`. For a window try `--wide-camera --window-size 1680x720`. Run setup again before using `--direct`.

This option expands the horizontal field of view to fit the window up to 32:9. The original vertical framing is preserved. The HUD stays near the center. Render scale and frame timing are independent. The default 4:3 mode and the old `--widescreen` request are still available.

I compared a race camera at 21:9 with the same scene at 4:3 on Windows. Menus, replays, other cameras and other disc editions may differ. Objects near the edges can appear late if the game culls them. Use 4:3 to restore the original framing.

## Window presentation

If the first few frames stall on Windows, try **Window presentation → SDL compatibility** in RecompLauncher or launch with `--presentation sdl`. The GPU still renders the game. SDL handles the final window copy, which can add overhead. Compare the same section at 1× first. Choose **Standard** or `--presentation standard` to return to direct presentation.

Use `--vsync auto` for the default, `--vsync on` to request synchronization or `--vsync off` to request immediate output. The display driver may override the request. This setting preserves the original game speed.

## Other changes in v0.2.10

The runner now writes a snapshot of the memory card in the background after 50 quiet frames. Normal exit waits for pending saves. Existing card files and backups keep their format. Set `PS2_CARD_TIMING=1` to log validation, backup and replacement times.

Open **F1 → Reset picture filters** and confirm the reset to restore the default picture look and text filter. The picture look changes immediately. The text filter takes effect on restart. Launch overrides, resolution, fullscreen mode and controller bindings stay in place.

If loud sounds crackle, try **F1 → Mix headroom**. Start with 3 dB and raise it to 6, 9 or 12 dB if needed. Higher values make the whole mix quieter so peaks have more room before clipping. The change takes effect on resume and is saved as `mix_headroom_db` in `keys.ini`. Choose 0 dB for original volume. This setting cannot restore distortion in the original recording or prevent stalls.

## Changes in v0.2.9

**Wheel and pedals** is input only. For motor output choose **Wheel + force feedback (1%, F7 to arm)** and restart. In a stage, center the wheel, release both pedals and press F7 in the focused window. The title now distinguishes blocked arming, driver errors, no recent game effect, zero force and an active force request. See the [wheel guide](docs/wheel.md) before enabling the motor.

The audio player can slow down sooner when a frame blocks sound production. It shortens the search for matching audio samples when the buffer is nearly empty and reduces the extra latency after a stall. This helps with brief interruptions. A long graphics or disk stall can still cause silence.

Setup drives SS1 of Monte Carlo, Sweden, Mexico and New Zealand unseen, with a blank temporary memory card, so that most racing code is compiled before you play (10 to 30 minutes, once).

Automatic Easy Setup on Windows can prepare the Monte Carlo code caches without drawing the hidden run. It still runs the stage, checks the generated libraries and waits for a successful exit before publishing them. An explicit graphics API or a previous Vulkan recovery keeps the rendered setup path. The change only applies to the private setup run. Normal races still render every requested frame.

## Changes in v0.2.8

Auto Scale can switch from 2x to 1x during play. After Easy Setup prepares Monte Carlo for SCES-53247, the runner reuses matching EE code and interprets missing entries to avoid lengthy compilation stops. On Windows, automatic setup can retry on Vulkan after an early NVIDIA driver fault.

## Changes in v0.2.7

Setup checks the cached libraries again after a failed repair, including empty files. A manual graphics backend choice also applies to the preparation run. Windows setup uses RemoteSigned and respects system policy. After a successful Vulkan retry for a Direct3D driver fault, Windows remembers Vulkan for that disc profile. An explicit `PS2_GPU_BACKEND` still takes priority. Motor output remains off by default. Virtual input and command tracing do not verify physical feedback.

This project builds a native runner for the PlayStation 2 game WRC: Rally Evolved from the user's own DVD image. It uses a pinned [ps2-native-recomp snapshot](https://github.com/exoteric33/ps2-native-recomp/tree/157e1781de61c1b338986a8f6350024838c048f1) to translate the boot ELF into C++ and provide the PS2 runtime.

Both tested European revisions finished Monte Carlo SS1 on Windows 11. After a full restart, both profiles retained the distance and points awarded for the finish. See the [verification record](docs/windows-probe.md) for the stage times, high-score coverage and remaining audio work.

## Steering wheel and pedals

Choose **Wheel and pedals** under Controller layout or launch with
`--controller-layout wheel`. Press **F6** in windowed mode and follow the title bar.
On Windows, double-click the EXE to choose the game mode, picture, resolution, texture filtering, distant textures, screen scaling, display and controls without typing commands. The choices are remembered in `WrcRecompData/launcher.ini`. MetalFX is macOS only.
For optional force feedback, first test **USB trace** with the motor off.
The 1% setting requires a separate F7 press. Hardware feedback is still
awaiting physical verification. See the [calibration guide](docs/wheel.md) for separate USB pedals, shared axes and testing.

## Windows release

Download `WrcRecomp-Windows-x64.exe` from [GitHub Releases](https://github.com/PipeKnight/wrc-rally-evolved/releases) and run it from a writable directory. Paste the path to your retail PS2 DVD ISO or select it with Browse, then choose a controller layout. On first setup, the launcher downloads a portable compiler toolchain and builds a runner on your machine. Allow at least 5 GB of free space for the toolchain and caches in addition to the ISO. Initial translation can pause during the first boot or when entering a stage. Subsequent runs reuse cached translations when possible.

`WrcRecompData` next to the executable stores the memory card, logs and cache. Keep that folder when updating the launcher. Use `--data-dir` to select a different location. The Easy Setup ZIP contains the same executable and its `recomplauncher.json` profile.

Release packages are built on GitHub Actions without an executable packer. Use the accompanying `SHA256SUMS` to verify the downloads. Direct launch of an already prepared disc starts the native runner without PowerShell. First-time setup still uses PowerShell to provision the pinned toolchain and build the runner locally. RecompLauncher handles package updates when it manages the installation.

```powershell
.\WrcRecomp-Windows-x64.exe --disc 'C:\Discs\WRC Rally Evolved.iso' --window-size 3840x2160 --render-scale 1 --widescreen
.\WrcRecomp-Windows-x64.exe --window-size 3440x1440 --render-scale 4
```

`--window-size` changes the output window. `--render-scale` controls the internal render scale from 1 to 4. The window preserves the 4:3 presentation by default or requests 16:9 with `--widescreen`. An ultrawide window adds side bars and retains that picture aspect. Use `--fullscreen` for desktop fullscreen or `--help` to list options.

For 4K output with a lighter graphics load, set **Display mode** to **4K window** and **Internal resolution** to **Native PS2 (1x)** in RecompLauncher. The equivalent standalone arguments are `--window-size 3840x2160 --render-scale 1`. Increasing the internal scale to 4x processes up to 16 times as many pixels in scaled draw targets.

For a smaller output on integrated graphics, choose **640x480 window** and **Native PS2 (1x)**, or launch with `--window-size 640x480 --render-scale 1`. This keeps the native PS2 render scale and reduces the number of pixels presented to the desktop.

When you explicitly select 3x or 4x on Windows, the launcher uses rendering helpers to build tile lists and submit GPU work on separate threads. For troubleshooting, set `PS2_TILE_THREAD=0` or `PS2_GPU_SUBMIT_THREAD=0` to disable the corresponding helper. The Linux backend already enables both by default. If engine audio breaks up during slow sections, compare 1x and 2x at the same output resolution. The log records how much audio was stretched and whether the output queue ran dry.

For the Intel integrated graphics path tested on Windows, use Vulkan, native PS2 rendering and a 640×480 output window. On hybrid systems `PS2_GPU_LOW_POWER=1` requests the integrated adapter. Check the `[gpu]` line in the runner log to see which adapter was selected. The native-scale triangle optimization uses the same depth and blending rules as the general renderer.

```powershell
$env:PS2_GPU_BACKEND = 'vulkan'
$env:PS2_GPU_LOW_POWER = '1'
$env:PS2_TILE_THREAD = '1'
$env:PS2_GPU_SUBMIT_THREAD = '1'
.\WrcRecomp-Windows-x64.exe --render-scale 1 --window-size 640x480
```

## Linux x64

The AppImage and tarball contain the same launcher and profile. Run the AppImage from a writable directory or extract the tarball and run `AppRun`. Both accept the same disc, display and portable data arguments as on Windows.

```bash
chmod +x WrcRecomp-v0.2.6-Linux-x64.AppImage
./WrcRecomp-v0.2.6-Linux-x64.AppImage --disc '/path/to/WRC Rally Evolved.iso'
./AppRun --disc '/path/to/WRC Rally Evolved.iso' --data-dir '/path/to/WrcRecompData'
```

Linux setup uses a network connection to download pinned tools into the data folder. It needs a regular x86-64 environment with Bash, Python 3, curl, unzip and flock. When a compatible host compiler and SDL2 development libraries are configured, Linux can build with those instead. The launcher remembers the last disc after successful setup. `zenity` is optional for the standalone file picker. In a FUSE-free environment, extract the tarball or run the AppImage with `APPIMAGE_EXTRACT_AND_RUN=1`.

For a first performance check on a laptop, start at 1080p output and native PS2 internal resolution (`--window-size 1920x1080 --render-scale 1`). On a Linux laptop configured for NVIDIA PRIME Render Offload, set `__NV_PRIME_RENDER_OFFLOAD=1` and `__VK_LAYER_NV_optimus=NVIDIA_only` in the launch environment to select the NVIDIA Vulkan adapter. The runner log in the data folder's `logs` directory prints the adapter actually selected on its `[gpu]` line. The `[audio]` lines identify the audio backend and report stretching and underruns. To compare the two adapters, run the same stage with and without PRIME offload and check these lines.

## macOS

`WrcRecomp-v<version>-macOS.zip` contains `WrcRecomp.app` and its `recomplauncher.json` profile. The launcher builds the runner on your Mac like the Windows and Linux versions. It draws through Metal using the pinned backend's wgpu-native renderer.

Install the Xcode Command Line Tools and the Homebrew build packages once:

```bash
xcode-select --install
brew install bash cmake ninja sdl2
```

The app is not signed or notarized. After unzipping, Control-click `WrcRecomp.app` and choose **Open**. On macOS 15, if that offers no **Open** button, use **System Settings → Privacy & Security → Open Anyway**. Opened from Finder, the app shows setup progress in Terminal, asks for the ISO the first time and remembers it after a successful setup. From a terminal, the app's launcher accepts the same arguments as on Linux:

```bash
WrcRecomp.app/Contents/MacOS/WrcRecomp --prepare --disc '/path/to/WRC Rally Evolved.iso'
WrcRecomp.app/Contents/MacOS/WrcRecomp --disc '/path/to/WRC Rally Evolved.iso' --window-size 1920x1080 --render-scale 1
```

`WrcRecompData` is created next to the app when that folder is writable. For an app in `/Applications`, or one that macOS runs from its quarantine location, data goes to `~/Library/Application Support/WrcRecomp/WrcRecompData`. Use `--data-dir` to choose another location.

### 60 Hz with the game's own NTSC mode (experimental)

The PAL disc has no 60 Hz option, and forcing 60 Hz console timing alone (`--refresh-rate 60`) makes the whole game run 20% fast, because it advances 1/50 s per frame. The PAL program still contains NTSC code that runs at 60 Hz with a 1/60 s step. A PCSX2 patch file for SCES-53247 (program CRC `CBBC2E7F`) with an `[NTSC]` section can switch it on. The patch is by [igorciz777](https://github.com/igorciz777). The Windows EXE includes their whole patch file (`ntsc/`): choose NTSC in the settings window or pass `--ntsc`. The window also offers their other options, which `--mods motion-blur,draw-distance,crowd,ffb,debug-menu` and `--aspect 16:10|21:9|32:9` set from the command line (experimental, not yet tried on a Windows PC). It is their work and is not covered by this repository's MIT license. On macOS, supply your own copy of the file.

```bash
WrcRecomp.app/Contents/MacOS/WrcRecomp --prepare --disc '/path/to/WRC Rally Evolved.iso' --ntsc-pnach '/path/to/SCES-53247_CBBC2E7F.pnach'
WrcRecomp.app/Contents/MacOS/WrcRecomp --disc '/path/to/WRC Rally Evolved.iso' --ntsc-pnach '/path/to/SCES-53247_CBBC2E7F.pnach'
```

On Windows (not yet tried on a Windows PC), run the EXE once with `--prepare --disc ... --ntsc`, then start with `--disc ... --ntsc`. `--ntsc-pnach` uses your own patch file instead.

The launcher converts the file's `[NTSC]` section with `Pnach-Runtime.py`, including PCSX2's conditional `D` lines, which the runtime now evaluates every frame (`ps2-native-recomp-z-wrc-pnach-guards.patch`). Without those conditions the game writes the change into its code before unpacking it and stalls. The patched functions differ from the PAL ones, so the NTSC mode keeps its own Easy Setup cache and starts from a copy of the PAL memory card (`wrc-sces-53247-ntsc.ps2`). `--prepare` with the file prepares the PAL cache first, then starts the NTSC cache from a copy of it, so only the changed functions are translated again. From an empty cache the run re-translated the whole code window at each stage-load miss and stalled. Run `--prepare` with the same file before playing; without the prepared cache, the first stage load can take several minutes. Some code runs only in NTSC mode (for example 0x0043EB80 in a stage), and the PAL translation does not cover it. Interpreted, it made the stage crawl, so this mode compiles new code while the game waits (`PS2_EE_INTERACTIVE=0`, `PS2_EE_LIVE_REPEATED_INTERPRET=0`). Easy Setup prepares Monte Carlo SS1 in two passes: the second runs with the threading of play, because the code window at the stage start differs with load timing. The window still varies a little between runs, so the first stage start can wait once (30 to 50 seconds in tests); after one play the scripted route compiled nothing in two further runs. A rally it did not prepare pauses on its loading screen the first time, typically 15 to 30 seconds per new piece of code, and is cached afterwards.

The section's height lines change the NTSC frame buffer from 512x420 to 512x512. They land after the game has unpacked its code, when the PAL translation of that function is already running. The runtime therefore re-checks translated code whenever a patch line changes memory, as it does after the game's own `FlushCache` (`ps2-native-recomp-z-wrc-pnach-recheck.patch`). The HUD then sits at the bottom of a 512-line picture, of which an NTSC TV shows 424 lines. In this mode the launcher sets `PS2_FULL_DISPLAY=1` (`ps2-native-recomp-z-wrc-z-full-display.patch`), so the whole rev counter is visible. Set `PS2_FULL_DISPLAY=0` to get the TV crop.

Measured on Apple Silicon at 1x: from the Monte Carlo SS1 start, the stage clock advanced 10.17 s over 600 frames (10.0 s at 60 Hz), against about 12 s without the patch. The scripted NTSC run reached the stage at frame 15000 in 3 minutes 15 seconds from a PAL-seeded cache. A full stage, audio, force feedback and save reload in this mode have not been checked yet.

### Texture filtering

`--texture-filter aniso4`, `aniso8` or `aniso16` (default `console`) adds anisotropic filtering to the 3D scene (`ps2-native-recomp-z-wrc-z-texture-filter.patch`). It takes up to that many reads along surfaces seen at a slant, which sharpens the road ahead. The game already asks for bilinear filtering on almost every 3D texture (71067 of 71249 textured shapes in a Monte Carlo frame), so plain forced bilinear changes nothing and is not offered. Sprites, the HUD, pictures the GS drew itself, the car shadow and additive shapes (headlights, lamps, glows) keep the game's own filter: under the extra reads the small bright textures of lights showed a dither-like speckle. The game is not interlaced on screen: it sets field mode (SMODE2 0x1) and draws full 512-line frames, which the runtime shows whole every refresh, and the GPU renderer applies no PS2 dither. `ps2-native-recomp-z-wrc-zz-aniso-speed.patch` makes the filter cheaper: where the texture is shrunk both ways it takes twice as many point reads instead of bilinear ones, and it works out the footprint from values it already holds. Over 40 s of Monte Carlo SS1 at 1x with the wide camera the frame took 8.8 ms without the filter, 10.6 ms at 2x, 11.1 ms at 4x and 11.5 ms at 8x; a fullscreen run at 8x showed 2397 new pictures in 2400 refreshes.

### 60 fps on a Mac screen

Measured on an M2 Max (3456x2234 display) from a Monte Carlo SS1 snapshot while driving, with the game's NTSC mode: at internal 1x a threaded run needs 8.9 ms per frame, and a fullscreen window run with the wide camera, VSync and the sharp look showed 1797 new pictures in 1800 refreshes with no audio stretching. Higher internal scales are limited by the GPU painter (about 24 ms per frame at 2x and 45 ms at 3x), so for full screen use 1x and let the picture look scale it: `--picture-look sharp_edges` (bicubic with light sharpening and smoothed edges; F2 cycles the looks) and `--vsync on`. `ps2-native-recomp-z-wrc-z-perf-decode-share.patch` replaces a quadratic search in the drawing thread's texture-decode planning (frames identical, about 2.4 ms less per frame on a single thread).

### FSR 1 and MetalFX looks (experimental)

`--picture-look fsr1` (AMD FidelityFX Super Resolution 1; plain wgpu, so meant for every platform, but run on macOS only so far) and `--picture-look metalfx` (Apple's MetalFX spatial scaler, macOS 13 or newer)
are two more ways to enlarge the picture to the window (`ps2-native-recomp-z-wrc-zz-window-upscalers.patch`). F2 cycles through them too. They are off by
default: `sharp_edges` stays the default look. Where a scaler cannot run, MetalFX falls back to FSR 1 and both fall back to `sharp_edges` (also when the
picture is as large as the window, for example at 4x); the log line `[video] upscaler for look` names what runs. The HUD is part of the game's picture and is
enlarged with it. The WGSL port of FSR 1 carries AMD's MIT license in `upscale.wgsl`.

Measured on an M2 Max at 1x (512 lines), GPU time per picture:

| Picture in the window | sharp_edges | FSR 1 | MetalFX |
|---|---|---|---|
| 1728x991 (Monte Carlo SS1) | 0.78 ms | 0.31 ms | 0.22 ms |
| 1321x991 (Sweden SS1) | 0.55 ms | 0.25 ms | 0.18 ms |
| 2642x1982, Retina (Sweden SS1) | 1.96 ms | 0.87 ms | 0.60 ms |

All three kept full speed over 480 refreshes of a heavy Sweden stretch. Against the same frames drawn at 4x, neither scaler was clearly closer than
`sharp_edges` (Sweden: PSNR 32.6 / 32.2 / 32.2 dB, SSIM 0.912 / 0.918 / 0.918; Mexico: 31.7 / 31.0 / 31.0 dB, 0.931 / 0.928 / 0.929). Both look crisper: thin lines
such as the roof antenna hold together better, and gravel shows more grain. `PS2_LOOK_BENCH=<folder>` with `PS2_GPU_PROFILE` repeats the timing and writes the pictures.

The bundled wgpu-native declares a function for its Metal queue but returns null, so the runner notes the queue while wgpu creates it (`metalfx.mm`).
Recheck this when updating wgpu-native.

### Heavy stages (Sweden)

Measured again on a charged M2 Max with nothing else running, the heavy Sweden stretch (fullscreen, wide camera, 1x) held full speed with the filter off (19.78 s of game time in 19.69 s) and at 2x (19.73 s); 4x reached 98 % and 8x 96 %. Use 2x there. The numbers below were taken with a second, paused copy of the game running and understate the speed. Later in Sweden SS1 the GPU needs more than a 60 Hz frame at 1x (profile in a fullscreen window: raster 15.3 ms, texture uploads 4.9 ms,
present 3.5 ms). The launcher therefore draws the window at the screen's points rather than its Retina pixels (`PS2_HIDPI=0`,
`ps2-native-recomp-z-wrc-zz-hidpi-switch.patch`): the picture has 512 lines either way, and the present step drops to 1.6 ms. On an M2 Max the
heavy stretch went from 86 % to 95 % of full speed (98 % with the crisp look); it does not yet hold 60 there. Tried without a gain: a larger
texture-decode cache, decoding more textures, loading each tile's shapes into workgroup memory, a cheaper anisotropy footprint
(the filter itself is now cheaper, see Texture filtering). `PS2_HIDPI=1` restores full Retina resolution.

### Generated mipmaps

WRC uploads no mipmaps, so a distant gravel or snow texture shrinks to one texel out of many per pixel and crawls in motion like a dither pattern
(the frames are progressive: no interlace or dither pattern shows between even and odd lines). `--mipmaps on` (`PS2_GENMIP=1`,
`ps2-native-recomp-z-wrc-zz-mipmaps.patch`) builds a chain of smaller copies for every texture in the decode cache and has 3D triangles read the
nearest level for their footprint; `--mipmaps trilinear` (`PS2_GENMIP=2`) blends two levels. On an M2 Max at 1x with the 2x filter, fullscreen:
the heavy Sweden stretch kept full speed with `on` (19.78 s of game time in 19.69 s) and Monte Carlo SS1 too (20.00 s in 19.90 s); `trilinear`
cost about 3 ms of GPU time a frame there (86 % speed). Textures with clamp regions, the game's own mip levels and pictures the GS drew keep
the old filter. The decode cache grew from 32 to 64 MB for the larger blocks.

`ps2-native-recomp-z-wrc-zz-hw-card.patch` is the experimental hardware renderer work (off unless `PS2_GPU_HW=1`): 32-bit depth below 2^24,
the internal scales above 1, WRC's shadow blend at 1x, wide routing. At 2x it reached about 82 % of full speed in Sweden (66 % with the
painter); close-up 32-bit depth stays on the painter because float depth cannot hold it (a two-part mapping striped the road).

### WRC Launcher

`WRC Launcher.app` sits next to `WrcRecomp.app`: one window with every option as a group of radio buttons (game mode with a Choose button for your patch file, picture format, internal resolution, texture filtering, distant textures, scaling to the screen and display), then Play. It is a small SwiftUI app (`scripts/WrcLauncher.swift`, built for Apple silicon and Intel, macOS 13 and up). It starts `WrcRecomp` in Terminal with the matching arguments and always asks for VSync; `WRC Launcher.app/Contents/MacOS/WRC Launcher --print-command` shows that command. Settings are stored with `defaults` in `io.github.pipeknight.wrc-launcher`; set `datadir` there to use an existing data folder.

Status: the patched runtime, window, controller and wheel code build on Apple Silicon (macOS 15, Xcode clang 17). The launcher prepares the patched backend and rejects invalid discs. The backend's virtual controller test passes 61 of 62 checks. The one failure, a rumble stop request, also occurs without these patches when SDL2 is Homebrew's SDL3 compatibility layer. Gameplay, stage completion, audio and save reload have not been verified on a Mac yet. Intel Macs use the same scripts but have not been built or tested.

## Windows bring-up

Use Windows x64, PowerShell and Git. The script downloads the pinned backend and a portable toolchain into the project's ignored local directory. Extract the ISO from its archive first. The same script inspects the image, builds the native runner and starts it.

```powershell
.\scripts\Run-Windows.ps1 -Disc 'C:\Discs\WRC Rally Evolved.iso' -Mode Inspect
.\scripts\Run-Windows.ps1 -Disc 'C:\Discs\WRC Rally Evolved.iso'
```

Use `-Mode Prepare` to build without opening the game. The disc stays in its original location. By default, saves and settings go under `local/player/`. Set `-DataDirectory` to use another directory.

The runner starts with English as the emulated console language so the initial menus show their labels. Choose the game language on the game's language screen.

## Disc compatibility

The probe reads `SYSTEM.CNF`, checks that the boot executable is a PS2 ELF and checks the `WRC/DATA/DVD.BIN` and `WRC/DATA/DVD.DAT` entries. It recognizes the documented retail IDs `SCES-53247` and `SCES-53680`. It reuses a runner when the ELF matches byte for byte and creates a new cache slot for changed code. The running game always reads the selected image. No disc or executable checksum is needed.

Retail Original and Platinum discs can share `SCES-53247` while having different revision metadata. Identification of an edition and successful native gameplay are separate checks. See the [verification record](docs/windows-probe.md) and [disc list](https://wiki.pcsx2.net/index.php?title=WRC%3A_Rally_Evolved).

Keep disc images, extracted files, generated code, runners, saves, and test captures local.

## Controller layout

In RecompLauncher, choose **Controller layout → Racing triggers**, or launch with `--controller-layout racing-triggers`. The right trigger sends pressure to PS2 Cross and the left trigger sends pressure to PS2 Square. The original face buttons still work at full pressure. The game must use Cross and Square for acceleration and braking to use this preset. The classic layout maps the physical triggers to PS2 L2 and R2. With the racing layout, the keyboard can still send L2 and R2. This preset uses analog triggers on SDL-compatible controllers.

## Checking the render size

After rebuilding the Windows runner from this source, check the window title during gameplay. The GPU path shows the active multiplier and the size of the image it generates before fitting it to the window. For example, `2x 1024x896` means the game supplied a 512 by 448 picture. The title samples the renderer about once a second. A brief transition can occur between samples.

The window dimensions, the picture aspect ratio and the internal render scale are independent. Changing the output size alone cannot widen the camera view. When reporting a display issue, include the title reading, the scene and whether you used Auto. Remove personal paths before sharing logs.

## Auto Scale

Choose Auto under Internal resolution or pass `--render-scale auto` to the Windows executable or Linux AppImage. The game starts at 2x. When two consecutive one-second windows exceed the frame budget by more than 3% at the median, the renderer requests 1x once for the rest of that session. A gap above 100 ms resets the measurement. The next launch starts at 2x again. Manual scales 1 to 4 remain available. On Intel Vulkan the native program set includes the specialized raster and texture decode paths.

Auto Scale changes rendering cost. Initial EE translation and VU compilation still require Easy Setup. A saved state alone does not include that cache.

## EE compilation during play

Run Easy Setup after updating the runner. For SCES-53247 the launcher checks the Monte Carlo preparation marker for the detected disc version. Once the runner loads native EE modules, it reuses matching code and interprets uncached entries instead of waiting for another library build. The diagnostic log reports `using prepared EE code` and lists the first 16 fallback entries. VU compilation is independent. Prepared headless checks allow up to 90 seconds to finish the last VU compiler batch and report an error if it fails or times out. Windowed play keeps its existing exit behavior. On Windows, the headless runner flushes the card and log before leaving the process. Easy Setup waits for a successful exit before publishing the cache. If closing takes time, include the final compiler batch duration and the time until the setup process exits in your report.

If preparation failed or no EE modules loaded, the original compilation path remains available. To compare behavior for a bug report, set `PS2_EE_INTERACTIVE=0` for one run and include the runner log. This can cause long pauses.
