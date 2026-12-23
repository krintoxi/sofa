import Foundation
import ImagerKit

#if os(Linux)
import Glibc
import ImagerLinux

/// `--write WHAT --to /dev/sdX [--yes]`: finds what's written, checks the disk, asks, and writes it. The exit status is
/// 0 when the disk was written and read back right, 2 when the line isn't one it understands, 130 when stopped.
func writeDisk(_ args: [String]) -> Int32 {
    var what: String?, to: String?, yes = false, options = WindowsOptions()
    var i = 0
    // Every word is accounted for: a mistyped flag stops here instead of being passed over on the way to erasing a disk.
    func value() -> String? {
        i += 1
        return i < args.count && !args[i].hasPrefix("--") ? args[i] : nil
    }
    while i < args.count {
        let flag = args[i]
        var ok = true
        switch flag {
        case "--write": ok = what == nil; what = value(); ok = ok && what != nil
        case "--to": ok = to == nil; to = value(); ok = ok && to != nil
        case "--yes": yes = true
        case "--windows11-skip-checks": options.skipHardwareChecks = true
        case "--windows11-account": options.localAccount = value(); ok = options.localAccount != nil
        case "--for", "--list", "--edgeventure-os-list": ok = value() != nil          // read by CommandLineChoices
        default:
            print("Not something --write knows: \(flag). Nothing was written.")
            return 2
        }
        if !ok { print("\(flag) needs one thing after it, once. Nothing was written."); return 2 }
        i += 1
    }
    guard let what, let to else {
        print("Say what and where: sudo edgeflash --write WHAT --to /dev/sdX (edgeflash --disks lists them). Nothing was written.")
        return 2
    }

    let system = RealLinuxDisks()
    do {
        // The disk first: it's quick, and what's fetched may not be.
        guard let real = realpath(to, nil) else { throw LinuxDiskError.gone(to) }
        let path = String(cString: real)
        free(real)
        guard let disk = system.disks().first(where: { $0.devicePath == path }) else {
            print("\(to) isn't a whole disk (edgeflash --disks lists them). Nothing was written.")
            return 1
        }
        let early = LinuxDiskPolicy.refusals(for: disk, needs: 1)
        if !early.isEmpty { throw LinuxDiskError.refused(early) }
        if !RealLinuxDisks.isAdministrator { throw LinuxDiskError.notAdministrator }

        let request = try WriteRequest.find(what, choices: choices, options: options)
        let files = request.file.map { [$0] } ?? []
        let why = LinuxDiskPolicy.refusals(for: disk, needs: request.needs, files: files)
        if !why.isEmpty { throw LinuxDiskError.refused(why) }

        print("\(request.title)")
        print("  goes on \(disk.devicePath): \(disk.displayName), \(ByteSize.text(disk.sizeBytes)), \(disk.connectionName)"
              + (disk.contents.isEmpty ? "" : ", \(disk.contents)"))
        if !yes {
            guard isatty(STDIN_FILENO) == 1 else {
                print("Nobody to ask here: add --yes to write without asking. Nothing was written.")
                return 2
            }
            print("Everything on it is erased. Type \(disk.name) to write it: ", terminator: "")
            fflush(stdout)
            guard readLine()?.trimmingCharacters(in: .whitespaces) == disk.name else {
                print("Nothing was written.")
                return 1
            }
        }

        let job = LinuxWriteJob(disk: disk, needs: request.needs, files: files, system: system) {
            try request.plan($0.sizeBytes, $0.blockSize)
        }
        // Ctrl-C (or a closed terminal) stops it the clean way, leaving the disk blank; a second one leaves at once.
        var stops: [DispatchSourceSignal] = []
        let presses = Presses()
        for s in [SIGINT, SIGTERM, SIGHUP] {
            signal(s, SIG_IGN)
            let source = DispatchSource.makeSignalSource(signal: s, queue: .global())
            source.setEventHandler {
                if presses.next() > 1 { _exit(130) }
                job.cancel()
            }
            source.resume()
            stops.append(source)
        }
        signal(SIGPIPE, SIG_IGN)
        defer { stops.forEach { $0.cancel() } }

        let progress = ProgressLine()
        do {
            let sha = try job.run { progress.show($0) }
            progress.end()
            print("Written and read back: every byte is right. SHA-256 \(sha)")
        } catch {
            progress.end()
            throw error
        }
        print(progress.ejected ? "Ejected: you can take it out."
              : "You can take it out once its light is still. If your desktop has opened it, eject it there first.")
        return 0
    } catch {
        print(ErrorWords.plain(error))
        if case WriteError.cancelled = error { return 130 }
        if case LinuxDiskError.stoppedBefore = error { return 130 }
        return 1
    }
}

final class Presses: @unchecked Sendable {
    private let lock = NSLock()
    private var n = 0
    func next() -> Int {
        lock.lock()
        defer { lock.unlock() }
        n += 1
        return n
    }
}

/// How far it is: one line rewritten in place on a terminal, a line every tenth of the way anywhere else.
final class ProgressLine {
    private let terminal = isatty(STDOUT_FILENO) == 1
    private var phase: WriteProgress.Phase?
    private var began = Date()
    private var last = Date.distantPast
    private var tenth = -1
    private var width = 0
    private(set) var ejected = false

    func show(_ stage: LinuxWriteJob.Stage) {
        switch stage {
        case .preparing, .unmounting: break
        case .done(let e): ejected = e
        case .writing(let p):
            if p.phase != phase {
                end()
                phase = p.phase
                began = Date()
                tenth = -1
                last = .distantPast
            }
            if p.phase == .finishing { line("Finishing"); return }
            let now = Date()
            let t = Int(p.fraction * 10)
            guard terminal ? (now.timeIntervalSince(last) >= 0.2 || p.done == p.total) : t > tenth else { return }
            tenth = t
            last = now
            let seconds = now.timeIntervalSince(began)
            var s = "\(p.phase == .verifying ? "Checking" : "Writing")  \(Int(p.fraction * 100))%  "
                + "\(ByteSize.text(p.done)) of \(ByteSize.text(p.total))"
            if seconds > 1, p.done > 0 {
                let rate = Double(p.done) / seconds
                let left = Int(Double(p.total - p.done) / rate)
                s += "  \(ByteSize.text(Int64(rate)))/s" + (left > 0 ? "  \(left / 60):\(left % 60 < 10 ? "0" : "")\(left % 60) left" : "")
            }
            line(s)
        }
    }

    private func line(_ s: String) {
        if terminal {
            print("\r" + s + String(repeating: " ", count: max(0, width - s.count)), terminator: "")
            fflush(stdout)
            width = s.count
        } else {
            print(s)
        }
    }

    func end() {
        if terminal, width > 0 { print("") }
        width = 0
    }
}
#else
let notHere = "Listing and writing disks isn't in EdgeFlash \(EdgeFlashInfo.version)'s command line on this system: "
    + "on a Mac the EdgeFlash app does both, on Linux edgeflash does."
#endif
