// WRC Launcher.app: a settings window for WrcRecomp.app on macOS. Package-macOS.sh compiles it with swiftc.
// Every option is a group of radio buttons. Settings live in the user defaults domain below, with the same keys and values as the
// earlier AppleScript launcher, so saved choices carry over. The launcher only builds WrcRecomp's command line; setup, caches and saves
// stay with WrcRecomp (scripts/MacRun). Play opens Terminal, which shows setup progress.
//
// WRC Launcher --print-command prints the command Play would run, with the saved settings, and exits.

import AppKit
import SwiftUI

let domain = "io.github.pipeknight.wrc-launcher"
let store = UserDefaults(suiteName: domain)!

struct Choice: Identifiable, Hashable {
    let value: String   // what is stored in the defaults (the earlier launcher's text)
    let label: String
    var id: String { value }
}

enum Options {
    static let mode = [Choice(value: "NTSC 60 Hz (game's own mode)", label: "NTSC 60 Hz (the game's own mode)"),
                       Choice(value: "PAL 50 Hz (original)", label: "PAL 50 Hz (original)")]
    static let picture = [Choice(value: "4:3", label: "4:3"),
                          Choice(value: "Wide race camera", label: "Wide race camera (16:9)")]
    static let scale = [Choice(value: "1x (native, full speed)", label: "1x native (holds 60 fps)"),
                        Choice(value: "2x", label: "2x"), Choice(value: "3x", label: "3x"), Choice(value: "4x", label: "4x"),
                        Choice(value: "Auto (2x to 1x)", label: "Auto (2x, drops to 1x when slow)")]
    static let filter = [Choice(value: "Console (as the game asks)", label: "Console (as the game asks)"),
                         Choice(value: "Anisotropic 2x", label: "Anisotropic 2x (holds 60 in heavy stages)"),
                         Choice(value: "Anisotropic 4x", label: "Anisotropic 4x"),
                         Choice(value: "Anisotropic 8x", label: "Anisotropic 8x"),
                         Choice(value: "Anisotropic 16x", label: "Anisotropic 16x")]
    static let mipmaps = [Choice(value: "Mipmaps (smooth)", label: "Mipmaps (smooth, no shimmer)"),
                          Choice(value: "Mipmaps, trilinear (smoothest, slower)", label: "Mipmaps, trilinear (smoothest, slower)"),
                          Choice(value: "Off (original)", label: "Off (original)")]
    static let look = [Choice(value: "Sharp + smooth edges", label: "Sharp + smooth edges"), Choice(value: "Sharp", label: "Sharp"),
                       Choice(value: "Crisp + smooth edges", label: "Crisp + smooth edges"), Choice(value: "Crisp", label: "Crisp"),
                       Choice(value: "Soft + smooth edges", label: "Soft + smooth edges"), Choice(value: "Soft", label: "Soft"),
                       Choice(value: "MetalFX", label: "MetalFX (experimental)"), Choice(value: "FSR 1", label: "FSR 1 (experimental)")]
    static let display = [Choice(value: "Window 4:3 (1280x960)", label: "Window 4:3 (1280 x 960)"),
                          Choice(value: "Window 16:9 (1600x900)", label: "Window 16:9 (1600 x 900)"),
                          Choice(value: "Fullscreen", label: "Fullscreen")]
}

final class Settings: ObservableObject {
    @Published var mode: String { didSet { save("mode", mode) } }
    @Published var picture: String { didSet { save("picture", picture) } }
    @Published var scale: String { didSet { save("scale", scale) } }
    @Published var filter: String { didSet { save("filter", filter) } }
    @Published var mipmaps: String { didSet { save("mipmaps", mipmaps) } }
    @Published var look: String { didSet { save("look", look) } }
    @Published var display: String { didSet { save("display", display) } }
    @Published var pnach: String { didSet { save("pnach", pnach) } }

    init() {
        func read(_ key: String, _ choices: [Choice]) -> String {
            let v = store.string(forKey: key) ?? ""
            return choices.contains { $0.value == v } ? v : choices[0].value
        }
        mode = read("mode", Options.mode)
        picture = read("picture", Options.picture)
        scale = read("scale", Options.scale)
        filter = read("filter", Options.filter)
        mipmaps = read("mipmaps", Options.mipmaps)
        look = read("look", Options.look)
        display = read("display", Options.display)
        pnach = store.string(forKey: "pnach") ?? ""
    }

    private func save(_ key: String, _ value: String) { store.set(value, forKey: key) }

    var ntsc: Bool { mode.hasPrefix("NTSC") }
    var pnachReady: Bool { FileManager.default.isReadableFile(atPath: pnach) }

    // The same arguments the AppleScript launcher passed (scripts/MacRun takes them).
    func arguments() -> [String] {
        var a: [String] = []
        if let dir = store.string(forKey: "datadir"), !dir.isEmpty { a += ["--data-dir", dir] }
        if ntsc { a += ["--ntsc-pnach", pnach] }
        if picture == "Wide race camera" { a.append("--wide-camera") }
        a += ["--render-scale", scale.hasPrefix("Auto") ? "auto" : String(scale.prefix(1))]
        if filter.hasPrefix("Anisotropic") {
            let n = filter.split(separator: " ").last.map { String($0.dropLast()) } ?? "2"
            a += ["--texture-filter", "aniso" + n]
        }
        a += ["--mipmaps", mipmaps.hasPrefix("Mipmaps, trilinear") ? "trilinear" : mipmaps.hasPrefix("Mipmaps") ? "on" : "off"]
        var word = look.hasPrefix("Crisp") ? "crisp" : look.hasPrefix("Soft") ? "soft" : "sharp"
        if look.hasSuffix("smooth edges") { word += "_edges" }
        if look == "MetalFX" { word = "metalfx" } else if look == "FSR 1" { word = "fsr1" }
        a += ["--picture-look", word, "--vsync", "on"]
        if display == "Fullscreen" { a.append("--fullscreen") }
        else { a += ["--window-size", display.hasPrefix("Window 16:9") ? "1600x900" : "1280x960"] }
        return a
    }
}

func shellQuote(_ s: String) -> String { "'" + s.replacingOccurrences(of: "'", with: "'\\''") + "'" }

// WrcRecomp.app next to this app.
func runnerPath() -> String {
    let here = URL(fileURLWithPath: Bundle.main.bundlePath).deletingLastPathComponent()
    return here.appendingPathComponent("WrcRecomp.app/Contents/MacOS/WrcRecomp").path
}

// Writes ~/Library/Caches/WrcLauncher/play.command and opens it in Terminal (a .command file needs no Automation permission).
// WRC_LAUNCHER_DRY_RUN=1 writes the file and does not open it.
func play(_ s: Settings) -> String? {
    let runner = runnerPath()
    guard FileManager.default.isExecutableFile(atPath: runner) else {
        return "WrcRecomp.app was not found. Keep WRC Launcher.app in the same folder as WrcRecomp.app."
    }
    if s.ntsc && !s.pnachReady { return "Choose your PCSX2 patch file for NTSC mode first, or pick PAL 50 Hz." }
    let caches = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0].appendingPathComponent("WrcLauncher")
    try? FileManager.default.createDirectory(at: caches, withIntermediateDirectories: true)
    let script = caches.appendingPathComponent("play.command")
    let line = "exec " + ([runner] + s.arguments()).map(shellQuote).joined(separator: " ")
    do {
        try ("#!/bin/bash\n" + line + "\n").write(to: script, atomically: true, encoding: .utf8)
        try FileManager.default.setAttributes([.posixPermissions: 0o755], ofItemAtPath: script.path)
    } catch {
        return "Could not write \(script.path): \(error.localizedDescription)"
    }
    if ProcessInfo.processInfo.environment["WRC_LAUNCHER_DRY_RUN"] == "1" { return nil }
    let p = Process()
    p.executableURL = URL(fileURLWithPath: "/usr/bin/open")
    p.arguments = ["-a", "Terminal", script.path]
    do { try p.run() } catch { return "Could not open Terminal: \(error.localizedDescription)" }
    return nil
}

struct RadioSection: View {
    let title: String
    let note: String?
    let choices: [Choice]
    @Binding var selection: String

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(title).font(.headline)
            Picker(title, selection: $selection) {
                ForEach(choices) { c in Text(c.label).tag(c.value) }
            }
            .pickerStyle(.radioGroup)
            .labelsHidden()
            if let note { Text(note).font(.caption).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true) }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

struct LauncherView: View {
    @ObservedObject var s: Settings
    @State private var message: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack(spacing: 12) {
                if let icon = NSApp?.applicationIconImage {
                    Image(nsImage: icon).resizable().frame(width: 48, height: 48)
                }
                VStack(alignment: .leading, spacing: 2) {
                    Text("WRC: Rally Evolved").font(.title2).bold()
                    Text("Choose your settings, then press Play.").foregroundStyle(.secondary)
                }
            }
            HStack(alignment: .top, spacing: 28) {
                VStack(alignment: .leading, spacing: 18) {
                    RadioSection(title: "Game mode", note: nil, choices: Options.mode, selection: $s.mode)
                    if s.ntsc {
                        VStack(alignment: .leading, spacing: 4) {
                            Text("Patch file").font(.headline)
                            HStack {
                                Text(s.pnachReady ? URL(fileURLWithPath: s.pnach).lastPathComponent : "Not chosen")
                                    .foregroundStyle(s.pnachReady ? Color.primary : Color.red)
                                    .lineLimit(1).truncationMode(.middle)
                                Spacer()
                                Button("Choose…") { choosePnach() }
                            }
                        }
                    }
                    RadioSection(title: "Picture", note: nil, choices: Options.picture, selection: $s.picture)
                    RadioSection(title: "Internal resolution", note: "Above 1x the game may run slower than full speed.",
                                 choices: Options.scale, selection: $s.scale)
                }
                .frame(width: 300)
                VStack(alignment: .leading, spacing: 18) {
                    RadioSection(title: "Texture filtering", note: nil, choices: Options.filter, selection: $s.filter)
                    RadioSection(title: "Distant textures", note: "WRC has no mipmaps; without them far gravel and snow shimmer.",
                                 choices: Options.mipmaps, selection: $s.mipmaps)
                }
                .frame(width: 300)
                VStack(alignment: .leading, spacing: 18) {
                    RadioSection(title: "Scaling to the screen", note: nil, choices: Options.look, selection: $s.look)
                    RadioSection(title: "Display", note: nil, choices: Options.display, selection: $s.display)
                }
                .frame(width: 240)
            }
            if let message { Text(message).foregroundStyle(.red) }
            HStack {
                Spacer()
                Button("Quit") { NSApp?.terminate(nil) }.keyboardShortcut(.cancelAction)
                Button("Play") {
                    if let problem = play(s) { message = problem } else { NSApp?.terminate(nil) }
                }
                .keyboardShortcut(.defaultAction)
                .disabled(s.ntsc && !s.pnachReady)
            }
        }
        .padding(24)
        .fixedSize()
    }

    func choosePnach() {
        let panel = NSOpenPanel()
        panel.title = "Your PCSX2 patch file for WRC: Rally Evolved (SCES-53247_CBBC2E7F.pnach)"
        panel.allowsOtherFileTypes = true
        panel.canChooseDirectories = false
        if panel.runModal() == .OK, let url = panel.url { s.pnach = url.path }
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate {
    var window: NSWindow?
    func applicationDidFinishLaunching(_ notification: Notification) {
        let view = NSHostingView(rootView: LauncherView(s: Settings()))
        let w = NSWindow(contentRect: NSRect(origin: .zero, size: view.fittingSize), styleMask: [.titled, .closable, .miniaturizable],
                         backing: .buffered, defer: false)
        w.title = "WRC Launcher"
        w.contentView = view
        w.center()
        w.makeKeyAndOrderFront(nil)
        window = w
        NSApp.activate(ignoringOtherApps: true)
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
}

@main
struct Main {
    static func main() {
        let args = CommandLine.arguments
        let app = NSApplication.shared
        if args.contains("--print-command") {
            let settings = Settings()
            print(([runnerPath()] + settings.arguments()).map(shellQuote).joined(separator: " "))
            return
        }
        let delegate = AppDelegate()
        app.delegate = delegate
        app.setActivationPolicy(.regular)
        app.run()
    }
}
