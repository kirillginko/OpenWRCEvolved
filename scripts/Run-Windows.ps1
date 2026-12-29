[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Disc,
    [ValidateSet('Inspect', 'Prepare', 'Play')][string]$Mode = 'Play',
    [string]$DataDirectory,
    [string]$SetupDirectory,
    [string]$BackendArchive,
    [ValidateRange(1, 16)][int]$Jobs = 8,
    [ValidateRange(0, 100000)][int]$FrameLimit = 0,
    [ValidateSet('Standard','SDL')][string]$Presentation,
    [ValidateSet('Auto','On','Off')][string]$VSync = 'Auto',
    [ValidateSet('1', '2', '3', '4', 'auto')][string]$RenderScale,
    [ValidateSet('classic', 'racing-triggers', 'wheel')][string]$ControllerLayout,
    [ValidatePattern('^[0-9]{3,4}x[0-9]{3,4}$')][string]$WindowSize,
    [string]$NtscPnach,
    [string]$Mods,
    [string]$ModPnach,
    [int[]]$CaptureFrame,
    [string[]]$Press,
    [switch]$Direct,
    [switch]$Fullscreen,
    [switch]$Widescreen,
    [switch]$WideCamera,
    [switch]$Headless,
    [switch]$NoSave
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$local = Join-Path $root 'local'
$setup = if ($SetupDirectory) { [IO.Path]::GetFullPath($SetupDirectory) } else { Join-Path $local 'setup' }
$backendRevision = '157e1781de61c1b338986a8f6350024838c048f1'
$runnerRevision = 'gs-native32-20'
$backend = Join-Path $setup "ps2-native-recomp-$backendRevision"
$toolchain = Join-Path $setup 'portable'
$archive = if ($BackendArchive) { (Resolve-Path -LiteralPath $BackendArchive).Path } else {
    Join-Path $setup "ps2-native-recomp-$backendRevision.zip"
}
$archiveHash = '4548F2B3354BB7CD10A42E93B1769AC4D21F69A1F22037F41A8B12A3C146DC4E'
$discPath = (Resolve-Path -LiteralPath $Disc).Path
$pnachPath = if ($NtscPnach) { (Resolve-Path -LiteralPath $NtscPnach).Path }
$modPath = if ($Mods) { (Resolve-Path -LiteralPath $ModPnach).Path }
$ratio = @($Mods -split ',' | Where-Object { $_ -in '16:10', '21:9', '32:9' }) | Select-Object -First 1
if (![IO.File]::Exists($discPath) -or [IO.Path]::GetExtension($discPath) -ine '.iso') {
    throw 'Choose an extracted PS2 DVD ISO.'
}

$priorEnvironment = @{}
foreach ($entry in [Environment]::GetEnvironmentVariables('Process').GetEnumerator()) {
    $priorEnvironment[$entry.Key] = $entry.Value
}

[void][IO.Directory]::CreateDirectory($setup)
$lock = $null
$discHandle = $null
try {
    try {
        $lock = [IO.File]::Open((Join-Path $setup '.setup.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
    } catch [System.IO.IOException] {
        if (($_.Exception.HResult -band 65535) -in 32, 33) {
            throw 'WRC is already running or preparing this folder. Wait for it to finish before launching again.'
        }
        throw
    }
    $discHandle = [IO.File]::OpenRead($discPath)
    if ($Mode -eq 'Prepare') { Write-Output 'progress 0.05 Preparing the local tools' }
    # Patches apply once to a fresh copy of the backend, in name order as on macOS. Later patches change the
    # context of earlier ones, so a tree patched with a different set is replaced, not updated in place.
    $patches = [string[]]@(Get-ChildItem -LiteralPath (Join-Path $root 'patches') -Filter '*.patch' | ForEach-Object Name)
    [Array]::Sort($patches, [StringComparer]::Ordinal)
    $patchKey = ($patches | ForEach-Object { "$_ " + (Get-FileHash -LiteralPath (Join-Path $root "patches/$_")).Hash }) -join "`n"
    $patched = Join-Path $backend '.wrc-patched'
    if (!$Direct -and (Test-Path -LiteralPath $backend) -and
        (!(Test-Path -LiteralPath $patched -PathType Leaf) -or [IO.File]::ReadAllText($patched) -cne $patchKey)) {
        Remove-Item -LiteralPath $backend -Recurse -Force
    }
    $env:TEMP = [IO.Directory]::CreateDirectory((Join-Path $setup 'temp')).FullName
    $env:TMP = $env:TEMP
    if (!(Test-Path -LiteralPath (Join-Path $backend 'scripts/port.sh') -PathType Leaf)) {
        if ($Direct) { throw 'Run Prepare before launching this disc.' }
        if (!(Test-Path -LiteralPath $archive -PathType Leaf)) {
            $ProgressPreference = 'SilentlyContinue'
            Invoke-WebRequest -Uri "https://codeload.github.com/exoteric33/ps2-native-recomp/zip/$backendRevision" -OutFile "$archive.partial" -TimeoutSec 120
            if ((Get-FileHash -LiteralPath "$archive.partial").Hash -ne $archiveHash) {
                throw 'The downloaded backend archive does not match the pinned snapshot.'
            }
            Move-Item -LiteralPath "$archive.partial" -Destination $archive
        }
        if ((Get-FileHash -LiteralPath $archive).Hash -ne $archiveHash) {
            throw 'The local backend archive does not match the pinned snapshot.'
        }
        tar.exe -xmf $archive -C $setup
        if ($LASTEXITCODE) { throw 'Extracting the backend failed.' }
    }
    $environment = Join-Path $toolchain 'env.ps1'
    if (!(Test-Path -LiteralPath $environment -PathType Leaf)) {
        if ($Direct) { throw 'Run Prepare before launching this disc.' }
        & (Join-Path $backend 'scripts/portable.ps1') -Dir $toolchain
    }
    $python = Join-Path $toolchain 'python/python.exe'
    $identityJson = & $python -B -I (Join-Path $PSScriptRoot 'Inspect-Disc.py') $backend $discPath
    if ($LASTEXITCODE) { throw 'Disc inspection failed.' }
    if ($Mode -eq 'Inspect') {
        Write-Output $identityJson
        return
    }
    $identity = $identityJson | ConvertFrom-Json
    $game = $identity.runner_slot
    Write-Host "WRC: Rally Evolved $($identity.serial) $($identity.version) ($($identity.video))"
    if (($pnachPath -or $modPath) -and $identity.serial -ne 'SCES-53247') {
        throw 'The patches are for SCES-53247. This disc is a different edition.'
    }

    $env:MSYSTEM = 'MINGW64'
    $env:PS2_JOBS = [string]$Jobs
    & $environment -Quiet -Keep 'MSYSTEM', 'PS2_JOBS', 'PS2_GS', 'PS2_GPU_BACKEND', 'PS2_EE_LIVE_BG', 'PS2_EE_INTERACTIVE', 'PS2_VU_LIVE_DRAIN', 'PS2_LANGUAGE',
        'PS2_SCALE', 'PS2_INTERP_RANGE', 'PS2_TILE_THREAD', 'PS2_GPU_SUBMIT_THREAD', 'PS2_GPU_LOW_POWER', 'PS2_PAD_PROFILE',
        'PS2_WHEEL_FFB', 'PS2_WHEEL_FFB_INVERT',
        'PS2_GS_NATIVE32', 'PS2_GS_NATIVE_TRIANGLES', 'PS2_GS_DECODE_SPRITE', 'PS2_GS_TILE_BOUNDS',
        'PS2_ANISO', 'PS2_TEXFILTER', 'PS2_GENMIP', 'PS2_LOOK', 'PS2_HIDPI', 'PS2_FULL_DISPLAY', 'PS2_ADAPTIVE_QUALITY', 'PS2_GPU_HW'
    $env:GIT_CEILING_DIRECTORIES = $setup
    $git = Join-Path $toolchain 'mingit/cmd/git.exe'
    if (!$Direct -and !(Test-Path -LiteralPath $patched -PathType Leaf)) {
        foreach ($patchName in $patches) {
            & $git -C $backend apply --no-index (Join-Path $root "patches/$patchName")
            if ($LASTEXITCODE) { throw "Could not apply $patchName to the pinned backend." }
        }
        [IO.File]::WriteAllText($patched, $patchKey)
    }

    $runnerDirectory = Join-Path $backend "build/native-$game"
    $runner = Join-Path $runnerDirectory 'ps2run.exe'
    $ready = Join-Path $runnerDirectory '.wrc-ready'
    $discUnix = $discPath.Replace('\', '/')
    if (!(Test-Path -LiteralPath $ready -PathType Leaf) -or [IO.File]::ReadAllText($ready) -ne $runnerRevision -or
        !(Test-Path -LiteralPath $runner -PathType Leaf) -or
        !(Test-Path -LiteralPath (Join-Path $runnerDirectory 'SDL2.dll') -PathType Leaf)) {
        if ($Direct) { throw 'Run Prepare before launching this disc.' }
        Push-Location -LiteralPath $backend
        try {
            & (Join-Path $toolchain 'mingit/usr/bin/bash.exe') scripts/port.sh $game $discUnix --native-only --no-explore
            if ($LASTEXITCODE -or !(Test-Path -LiteralPath $runner -PathType Leaf)) {
                throw 'Native runner build failed.'
            }
            [IO.File]::WriteAllText($ready, $runnerRevision)
        } finally {
            Pop-Location
        }
    }
    if (!$DataDirectory) { $DataDirectory = Join-Path $local 'player' }
    $player = [IO.Directory]::CreateDirectory([IO.Path]::GetFullPath($DataDirectory)).FullName
    $runtime = Join-Path $player "cache/$backendRevision/$game"
    # The game's own NTSC mode, from the [NTSC] section of the player's PCSX2 patch file. It translates
    # different code than PAL, so it gets its own cache and memory card.
    $ntsc = $null
    if ($pnachPath) {
        $ntscJson = & $python -B -I (Join-Path $PSScriptRoot 'Pnach-Runtime.py') $pnachPath --install $player `
            --serial $identity.serial --backend $backend --slot $game --program $identity.program
        if ($LASTEXITCODE) { throw 'The NTSC patch file cannot be used. See the message above.' }
        $ntsc = $ntscJson | ConvertFrom-Json
    }
    # Options from the patch file join the run's list. The cache stays the mode's own: the runtime
    # recompiles only the functions that a patch changed.
    $patchList = if ($ntsc) { $ntsc.list }
    if ($modPath) {
        $modOptions = @($modPath, '--install', $player, '--serial', $identity.serial, '--backend', $backend,
            '--slot', $game, '--program', $identity.program, '--mods', $Mods)
        if ($ntsc) { $modOptions += '--with-ntsc' }
        $modJson = & $python -B -I (Join-Path $PSScriptRoot 'Pnach-Runtime.py') @modOptions
        if ($LASTEXITCODE) { throw 'The patch options cannot be used. See the message above.' }
        $patchList = ($modJson | ConvertFrom-Json).list
    }
    $palRuntime = $runtime
    if ($ntsc) { $runtime = "$runtime-ntsc-$($ntsc.key)" }
    $compiler = Join-Path $toolchain 'llvm-mingw/bin/clang++.exe'
    $readyMessage = 'progress 1.0 Ready to play'
    if (!$Direct) {
        $warmOptions = @('--disc', $discPath, '--runner', $runner, '--compiler', $compiler,
            '--cache', $runtime, '--serial', $identity.serial, '--version', $identity.version)
        if ($Mode -eq 'Prepare') { $warmOptions += '--progress' }
        if ($ntsc) {
            # The NTSC cache starts from the PAL one: prepare that first. It returns at once when complete.
            $palOptions = $warmOptions.Clone()
            $palOptions[[Array]::IndexOf($palOptions, '--cache') + 1] = $palRuntime
            & $python -B -I (Join-Path $PSScriptRoot 'Warm-Stage.py') @palOptions
            $warmOptions += '--ntsc-patches', $ntsc.list, '--seed-cache', $palRuntime
        }
        & $python -B -I (Join-Path $PSScriptRoot 'Warm-Stage.py') @warmOptions
        if ($LASTEXITCODE) {
            $readyMessage = 'progress 1.0 Setup complete. Cache preparation failed. First launch will compile during play.'
            Write-Warning 'WRC warm-up did not finish. Live compilation remains available.'
        }
    }
    if ($Mode -eq 'Prepare') {
        Write-Output $readyMessage
        Write-Output $runner
        return
    }

    $lock.Dispose()
    $lock = $null
    $logs = [IO.Directory]::CreateDirectory((Join-Path $player 'logs')).FullName
    $env:PS2_EE_LIVE = Join-Path $runtime 'ee'
    if (!$env:PS2_GPU_BACKEND -and (Test-Path -LiteralPath (Join-Path $runtime '.prefer-vulkan') -PathType Leaf)) {
        $env:PS2_GPU_BACKEND = 'vulkan'
    }
    $env:PS2_VU_LIVE = Join-Path $runtime 'vu'
    $env:PS2_VU_CXX = $compiler
    $env:PS2_VU_DEFER_XGKICK = '1'
    $env:PS2_EE_LIVE_REPEATED_INTERPRET = '1'
    $prepared = Join-Path $runtime ".easy-setup-monte-carlo-v1-$($identity.version)"
    if ($identity.serial -eq 'SCES-53247' -and (Test-Path -LiteralPath $prepared -PathType Leaf)) {
        if (!$env:PS2_EE_INTERACTIVE) { $env:PS2_EE_INTERACTIVE = '1' }
        if ($Headless -and !$env:PS2_VU_LIVE_DRAIN) { $env:PS2_VU_LIVE_DRAIN = '1' }
    }
    if ($identity.serial -eq 'SCES-53247' -and !$env:PS2_INTERP_RANGE) {
        $env:PS2_INTERP_RANGE = '00257220,00257600'
    }
    if (!$env:PS2_LANGUAGE) { $env:PS2_LANGUAGE = '1' }
    if (!$Headless -and $Presentation -eq 'SDL') {
        $env:PS2_SDL_RENDERER = '1'
        if ($VSync -ne 'Auto') {
            $env:SDL_RENDER_VSYNC = if ($VSync -eq 'On') { '1' } else { '0' }
        }
    } elseif ($Presentation -eq 'Standard') {
        $env:PS2_SDL_RENDERER = $null
    }
    if (!$Headless -and $VSync -ne 'Auto') {
        $env:PS2_PRESENT_MODE = if ($VSync -eq 'On') { 'fifo' } else { 'immediate' }
    }
    if ($RenderScale) {
        $env:PS2_AUTO_SCALE = if ($RenderScale -eq 'auto') { '1' } else { '0' }
        $env:PS2_SCALE = if ($RenderScale -eq 'auto') { '2' } else { $RenderScale }
    }
    if ($ControllerLayout) { $env:PS2_PAD_PROFILE = $ControllerLayout }
    if (!$Headless -and $RenderScale -in @('3', '4')) {
        if ($null -eq $env:PS2_TILE_THREAD) { $env:PS2_TILE_THREAD = '1' }
        if ($null -eq $env:PS2_GPU_SUBMIT_THREAD) { $env:PS2_GPU_SUBMIT_THREAD = '1' }
    }
    if ($WindowSize) { $env:PS2_WINDOW_SIZE = $WindowSize }
    if ($WideCamera) { $env:PS2_WIDE_CAMERA = "1" }
    $env:PS2_STRETCH_ASPECT = $ratio
    # The game's own NTSC mode shows the whole 512 line picture, as under MacRun.
    if ($ntsc -and !$env:PS2_FULL_DISPLAY) { $env:PS2_FULL_DISPLAY = '1' }
    if ($patchList) {
        # Compile the code that only a patched run reaches while the game waits.
        $env:PS2_EE_CXX = $compiler
        $env:PS2_EE_INTERACTIVE = '0'
        $env:PS2_EE_LIVE_REPEATED_INTERPRET = '0'
        if (!$RenderScale -or $RenderScale -eq '1') {
            if ($null -eq $env:PS2_TILE_THREAD) { $env:PS2_TILE_THREAD = '1' }
            if ($null -eq $env:PS2_GPU_SUBMIT_THREAD) { $env:PS2_GPU_SUBMIT_THREAD = '1' }
        }
    }
    $runnerArgs = @('--disc', $discUnix, '--game-dir', $player, '--no-record')
    if (!$Headless) { $runnerArgs += '--window' }
    if ($Fullscreen) { $runnerArgs += '--fullscreen' }
    if ($Widescreen -or $WideCamera -or $ratio) { $runnerArgs += '--widescreen' }
    $runnerArgs += if ($identity.video -eq 'PAL' -and !$ntsc) { '--pal' } else { '--ntsc' }
    if ($patchList) { $runnerArgs += '--patches', $patchList }
    if (!$NoSave) {
        $card = Join-Path $player ("wrc-" + $identity.serial.ToLowerInvariant() + '.ps2')
        if ($ntsc) {
            # NTSC mode starts from a copy of the PAL card and never writes the PAL card itself.
            $ntscCard = Join-Path $player ("wrc-" + $identity.serial.ToLowerInvariant() + '-ntsc.ps2')
            if (!(Test-Path -LiteralPath $ntscCard) -and (Test-Path -LiteralPath $card)) {
                Copy-Item -LiteralPath $card -Destination $ntscCard
            }
            $card = $ntscCard
        }
        $runnerArgs += '--memcard', $card
    }
    if ($FrameLimit) { $runnerArgs += '--frames', $FrameLimit.ToString() }
    if ($CaptureFrame) {
        $frames = [IO.Directory]::CreateDirectory((Join-Path $player 'frames')).FullName
        $runnerArgs += '--frames-dir', $frames, '--frame-every', '0'
        foreach ($frame in $CaptureFrame) { $runnerArgs += '--frame-at', $frame.ToString() }
    }
    foreach ($inputPress in $Press) { $runnerArgs += '--press', $inputPress }
    $started = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
    $log = Join-Path $logs "runner-$started.stderr.log"
    $argLine = $runnerArgs | ForEach-Object { '"' + ($_ -replace '(\\+)$', '$1$1') + '"' }
    Write-Host "Runner log: $log"
    $process = Start-Process -FilePath $runner -ArgumentList $argLine -WorkingDirectory $player -WindowStyle Hidden -Wait -PassThru -RedirectStandardError $log -RedirectStandardOutput (Join-Path $logs "runner-$started.stdout.log")
    if ($process.ExitCode) {
        Get-Content -LiteralPath $log -Tail 30 | Write-Host
        throw "The runner stopped with exit code $($process.ExitCode)."
    }
} catch {
    $failure = $_
    if ($DataDirectory -and $Mode -ne 'Inspect') {
        try {
            $folder = [IO.Directory]::CreateDirectory((Join-Path $DataDirectory 'logs')).FullName
            $path = Join-Path $folder 'last-launch-error.txt'
            [IO.File]::WriteAllLines($path, [string[]]@(
                [DateTime]::UtcNow.ToString('o'), $Mode, $failure.Exception.Message, $failure.ScriptStackTrace
            ))
            [Console]::Error.WriteLine("Launch error details saved in $path")
        } catch { [Console]::Error.WriteLine('Could not write the launch error log.') }
    }
    throw $failure
} finally {
    if ($discHandle) { $discHandle.Dispose() }
    if ($lock) { $lock.Dispose() }
    foreach ($key in [Environment]::GetEnvironmentVariables('Process').Keys) {
        if (!$priorEnvironment.ContainsKey($key)) { [Environment]::SetEnvironmentVariable($key, $null, 'Process') }
    }
    foreach ($key in $priorEnvironment.Keys) {
        [Environment]::SetEnvironmentVariable($key, $priorEnvironment[$key], 'Process')
    }
}
