import AppKit
import ImagerKit
import ImagerMac
import SwiftUI

/// `--ours`, `--versions`, `--disks`, `--systems` and `--inspect FILE` print what the app would show and exit, without a window (for checking a build, and for
/// "why isn't my card offered?"). They read only. Anything else opens the app.
@main
enum Main {
    static func main() {
        let args = CommandLine.arguments
        if let i = args.firstIndex(of: "--inspect"), i + 1 < args.count {
            exit(Report.inspect(URL(fileURLWithPath: (args[i + 1] as NSString).expandingTildeInPath)))
        }
        if args.contains("--ours") { print(OurSystems.report()); exit(0) }
        if args.contains("--systems") { exit(Report.systems()) }
        if args.contains("--versions") || args.contains("--disks") {
            exit(Report.run(versions: args.contains("--versions"), disks: args.contains("--disks")))
        }
        EdgeFlashApp.main()
    }
}

/// EdgeFlash: one window, one path. Pick the version, pick the card, confirm, write, check, eject.
struct EdgeFlashApp: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) var delegate
    @StateObject private var model = ImagerModel()

    var body: some Scene {
        Window("EdgeFlash", id: "main") {
            ContentView()
                .environmentObject(model)
                .tint(Color.amber)
                .onAppear { delegate.model = model }
        }
        .windowStyle(.hiddenTitleBar)
        .windowResizability(.contentMinSize)
        .commands {
            CommandGroup(replacing: .newItem) {}
            CommandGroup(replacing: .help) {
                Button("EdgeFlash Guide") {
                    NSWorkspace.shared.open(URL(string: "https://github.com/krintoxi/sofa/blob/main/imager/README.md")!)
                }
                Button("Sofa Box Guide") {
                    NSWorkspace.shared.open(URL(string: "https://github.com/krintoxi/sofa/blob/main/deploy/sofa-box/README.md")!)
                }
            }
        }
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate {
    weak var model: ImagerModel?

    func applicationDidFinishLaunching(_ notification: Notification) {
        // Run straight from `swift run` (no bundle), it would otherwise have no Dock icon or menu bar.
        NSApp.setActivationPolicy(.regular)
        NSApp.activate(ignoringOtherApps: true)
        // Another copy of the app may be burning from the cache right now: then it's left for next time.
        let copies = Bundle.main.bundleIdentifier.map { NSRunningApplication.runningApplications(withBundleIdentifier: $0).count } ?? 0
        if copies == 1 { DispatchQueue.global(qos: .utility).async { BurnJob.tidy() } }
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }

    /// Quitting mid-write leaves a blank card: ask first.
    @MainActor
    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        guard let model, model.isWriting else { return .terminateNow }
        let alert = NSAlert()
        alert.messageText = "A card is being written"
        alert.informativeText = "If you quit now, the card is left blank and needs writing again."
        alert.addButton(withTitle: "Keep Writing")
        alert.addButton(withTitle: "Stop and Quit")
        alert.alertStyle = .warning
        guard alert.runModal() == .alertSecondButtonReturn else { return .terminateCancel }
        model.cancel()
        // Give the writer a moment to blank the card's first megabyte.
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) { NSApp.reply(toApplicationShouldTerminate: true) }
        return .terminateLater
    }
}
