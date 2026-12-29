# Checks the settings window of the built Windows launcher. Run after New-WindowsPreview.ps1.
param([Parameter(Mandatory)][string]$Exe, [string]$Screenshot)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$type = [Reflection.Assembly]::LoadFile((Resolve-Path -LiteralPath $Exe).Path).GetType('WrcRecomp', $true)
$flags = [Reflection.BindingFlags]'NonPublic, Static'
function Method($name) {
    $method = $type.GetMethod($name, $flags)
    if (!$method) { throw "The launcher has no $name." }
    $method
}
function Arguments([hashtable]$chosen) {
    $choices = [Collections.Generic.Dictionary[string,string]]::new()
    foreach ($key in $chosen.Keys) { $choices[$key] = $chosen[$key] }
    ((Method 'PickerArguments').Invoke($null, @($choices))) -join ' '
}
function Expect($what, $actual, $expected) {
    if ($actual -cne $expected) { throw "$what`n  expected: $expected`n  actual:   $actual" }
    Write-Host "ok  $what"
}

Expect 'defaults match the Mac launcher' (Arguments @{}) `
    '--render-scale 1 --texture-filter console --mipmaps on --picture-look sharp_edges --vsync on --window-size 1280x960'
Expect 'every choice reaches the command line' (Arguments @{ mode = 'ntsc'; pnach = 'C:\p.pnach'; picture = 'wide'; scale = 'auto'
        filter = 'aniso8'; mipmaps = 'trilinear'; look = 'fsr1'; display = 'fullscreen' }) `
    '--ntsc-pnach C:\p.pnach --wide-camera --render-scale auto --texture-filter aniso8 --mipmaps trilinear --picture-look fsr1 --vsync on --fullscreen'
Expect 'NTSC needs no patch file of your own' (Arguments @{ mode = 'ntsc'; pnach = '' }) "--ntsc $(Arguments @{})"
Expect 'patch options reach the command line' (Arguments @{ blur = 'off'; distance = 'on'; crowd = 'on'; ffb = 'on'; debug = 'on' }) `
    "--mods motion-blur,draw-distance,crowd,ffb,debug-menu $(Arguments @{})"
Expect 'a ratio replaces the camera choice' (Arguments @{ picture = '21:9' }) "--aspect 21:9 $(Arguments @{})"
Expect 'Vulkan can be chosen' (Arguments @{ graphics = 'vulkan' }) ((Arguments @{}) -replace '--vsync on', '--vsync on --graphics vulkan')
Expect 'PAL ignores a remembered patch file' (Arguments @{ mode = 'pal'; pnach = 'C:\p.pnach' }) (Arguments @{})

$picture = Method 'SetPicture'
foreach ($case in @(
        @('--texture-filter', 'aniso4', 'PS2_ANISO', '4'), @('--texture-filter', 'console', 'PS2_ANISO', $null),
        @('--mipmaps', 'on', 'PS2_GENMIP', '1'), @('--mipmaps', 'trilinear', 'PS2_GENMIP', '2'), @('--mipmaps', 'off', 'PS2_GENMIP', $null),
        @('--picture-look', 'fsr1', 'PS2_LOOK', 'fsr1'))) {
    [void]$picture.Invoke($null, @($case[0], $case[1]))
    Expect "$($case[0]) $($case[1])" ([Environment]::GetEnvironmentVariable($case[2])) $case[3]
}
foreach ($bad in @(@('--texture-filter', 'aniso3'), @('--mipmaps', 'yes'), @('--picture-look', 'metalfx'), @('--mods', 'turbo'), @('--aspect', '4:1'), @('--graphics', 'metal'))) {
    $ErrorActionPreference = 'Continue'
    & $Exe $bad[0] $bad[1] --disc missing.iso 2>&1 | Out-Null
    $ErrorActionPreference = 'Stop'
    Expect "$($bad -join ' ') is refused" "$LASTEXITCODE" '2'
}

if ($Screenshot) {
    [Windows.Forms.Application]::EnableVisualStyles()
    $saved = [Collections.Generic.Dictionary[string,string]]::new()
    $saved['mode'] = 'ntsc'
    $form = (Method 'BuildPicker').Invoke($null, @($saved, $true))
    $form.Show()
    [Windows.Forms.Application]::DoEvents()
    $bitmap = New-Object Drawing.Bitmap $form.Width, $form.Height
    $form.DrawToBitmap($bitmap, (New-Object Drawing.Rectangle 0, 0, $form.Width, $form.Height))
    $bitmap.Save($Screenshot)
    $form.Close()
    Write-Host "Window $($form.Width)x$($form.Height) saved to $Screenshot"
}
# The refused cases above leave a non-zero exit code behind.
exit 0
