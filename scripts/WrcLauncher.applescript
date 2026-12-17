-- WRC Launcher.app: a settings window for WrcRecomp.app on macOS. Package-macOS.sh compiles it with osacompile.
-- Settings live in the user defaults domain below. The launcher only builds WrcRecomp's command line; setup,
-- caches and saves stay with WrcRecomp (scripts/MacRun).

property domain : "io.github.pipeknight.wrc-launcher"

on readSetting(key, fallback)
	try
		return do shell script "defaults read " & domain & " " & quoted form of key
	on error
		return fallback
	end try
end readSetting

on writeSetting(key, value)
	do shell script "defaults write " & domain & " " & quoted form of key & " -string " & quoted form of value
end writeSetting

on fileExists(posixPath)
	if posixPath is "" then return false
	try
		do shell script "test -r " & quoted form of posixPath
		return true
	on error
		return false
	end try
end fileExists

on pickFrom(promptText, choices, current)
	set picked to choose from list choices with title "WRC Launcher" with prompt promptText default items {current}
	if picked is false then return current
	return item 1 of picked
end pickFrom

on askPnach()
	try
		set f to choose file with prompt "Select your PCSX2 patch file for WRC: Rally Evolved (SCES-53247_CBBC2E7F.pnach). Its [NTSC] section switches on 60 Hz." of type {"pnach", "public.data"}
		return POSIX path of f
	on error
		return ""
	end try
end askPnach

on summary()
	set modeText to readSetting("mode", "NTSC 60 Hz (game's own mode)")
	set txt to "Mode: " & modeText & return
	set txt to txt & "Picture: " & readSetting("picture", "4:3") & return
	set txt to txt & "Internal resolution: " & readSetting("scale", "1x (native, full speed)") & return
	set txt to txt & "Texture filtering: " & readSetting("filter", "Console (as the game asks)") & return
	set txt to txt & "Scaling to the screen: " & readSetting("look", "Sharp + smooth edges") & return
	set txt to txt & "Display: " & readSetting("display", "Window 4:3 (1280x960)")
	if modeText starts with "NTSC" then
		set p to readSetting("pnach", "")
		if fileExists(p) then
			set txt to txt & return & "Patch file: " & (do shell script "basename " & quoted form of p)
		else
			set txt to txt & return & "Patch file: not chosen yet (asked on Play)"
		end if
	end if
	return txt
end summary

on editSettings()
	writeSetting("mode", pickFrom("Game mode:", {"NTSC 60 Hz (game's own mode)", "PAL 50 Hz (original)"}, readSetting("mode", "NTSC 60 Hz (game's own mode)")))
	writeSetting("picture", pickFrom("Picture format:", {"4:3", "Wide race camera"}, readSetting("picture", "4:3")))
	writeSetting("scale", pickFrom("Internal resolution (only 1x holds full speed in a stage on Apple Silicon so far):", {"1x (native, full speed)", "2x", "3x", "4x", "Auto (2x to 1x)"}, readSetting("scale", "1x (native, full speed)")))
	writeSetting("filter", pickFrom("Texture filtering (anisotropic sharpens roads seen at a slant; the game already filters bilinearly):", {"Console (as the game asks)", "Anisotropic 4x", "Anisotropic 8x", "Anisotropic 16x"}, readSetting("filter", "Console (as the game asks)")))
	writeSetting("look", pickFrom("How the picture is scaled to the window or screen:", {"Sharp + smooth edges", "Sharp", "Crisp + smooth edges", "Crisp", "Soft + smooth edges", "Soft"}, readSetting("look", "Sharp + smooth edges")))
	writeSetting("display", pickFrom("Display:", {"Window 4:3 (1280x960)", "Window 16:9 (1600x900)", "Fullscreen"}, readSetting("display", "Window 4:3 (1280x960)")))
	if readSetting("mode", "") starts with "NTSC" then
		if button returned of (display dialog "Patch file: " & readSetting("pnach", "(none)") buttons {"Keep", "Choose another…"} default button "Keep" with title "WRC Launcher") is "Choose another…" then
			set p to askPnach()
			if p is not "" then writeSetting("pnach", p)
		end if
	end if
end editSettings

on play()
	set here to POSIX path of (path to me)
	set appDir to do shell script "dirname " & quoted form of here
	set runner to appDir & "/WrcRecomp.app/Contents/MacOS/WrcRecomp"
	if not fileExists(runner) then
		display alert "WrcRecomp.app was not found" message "Keep WRC Launcher.app in the same folder as WrcRecomp.app." as critical
		return
	end if
	set args to ""
	-- Optional: an existing WrcRecompData folder (defaults write io.github.pipeknight.wrc-launcher datadir PATH).
	set dataDir to readSetting("datadir", "")
	if dataDir is not "" then set args to args & " --data-dir " & quoted form of dataDir
	if readSetting("mode", "NTSC 60 Hz (game's own mode)") starts with "NTSC" then
		set p to readSetting("pnach", "")
		if not fileExists(p) then
			set p to askPnach()
			if p is "" then return
			writeSetting("pnach", p)
		end if
		set args to args & " --ntsc-pnach " & quoted form of p
	end if
	if readSetting("picture", "4:3") is "Wide race camera" then set args to args & " --wide-camera"
	set s to readSetting("scale", "1x (native, full speed)")
	if s starts with "Auto" then
		set args to args & " --render-scale auto"
	else
		set args to args & " --render-scale " & (character 1 of s)
	end if
	set f to readSetting("filter", "Console (as the game asks)")
	if f starts with "Anisotropic" then set args to args & " --texture-filter aniso" & (text 1 thru -2 of (word 2 of f))
	set lk to readSetting("look", "Sharp + smooth edges")
	set lookWord to "sharp"
	if lk starts with "Crisp" then set lookWord to "crisp"
	if lk starts with "Soft" then set lookWord to "soft"
	if lk ends with "smooth edges" then set lookWord to lookWord & "_edges"
	-- VSync on: a tear-free 60 Hz picture (a Monte Carlo stage held 1797 new pictures in 1800 refreshes at 1x with it)
	set args to args & " --picture-look " & lookWord & " --vsync on"
	set d to readSetting("display", "Window 4:3 (1280x960)")
	if d is "Fullscreen" then
		set args to args & " --fullscreen"
	else if d starts with "Window 16:9" then
		set args to args & " --window-size 1600x900"
	else
		set args to args & " --window-size 1280x960"
	end if
	-- Terminal shows setup progress; a .command file needs no Automation permission.
	set cacheDir to (POSIX path of (path to library folder from user domain)) & "Caches/WrcLauncher"
	set script_ to cacheDir & "/play.command"
	do shell script "mkdir -p " & quoted form of cacheDir & " && printf '%s\\n' '#!/bin/bash' " & quoted form of ("exec " & quoted form of runner & args) & " > " & quoted form of script_ & " && chmod +x " & quoted form of script_
	do shell script "open -a Terminal " & quoted form of script_
end play

on run
	repeat
		set choice to button returned of (display dialog summary() buttons {"Quit", "Settings…", "Play"} default button "Play" cancel button "Quit" with title "WRC: Rally Evolved")
		if choice is "Play" then
			play()
			exit repeat
		else if choice is "Settings…" then
			editSettings()
		end if
	end repeat
end run
