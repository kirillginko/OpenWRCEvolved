using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Text;
using System.Windows.Forms;

[assembly: AssemblyTitle("WRC: Rally Evolved Recomp")]
[assembly: AssemblyDescription("Portable launcher for WRC: Rally Evolved Recomp")]
[assembly: AssemblyCompany("PipeKnight")]
[assembly: AssemblyProduct("WRC: Rally Evolved Recomp")]
[assembly: AssemblyVersion(WrcRecomp.Version + ".0")]
[assembly: AssemblyFileVersion(WrcRecomp.Version + ".0")]
[assembly: AssemblyInformationalVersion(WrcRecomp.Version)]

internal static class WrcRecomp
{
    internal const string Version = "0.2.10";
    private const string Backend = "ps2-native-recomp-157e1781de61c1b338986a8f6350024838c048f1.zip";
    private const string Help =
        "WRC: Rally Evolved Recomp\n\n" +
        "WrcRecomp.exe [--disc PATH] [--data-dir PATH] [--setup-dir PATH]\n" +
        "              [--prepare | --inspect-disc | --direct]\n" +
        "              [--fullscreen | --windowed] [--widescreen] [--wide-camera]\n" +
        "              [--presentation standard|sdl] [--vsync auto|on|off]\n" +
        "              [--window-size WIDTHxHEIGHT] [--render-scale 1..4|auto]\n" +
        "              [--controller-layout classic|racing-triggers|wheel|wheel-trace|wheel-ffb]\n" +
        "              [--frame-limit N] [--headless] [--no-save]\n" +
        "              [--ntsc]             60 Hz NTSC mode, patch by igorciz777 (experimental)\n" +
        "              [--ntsc-pnach PATH]  60 Hz from your own PCSX2 patch file instead\n" +
        "              [--mods LIST]        igorciz777's options, separated by commas: motion-blur,\n" +
        "                                   draw-distance, crowd, ffb, debug-menu\n" +
        "              [--aspect 16:10|21:9|32:9]  wider picture (experimental)\n" +
        "              [--graphics vulkan|dx12]    graphics API (the game picks without this)\n" +
        "              [--texture-filter console|aniso2|aniso4|aniso8|aniso16]\n" +
        "              [--mipmaps off|on|trilinear]\n" +
        "              [--picture-look sharp_edges|sharp|crisp_edges|crisp|soft_edges|soft|fsr1]\n\n" +
        "Choose a retail PlayStation 2 ISO. The launcher builds the runner locally.\n" +
        "Use --version to print the launcher version.";

    [STAThread]
    private static int Main(string[] args)
    {
        if (args.Length == 1 && args[0] == "--version")
        {
            Console.WriteLine("WRC: Rally Evolved Recomp " + Version);
            return 0;
        }
        if (args.Length == 1 && args[0] == "--help")
        {
            Console.WriteLine(Help);
            return 0;
        }
        try { return Run(args); }
        catch (ArgumentException error) { return Fail(args, error, 2); }
        catch (IOException error) { return Fail(args, error, 3); }
        catch (UnauthorizedAccessException error) { return Fail(args, error, 3); }
        catch (Win32Exception error) { return Fail(args, error, 3); }
    }

    private static int Fail(string[] args, Exception error, int code)
    {
        Console.Error.WriteLine(error.Message);
        if (args.Length == 0)
            MessageBox.Show(error.Message + "\n\nCheck the ISO path and run the EXE from a writable folder.",
                            "WRC: Rally Evolved", MessageBoxButtons.OK, MessageBoxIcon.Error);
        return code;
    }

    // The settings window's choices, as on the Mac launcher (WrcLauncher.swift). Each row is
    // key, label, then value and text pairs; the first pair is the default.
    private static readonly string[][] Rows = {
        new[] { "mode", "Game mode", "pal", "PAL 50 Hz (original)", "ntsc", "NTSC 60 Hz (the game's own mode, experimental)" },
        new[] { "picture", "Picture", "4:3", "4:3", "wide", "Wide race camera (16:9)", "16:10", "16:10 (experimental)",
                "21:9", "21:9 (experimental)", "32:9", "32:9 (experimental)" },
        new[] { "blur", "Motion blur", "on", "On (original)", "off", "Removed" },
        new[] { "distance", "Draw distance", "off", "Original", "on", "Extended" },
        new[] { "crowd", "Crowds", "off", "Original", "on", "Always 3D (may slow down)" },
        new[] { "ffb", "Wheel force tuning", "off", "Original", "on", "Improved (for wheels)" },
        new[] { "debug", "Debug menu", "off", "Off", "on", "On" },
        new[] { "scale", "Internal resolution", "1", "1x native", "2", "2x", "3", "3x", "4", "4x", "auto", "Auto (2x, drops to 1x when slow)" },
        new[] { "filter", "Texture filtering", "console", "Console (as the game asks)", "aniso2", "Anisotropic 2x",
                "aniso4", "Anisotropic 4x", "aniso8", "Anisotropic 8x", "aniso16", "Anisotropic 16x" },
        new[] { "mipmaps", "Distant textures", "on", "Mipmaps (smooth, no shimmer)", "trilinear", "Mipmaps, trilinear (smoothest, slower)",
                "off", "Off (original)" },
        new[] { "look", "Scaling to the screen", "sharp_edges", "Sharp + smooth edges", "sharp", "Sharp", "crisp_edges", "Crisp + smooth edges",
                "crisp", "Crisp", "soft_edges", "Soft + smooth edges", "soft", "Soft", "fsr1", "FSR 1 (experimental)" },
        new[] { "graphics", "Graphics API", "auto", "Automatic (Direct3D 12 first)", "vulkan", "Vulkan (try this if the game freezes)",
                "dx12", "Direct3D 12" },
        new[] { "display", "Display", "1280x960", "Window 4:3 (1280 x 960)", "1600x900", "Window 16:9 (1600 x 900)", "fullscreen", "Fullscreen" },
        new[] { "controls", "Controls", "classic", "Classic controller / keyboard", "racing-triggers", "Racing triggers",
                "wheel", "Wheel and pedals (input only)", "wheel-trace", "Wheel and pedals + USB trace (no force)",
                "wheel-ffb", "Wheel + force feedback (1%, F7 to arm)" }
    };

    // The names Pnach-Runtime.py knows the patch file's sections by.
    private static readonly string[] Ratios = { "16:10", "21:9", "32:9" };
    private static readonly string[] Mods = { "motion-blur", "draw-distance", "crowd", "ffb", "debug-menu" };

    private static string Choice(IDictionary<string, string> choices, string key)
    {
        string[] row = Array.Find(Rows, candidate => candidate[0] == key);
        string value;
        if (choices.TryGetValue(key, out value))
            for (int i = 2; i < row.Length; i += 2)
                if (row[i] == value) return value;
        return row[2];
    }

    // The command line the window's choices stand for. Controls are added by the caller.
    internal static List<string> PickerArguments(IDictionary<string, string> choices)
    {
        var args = new List<string>();
        string pnach;
        if (Choice(choices, "mode") == "ntsc")
        {
            if (choices.TryGetValue("pnach", out pnach) && pnach.Length > 0) AddOption(args, "--ntsc-pnach", pnach);
            else args.Add("--ntsc");
        }
        string picture = Choice(choices, "picture");
        if (picture == "wide") args.Add("--wide-camera");
        else if (Array.IndexOf(Ratios, picture) >= 0) AddOption(args, "--aspect", picture);
        var mods = new List<string>();
        if (Choice(choices, "blur") == "off") mods.Add("motion-blur");
        if (Choice(choices, "distance") == "on") mods.Add("draw-distance");
        if (Choice(choices, "crowd") == "on") mods.Add("crowd");
        if (Choice(choices, "ffb") == "on") mods.Add("ffb");
        if (Choice(choices, "debug") == "on") mods.Add("debug-menu");
        if (mods.Count > 0) AddOption(args, "--mods", String.Join(",", mods));
        AddOption(args, "--render-scale", Choice(choices, "scale"));
        AddOption(args, "--texture-filter", Choice(choices, "filter"));
        AddOption(args, "--mipmaps", Choice(choices, "mipmaps"));
        AddOption(args, "--picture-look", Choice(choices, "look"));
        AddOption(args, "--vsync", "on");
        if (Choice(choices, "graphics") != "auto") AddOption(args, "--graphics", Choice(choices, "graphics"));
        string display = Choice(choices, "display");
        if (display == "fullscreen") args.Add("--fullscreen");
        else AddOption(args, "--window-size", display);
        return args;
    }

    // The runner reads these three from the environment, which the setup script and Python pass on.
    private static void SetPicture(string option, string value)
    {
        string name, setting;
        if (option == "--texture-filter")
        {
            if (Array.IndexOf(new[] { "console", "aniso2", "aniso4", "aniso8", "aniso16" }, value) < 0)
                throw new ArgumentException("Choose console, aniso2, aniso4, aniso8 or aniso16 for texture filtering.");
            name = "PS2_ANISO";
            setting = value == "console" ? null : value.Substring("aniso".Length);
        }
        else if (option == "--mipmaps")
        {
            if (value != "off" && value != "on" && value != "trilinear")
                throw new ArgumentException("Choose off, on or trilinear for mipmaps.");
            name = "PS2_GENMIP";
            setting = value == "on" ? "1" : value == "trilinear" ? "2" : null;
        }
        else
        {
            if (Array.IndexOf(new[] { "sharp_edges", "sharp", "crisp_edges", "crisp", "soft_edges", "soft", "fsr1" }, value) < 0)
                throw new ArgumentException("Choose sharp_edges, sharp, crisp_edges, crisp, soft_edges, soft or fsr1 for the picture look.");
            name = "PS2_LOOK";
            setting = value;
        }
        Environment.SetEnvironmentVariable(name, setting);
    }

    private static Form BuildPicker(IDictionary<string, string> saved, bool chooseControls)
    {
        var form = new Form {
            Text = "WRC: Rally Evolved", FormBorderStyle = FormBorderStyle.FixedDialog, MaximizeBox = false,
            StartPosition = FormStartPosition.CenterScreen, AutoScaleMode = AutoScaleMode.Font,
            AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink
        };
        var table = new TableLayoutPanel { ColumnCount = 3, AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink, Padding = new Padding(16) };
        form.Controls.Add(table);
        Func<string, string> remembered = key => { string value; return saved.TryGetValue(key, out value) ? value : ""; };
        Action<string> label = text => table.Controls.Add(new Label { Text = text, AutoSize = true, Anchor = AnchorStyles.Left });
        Func<string, string, Func<OpenFileDialog>, TextBox> file = (key, text, dialog) => {
            label(text);
            var box = new TextBox { Name = key, Width = 320, Text = remembered(key), Anchor = AnchorStyles.Left };
            table.Controls.Add(box);
            var browse = new Button { Name = key + "-browse", Text = "Browse...", Width = 90, Height = 28 };
            browse.Click += delegate {
                using (var picker = dialog())
                {
                    if (picker.ShowDialog(form) == DialogResult.OK) box.Text = picker.FileName;
                }
            };
            table.Controls.Add(browse);
            return box;
        };
        var disc = file("disc", "PS2 disc image (.iso)", () => DiscDialog(""));
        ComboBox mode = null;
        foreach (string[] row in Rows)
        {
            if (row[0] == "controls" && !chooseControls) continue;
            label(row[1]);
            var list = new ComboBox { Name = row[0], Width = 320, DropDownStyle = ComboBoxStyle.DropDownList };
            for (int i = 3; i < row.Length; i += 2) list.Items.Add(row[i]);
            string value = Choice(saved, row[0]);
            for (int i = 2; i < row.Length; i += 2)
                if (row[i] == value) list.SelectedIndex = (i - 2) / 2;
            table.Controls.Add(list);
            table.SetColumnSpan(list, 2);
            if (row[0] != "mode") continue;
            mode = list;
            var pnach = file("pnach", "Own patch file (optional)", () => new OpenFileDialog {
                Title = "Your PCSX2 patch file (SCES-53247_CBBC2E7F.pnach)",
                Filter = "PCSX2 patch files (*.pnach)|*.pnach|All files (*.*)|*.*", RestoreDirectory = true });
            var browsePnach = table.Controls["pnach-browse"];
            Action follow = () => pnach.Enabled = browsePnach.Enabled = mode.SelectedIndex == 1;
            mode.SelectedIndexChanged += delegate { follow(); };
            follow();
        }
        var play = new Button { Text = "Play", Width = 320, Height = 36 };
        play.Click += delegate {
            string problem = null;
            var chosen = PickerChoices(form);
            if (!File.Exists(chosen["disc"]) || !chosen["disc"].EndsWith(".iso", StringComparison.OrdinalIgnoreCase))
                problem = "Select a readable PS2 ISO or paste its full path.";
            else if (chosen["mode"] == "ntsc" && chosen["pnach"].Length > 0 && !File.Exists(chosen["pnach"]))
                problem = "That patch file cannot be found. Clear the box to use the built-in one.";
            if (problem != null) MessageBox.Show(form, problem, form.Text);
            else form.DialogResult = DialogResult.OK;
        };
        table.Controls.Add(new Label { AutoSize = true });
        table.Controls.Add(play);
        table.SetColumnSpan(play, 2);
        form.AcceptButton = play;
        return form;
    }

    private static Dictionary<string, string> PickerChoices(Form form)
    {
        var chosen = new Dictionary<string, string>();
        foreach (Control control in form.Controls[0].Controls)
        {
            var list = control as ComboBox;
            if (list != null)
                chosen[list.Name] = Array.Find(Rows, row => row[0] == list.Name)[2 + 2 * list.SelectedIndex];
            else if (control is TextBox)
                chosen[control.Name] = control.Text.Trim().Trim('"');
        }
        return chosen;
    }

    // A double-click shows the settings window and returns its command line, or null when closed.
    private static string[] PickSettings(string data)
    {
        string settings = Path.Combine(data, "launcher.ini");
        string lastDisc = Path.Combine(data, "disc.txt");
        var saved = new Dictionary<string, string>();
        if (File.Exists(settings))
            foreach (string line in File.ReadAllLines(settings, Encoding.UTF8))
            {
                int split = line.IndexOf('=');
                if (split > 0) saved[line.Substring(0, split)] = line.Substring(split + 1);
            }
        if (File.Exists(lastDisc)) saved["disc"] = File.ReadAllText(lastDisc).Trim();
        bool chooseControls = String.IsNullOrEmpty(Environment.GetEnvironmentVariable("PS2_PAD_PROFILE"));
        Application.EnableVisualStyles();
        using (var form = BuildPicker(saved, chooseControls))
        {
            if (form.ShowDialog() != DialogResult.OK) return null;
            foreach (var choice in PickerChoices(form)) saved[choice.Key] = choice.Value;
        }
        Directory.CreateDirectory(data);
        var lines = new List<string>();
        foreach (var choice in saved) lines.Add(choice.Key + "=" + choice.Value);
        File.WriteAllLines(settings, lines.ToArray(), Encoding.UTF8);
        var args = PickerArguments(saved);
        if (chooseControls)
        {
            // Never inherit a previous motor setting when starting from the window.
            Environment.SetEnvironmentVariable("PS2_WHEEL_FFB", null);
            AddOption(args, "--controller-layout", Choice(saved, "controls"));
        }
        AddOption(args, "--disc", saved["disc"]);
        return args.ToArray();
    }

    // Asks only for a disc, for a command line that names other options but no disc.
    private static string PickDisc(string previous)
    {
        using (var picker = DiscDialog(previous))
            return picker.ShowDialog() == DialogResult.OK ? picker.FileName : null;
    }

    private static OpenFileDialog DiscDialog(string previous)
    {
        return new OpenFileDialog {
            Title = "Select your WRC: Rally Evolved PS2 disc",
            Filter = "PS2 DVD images (*.iso)|*.iso",
            FileName = previous,
            RestoreDirectory = true,
            AutoUpgradeEnabled = false
        };
    }

    private static string InteractiveLayout(int selection)
    {
        // Never inherit a previous motor setting when starting via the picker.
        Environment.SetEnvironmentVariable("PS2_WHEEL_FFB", selection == 3 ? "trace" : selection == 4 ? "1" : null);
        switch (selection)
        {
            case 0: return "classic";
            case 1: return "racing-triggers";
            case 2:
            case 3:
            case 4: return "wheel";
            default: throw new ArgumentOutOfRangeException("selection");
        }
    }

    private static string DataFolder(string requested)
    {
        return Path.GetFullPath(String.IsNullOrEmpty(requested)
            ? Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "WrcRecompData") : requested);
    }

    private static int Run(string[] args)
    {
        string disc = null;
        string data = Environment.GetEnvironmentVariable("RECOMPLAUNCHER_DATA");
        string setup = null;
        string mode = "Play";
        bool direct = false;
        bool ntsc = false;
        string ownPatch = null;
        var mods = new List<string>();
        string ratio = null;
        bool wideCamera = false;
        bool fullscreen = false;
        var options = new List<string>();
        bool picked = args.Length == 0;
        if (picked)
        {
            args = PickSettings(DataFolder(data));
            if (args == null) return 0;
        }
        for (int i = 0; i < args.Length; i++)
        {
            switch (args[i])
            {
                case "--disc": disc = Value(args, ref i); break;
                case "--data-dir": data = Value(args, ref i); break;
                case "--setup-dir": setup = Value(args, ref i); break;
                case "--prepare": mode = "Prepare"; break;
                case "--inspect-disc": mode = "Inspect"; break;
                case "--direct": direct = true; break;
                case "--fullscreen": fullscreen = true; break;
                case "--windowed": fullscreen = false; break;
                case "--wide-camera": options.Add("-WideCamera"); wideCamera = true; break;
                case "--widescreen": options.Add("-Widescreen"); break;
                case "--no-save": options.Add("-NoSave"); break;
                case "--headless": options.Add("-Headless"); break;
                case "--frame-limit": AddOption(options, "-FrameLimit", Value(args, ref i)); break;
                case "--presentation":
                    string presentation = Value(args, ref i).ToLowerInvariant();
                    if (presentation != "standard" && presentation != "sdl")
                        throw new ArgumentException("Presentation must be standard or sdl.");
                    AddOption(options, "-Presentation", presentation);
                    break;
                case "--vsync":
                    string sync = Value(args, ref i).ToLowerInvariant();
                    if (sync != "auto" && sync != "on" && sync != "off")
                        throw new ArgumentException("VSync must be auto, on or off.");
                    AddOption(options, "-VSync", sync);
                    break;
                case "--render-scale": AddOption(options, "-RenderScale", Value(args, ref i)); break;
                case "--controller-layout":
                    string layout = Value(args, ref i);
                    if (layout == "wheel-trace" || layout == "wheel-ffb")
                    {
                        layout = InteractiveLayout(layout == "wheel-trace" ? 3 : 4);
                    }
                    if (layout != "classic" && layout != "racing-triggers" && layout != "wheel")
                        throw new ArgumentException("Unknown controller layout. Run --help for the available options.");
                    AddOption(options, "-ControllerLayout", layout);
                    break;
                case "--texture-filter":
                case "--mipmaps":
                case "--picture-look":
                    SetPicture(args[i], Value(args, ref i));
                    break;
                case "--graphics":
                    string api = Value(args, ref i);
                    if (api != "vulkan" && api != "dx12")
                        throw new ArgumentException("Choose vulkan or dx12 for --graphics.");
                    Environment.SetEnvironmentVariable("PS2_GPU_BACKEND", api);
                    break;
                case "--window-size": AddOption(options, "-WindowSize", Value(args, ref i)); break;
                case "--ntsc": ntsc = true; break;
                case "--ntsc-pnach":
                    string pnach = Path.GetFullPath(Value(args, ref i));
                    if (!File.Exists(pnach))
                        throw new ArgumentException("Choose a readable PCSX2 patch file (.pnach) for --ntsc-pnach.");
                    AddOption(options, "-NtscPnach", pnach);
                    ownPatch = pnach;
                    break;
                case "--mods":
                    foreach (string mod in Value(args, ref i).Split(','))
                    {
                        if (Array.IndexOf(Mods, mod) < 0)
                            throw new ArgumentException("Choose --mods from " + String.Join(", ", Mods) + ".");
                        if (!mods.Contains(mod)) mods.Add(mod);
                    }
                    break;
                case "--aspect":
                    ratio = Value(args, ref i);
                    if (Array.IndexOf(Ratios, ratio) < 0)
                        throw new ArgumentException("Choose 16:10, 21:9 or 32:9 for --aspect.");
                    break;
                default:
                    if (args[i].StartsWith("-", StringComparison.Ordinal) || disc != null)
                        throw new ArgumentException("Unknown argument " + args[i]);
                    disc = args[i];
                    break;
            }
        }

        if (ratio != null)
        {
            if (wideCamera) throw new ArgumentException("Choose --wide-camera or --aspect, not both.");
            mods.Add(ratio);
        }
        data = DataFolder(data);
        setup = Path.GetFullPath(String.IsNullOrEmpty(setup) ? Path.Combine(data, "cache", "setup") : setup);
        string lastDisc = Path.Combine(data, "disc.txt");
        bool interactive = picked || (disc == null && !direct && mode == "Play");
        if (disc == null && interactive)
        {
            disc = PickDisc(File.Exists(lastDisc) ? File.ReadAllText(lastDisc).Trim() : "");
            if (disc == null) return 0;
        }
        if (disc == null || !File.Exists(disc) || !String.Equals(Path.GetExtension(disc), ".iso", StringComparison.OrdinalIgnoreCase))
            throw new ArgumentException("Choose a readable retail PS2 DVD ISO.");
        if (direct && mode != "Play") throw new ArgumentException("--direct is a play option.");

        string support = InstallSupport(data);
        // The built-in patches, by igorciz777 (ntsc/ in the source). A file of your own takes their place.
        string builtIn = Path.Combine(support, "ntsc", "SCES-53247_CBBC2E7F.pnach");
        if (ntsc && ownPatch == null) AddOption(options, "-NtscPnach", builtIn);
        if (mods.Count > 0)
        {
            AddOption(options, "-Mods", String.Join(",", mods));
            AddOption(options, "-ModPnach", ownPatch ?? builtIn);
        }
        if (direct)
        {
            string python = Path.Combine(setup, "portable", "python", "python.exe");
            if (!File.Exists(python)) throw new IOException("Run --prepare with this disc before using --direct.");
            var prepared = new List<string> {
                "-B", "-I", Path.Combine(support, "scripts", "Run-PreparedWindows.py"),
                "-Disc", Path.GetFullPath(disc), "-DataDirectory", data, "-SetupDirectory", setup
            };
            prepared.AddRange(options);
            if (fullscreen) prepared.Add("-Fullscreen");
            return RunProcess(python, prepared, data);
        }

        var command = new List<string> {
            "-NoProfile", "-ExecutionPolicy", "RemoteSigned", "-File", Path.Combine(support, "scripts", "Run-Windows.ps1"),
            "-Disc", Path.GetFullPath(disc), "-Mode", mode, "-DataDirectory", data, "-SetupDirectory", setup,
            "-BackendArchive", Path.Combine(support, "sources", Backend)
        };
        command.AddRange(options);
        if (fullscreen) command.Add("-Fullscreen");
        if (mode != "Inspect") File.WriteAllText(lastDisc, Path.GetFullPath(disc), Encoding.UTF8);
        string powershell = Path.Combine(Environment.SystemDirectory, "WindowsPowerShell", "v1.0", "powershell.exe");
        if (interactive)
            Console.WriteLine("First setup can take several minutes. Keep this window open until the game starts.");
        DateTime started = DateTime.UtcNow;
        if (RunProcess(powershell, command, data) == 0) return 0;
        if (interactive)
        {
            string log = Path.Combine(data, "logs", "last-launch-error.txt");
            string message = "WRC could not start. Check the setup window for details.";
            if (File.Exists(log) && File.GetLastWriteTimeUtc(log) >= started.AddSeconds(-1))
            {
                string[] details = File.ReadAllLines(log);
                if (details.Length > 2) message += "\n\n" + details[2];
                message += "\n\nError log: " + log;
            }
            MessageBox.Show(message, "WRC: Rally Evolved", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
        return 3;
    }

    private static int RunProcess(string program, List<string> command, string data)
    {
        var start = new ProcessStartInfo(program) {
            UseShellExecute = false,
            Arguments = String.Join(" ", command.ConvertAll(Quote)),
            WorkingDirectory = data
        };
        // Let Windows PowerShell construct its module path even when launched from PowerShell 7.
        start.EnvironmentVariables.Remove("PSModulePath");
        using (var process = Process.Start(start))
        {
            process.WaitForExit();
            return process.ExitCode;
        }
    }

    private static string Value(string[] args, ref int index)
    {
        if (++index == args.Length || String.IsNullOrWhiteSpace(args[index]) || args[index].StartsWith("--", StringComparison.Ordinal))
            throw new ArgumentException("Missing value for " + args[index - 1]);
        return args[index];
    }

    private static void AddOption(List<string> args, string name, string value)
    {
        args.Add(name);
        args.Add(value);
    }

    private static string InstallSupport(string data)
    {
        Assembly assembly = typeof(WrcRecomp).Assembly;
        string location = Path.Combine(data, "support", Version + "-" + assembly.ManifestModule.ModuleVersionId.ToString("N"));
        if (Directory.Exists(location)) return location;
        string staging = location + "." + Guid.NewGuid().ToString("N");
        Directory.CreateDirectory(staging);
        try
        {
            foreach (string name in assembly.GetManifestResourceNames())
            {
                if (!name.StartsWith("support/", StringComparison.Ordinal)) continue;
                string destination = Path.GetFullPath(Path.Combine(staging, name.Substring("support/".Length)));
                if (!destination.StartsWith(staging + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase))
                    throw new IOException("Invalid launcher resource path.");
                Directory.CreateDirectory(Path.GetDirectoryName(destination));
                using (Stream source = assembly.GetManifestResourceStream(name))
                using (FileStream target = File.Create(destination)) source.CopyTo(target);
            }
            try { Directory.Move(staging, location); }
            catch (IOException) { if (!Directory.Exists(location)) throw; }
        }
        finally { if (Directory.Exists(staging)) Directory.Delete(staging, true); }
        return location;
    }

    private static string Quote(string value)
    {
        var result = new StringBuilder("\"");
        int slashes = 0;
        foreach (char character in value)
        {
            if (character == '\\') { slashes++; continue; }
            if (character == '"') result.Append('\\', slashes * 2 + 1);
            else result.Append('\\', slashes);
            result.Append(character);
            slashes = 0;
        }
        result.Append('\\', slashes * 2);
        return result.Append('"').ToString();
    }
}
