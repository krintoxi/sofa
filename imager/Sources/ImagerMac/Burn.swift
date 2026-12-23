import CryptoKit
import DiscRecording
import Foundation
import ImagerKit

/// The Mac's DVD burners and the discs in them, from DiscRecording (macOS's own; the drives Finder and Disk Utility
/// burn with). Reads only.
public enum BurnerList {
    public static func snapshot() -> [Burner] {
        guard let devices = DRDevice.devices() as? [DRDevice] else { return [] }
        return devices.map { d in
            burner(info: d.info() ?? [:], status: d.status() ?? [:], path: d.ioRegistryEntryPath() ?? "")
        }
    }

    /// One drive, from DiscRecording's own dictionaries (`-[DRDevice info]`, `-[DRDevice status]`).
    public static func burner(info: [AnyHashable: Any], status: [AnyHashable: Any], path: String) -> Burner {
        let vendor = (info[DRDeviceVendorNameKey] as? String ?? "").trimmingCharacters(in: .whitespaces)
        let product = (info[DRDeviceProductNameKey] as? String ?? "").trimmingCharacters(in: .whitespaces)
        let name = [vendor, product].filter { !$0.isEmpty }.joined(separator: " ")
        let caps = info[DRDeviceWriteCapabilitiesKey] as? [AnyHashable: Any] ?? [:]
        let can: (String) -> Bool = { (caps[$0] as? NSNumber)?.boolValue ?? false }
        let writesDVD = can(DRDeviceCanWriteDVDRKey) || can(DRDeviceCanWriteDVDPlusRKey) || can(DRDeviceCanWriteDVDRWKey)
            || can(DRDeviceCanWriteDVDPlusRWKey)
        var disc: Burner.Disc?
        if status[DRDeviceMediaStateKey] as? String == DRDeviceMediaStateMediaPresent,
           let media = status[DRDeviceMediaInfoKey] as? [AnyHashable: Any] {
            let type = media[DRDeviceMediaTypeKey] as? String ?? ""
            let blocks = (media[DRDeviceMediaBlocksFreeKey] as? NSNumber)?.int64Value ?? 0
            disc = Burner.Disc(type: words(type), isDVD: media[DRDeviceMediaClassKey] as? String == DRDeviceMediaClassDVD,
                               isBlank: (media[DRDeviceMediaIsBlankKey] as? NSNumber)?.boolValue ?? false,
                               freeBytes: blocks * 2048)
        }
        return Burner(id: path, name: name.isEmpty ? "DVD burner" : name, writesDVD: writesDVD, disc: disc)
    }

    /// DiscRecording's media type, as it's printed on the disc.
    static func words(_ type: String) -> String {
        let names: [String: String] = [
            DRDeviceMediaTypeDVDR: "DVD-R", DRDeviceMediaTypeDVDPlusR: "DVD+R", DRDeviceMediaTypeDVDRW: "DVD-RW",
            DRDeviceMediaTypeDVDPlusRW: "DVD+RW", DRDeviceMediaTypeDVDRDualLayer: "DVD-R DL",
            DRDeviceMediaTypeDVDPlusRDoubleLayer: "DVD+R DL", DRDeviceMediaTypeDVDRAM: "DVD-RAM",
            DRDeviceMediaTypeDVDROM: "DVD-ROM", DRDeviceMediaTypeCDR: "CD-R", DRDeviceMediaTypeCDRW: "CD-RW",
            DRDeviceMediaTypeCDROM: "CD",
        ]
        return names[type] ?? (type.isEmpty ? "disc" : type)
    }
}

/// One DVD burned, start to finish:
///
/// 1. Look at the burner again: it must be the one chosen, with a blank DVD big enough in it.
/// 2. Download the disc's file (the list's `.iso`) to EdgeFlash's cache, and check its size and SHA-256 against
///    the list; one already there and right isn't downloaded again.
/// 3. Burn it with macOS's own `hdiutil burn` (that drive only, the file as it is, no partition map added), which reads
///    the disc back and checks it against the file, then ejects it.
public final class BurnJob: @unchecked Sendable {     // its state is behind `lock`
    public enum Stage: Equatable {
        case checking
        case downloading(done: Int64, total: Int64)
        case checkingDownload
        case burning(Double?)
        case verifying(Double?)
        case done
    }

    public let card: Card
    public let burner: Burner
    private let makeSource: () throws -> PackedSource
    /// The burner as it is now (DiscRecording in the app; tests give their own).
    var find: (String) -> Burner? = { id in BurnerList.snapshot().first { $0.id == id } }
    /// macOS's hdiutil (tests: a stand-in, SOFA_IMAGER_HDIUTIL).
    var hdiutil = URL(fileURLWithPath: ProcessInfo.processInfo.environment["SOFA_IMAGER_HDIUTIL"] ?? "/usr/bin/hdiutil")
    let cache: URL
    private let lock = NSLock()
    private var cancelled = false
    private var source: PackedSource?
    private var process: Process?

    /// An ISO already on this Mac (a Windows ISO, or one of the owner's own) is burned where it is: nothing is
    /// downloaded or copied, and hdiutil reads the disc back against that very file.
    let inPlace: Bool

    public init(card: Card, burner: Burner, cache: URL = BurnJob.defaultCache, source: @escaping () throws -> PackedSource) {
        self.card = card
        self.burner = burner
        self.cache = cache
        makeSource = source
        inPlace = false
    }

    /// An ISO on this Mac, burned as it is (Windows 7, 8.1 and 10 ISOs are made for DVDs: the disc starts Setup).
    public init(iso: URL, title: String, burner: Burner) {
        let size = ((try? FileManager.default.attributesOfItem(atPath: iso.path))?[.size] as? NSNumber)?.int64Value ?? 0
        card = Card(name: title, summary: "", url: iso, downloadSize: size, extractSize: size, extractSHA256: "",
                    releaseDate: "", website: nil)
        self.burner = burner
        cache = BurnJob.defaultCache
        makeSource = { throw BurnError.download("nothing to download") }
        inPlace = true
    }

    public static var defaultCache: URL {
        FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0].appendingPathComponent("SofaBoxImager")   // the name before EdgeFlash: kept, so a download already made is used
    }

    /// How long a burned disc's file is kept, for burning another: a week.
    public static let keepFor: TimeInterval = 7 * 24 * 3600

    /// Clears the cache of what EdgeFlash put there: half-made downloads (`.part`) and disc files (`.iso`) last used
    /// more than `olderThan` seconds ago. Anything else in the folder is left alone. The app does it each time it opens,
    /// so a disc burned once doesn't take 1.5 GB for good.
    public static func tidy(_ cache: URL = BurnJob.defaultCache, keeping name: String? = nil,
                            olderThan age: TimeInterval = BurnJob.keepFor, now: Date = Date()) {
        let keys: [URLResourceKey] = [.contentModificationDateKey, .isRegularFileKey]
        for f in (try? FileManager.default.contentsOfDirectory(at: cache, includingPropertiesForKeys: keys)) ?? [] {
            let kind = f.pathExtension.lowercased()
            guard kind == "part" || kind == "iso", f.lastPathComponent != name,
                  let v = try? f.resourceValues(forKeys: Set(keys)), v.isRegularFile == true else { continue }
            if kind == "part" || now.timeIntervalSince(v.contentModificationDate ?? .distantPast) >= age {
                try? FileManager.default.removeItem(at: f)
            }
        }
    }

    public func cancel() {
        lock.lock()
        cancelled = true
        let s = source
        let p = process
        lock.unlock()
        s?.cancel()
        if let p, p.isRunning { p.terminate() }
    }

    private var isCancelled: Bool {
        lock.lock()
        defer { lock.unlock() }
        return cancelled
    }

    /// Runs the whole job on the calling thread (not the main one). `stage` is called on that thread.
    public func run(stage: @escaping (Stage) -> Void) throws {
        stage(.checking)
        guard let now = find(burner.id) else { throw BurnError.gone }
        if let why = now.refusal(needs: card.extractSize) { throw BurnError.refused(why) }
        let awake = SleepGuard(reason: "Burning a DVD with EdgeFlash")
        defer { awake.release() }
        let file = inPlace ? try unchanged() : try download(stage)
        if isCancelled { throw BurnError.cancelled }
        guard find(burner.id) != nil else { throw BurnError.gone }
        try burn(file, stage)
        stage(.done)
    }

    /// The ISO chosen on this Mac, still there and still the size it was when chosen.
    func unchanged() throws -> URL {
        let now = ((try? FileManager.default.attributesOfItem(atPath: card.url.path))?[.size] as? NSNumber)?.int64Value
        guard let n = now else { throw BurnError.refused("the ISO isn't there any more.") }
        guard n == card.extractSize, n > 0 else { throw BurnError.refused("the ISO changed since you chose it: choose it again.") }
        return card.url
    }

    /// The file, in the cache: the one there when it's right, or downloaded and checked.
    func download(_ stage: (Stage) -> Void) throws -> URL {
        try FileManager.default.createDirectory(at: cache, withIntermediateDirectories: true)
        let name = card.url.lastPathComponent
        let file = cache.appendingPathComponent(name)
        // Only the disc being burned is kept (they're 1.5 GB each).
        Self.tidy(cache, keeping: name, olderThan: 0)
        if let size = (try? FileManager.default.attributesOfItem(atPath: file.path))?[.size] as? Int64, size == card.extractSize {
            stage(.checkingDownload)
            if try Self.sha256(of: file, cancelled: { self.isCancelled }) == card.extractSHA256.lowercased() {
                try? FileManager.default.setAttributes([.modificationDate: Date()], ofItemAtPath: file.path)   // used today
                return file
            }
        }
        try? FileManager.default.removeItem(at: file)
        let partial = file.appendingPathExtension("part")
        try? FileManager.default.removeItem(at: partial)
        FileManager.default.createFile(atPath: partial.path, contents: nil)
        let out = try FileHandle(forWritingTo: partial)
        // Stopped, failed or not the list's: what came so far goes. (Once it's right it has been moved, and isn't there.)
        defer {
            try? out.close()
            try? FileManager.default.removeItem(at: partial)
        }
        let src: PackedSource
        do { src = try makeSource() } catch { throw BurnError.download(plainWords(error)) }
        lock.lock()
        source = src
        lock.unlock()
        var hasher = SHA256()
        var got: Int64 = 0
        var last = Date.distantPast
        while true {
            if isCancelled { throw BurnError.cancelled }
            let chunk: Data?
            do { chunk = try src.next() } catch {
                if isCancelled { throw BurnError.cancelled }
                throw BurnError.download(plainWords(error))
            }
            guard let data = chunk else { break }
            try out.write(contentsOf: data)
            hasher.update(data: data)
            got += Int64(data.count)
            if got > card.extractSize { throw BurnError.wrongDownload }
            if Date().timeIntervalSince(last) > 0.1 {
                stage(.downloading(done: got, total: card.extractSize))
                last = Date()
            }
        }
        stage(.downloading(done: got, total: card.extractSize))
        stage(.checkingDownload)
        let sha = hasher.finalize().map { String(format: "%02x", $0) }.joined()
        guard got == card.extractSize, sha == card.extractSHA256.lowercased() else {
            throw BurnError.wrongDownload
        }
        try out.close()
        try FileManager.default.moveItem(at: partial, to: file)
        return file
    }

    /// `hdiutil burn` on the chosen drive, followed by its -puppetstrings lines.
    func burn(_ file: URL, _ stage: @escaping (Stage) -> Void) throws {
        let p = Process()
        p.executableURL = hdiutil
        p.arguments = Self.burnArguments(file: file, device: burner.id)
        let pipe = Pipe()
        p.standardOutput = pipe
        p.standardError = pipe
        lock.lock()
        if cancelled { lock.unlock(); throw BurnError.cancelled }
        process = p
        lock.unlock()
        try p.run()
        var verifying = false
        var said: [String] = []
        var buffer = Data()
        let handle = pipe.fileHandleForReading
        while true {
            let data = handle.availableData
            if data.isEmpty { break }
            buffer.append(data)
            while let nl = buffer.firstIndex(of: 0x0A) {
                let line = String(decoding: buffer[buffer.startIndex..<nl], as: UTF8.self)
                buffer.removeSubrange(buffer.startIndex...nl)
                switch BurnOutput.parse(line) {
                case .percent(let f): stage(verifying ? .verifying(f) : .burning(f))
                case .message(let m):
                    said.append(m)
                    if BurnOutput.isVerifying(m) { verifying = true; stage(.verifying(nil)) }
                case .other(let o): if !o.isEmpty { said.append(o) }
                }
            }
        }
        p.waitUntilExit()
        if isCancelled { throw BurnError.cancelled }
        guard p.terminationStatus == 0 else {
            throw BurnError.burn(said.suffix(3).joined(separator: " ").isEmpty ? "hdiutil stopped (\(p.terminationStatus))."
                                 : said.suffix(3).joined(separator: " "))
        }
    }

    /// That drive only; the file burned as it is (it has its own partition map, for a USB stick); read back and checked
    /// against the file; then out of the drive.
    public static func burnArguments(file: URL, device: String) -> [String] {
        ["burn", file.path, "-device", device, "-noaddpmap", "-nooptimizeimage", "-verifyburn", "-eject", "-puppetstrings"]
    }

    static func sha256(of file: URL, cancelled: () -> Bool) throws -> String {
        let h = try FileHandle(forReadingFrom: file)
        defer { try? h.close() }
        var hasher = SHA256()
        while let data = try h.read(upToCount: 4 << 20), !data.isEmpty {
            if cancelled() { throw BurnError.cancelled }
            hasher.update(data: data)
        }
        return hasher.finalize().map { String(format: "%02x", $0) }.joined()
    }
}
