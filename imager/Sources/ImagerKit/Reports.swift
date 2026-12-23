import Foundation
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif

/// EdgeFlash's version, the same as `imager/VERSION` (a test checks they agree). The Mac app reads its own from its
/// bundle; the program for Windows and Linux has only this.
public enum EdgeFlashInfo {
    public static let version = "0.8.0"
    public static var userAgent: String { "EdgeFlash/\(version)" }
}

/// What the command line asked for, read the same way on every system: `--list FILE-or-URL` (or SOFA_BOX_IMAGER_LIST),
/// `--for pi|pc|dvd|edgeventure-os|...`, `--edgeventure-os-list FILE-or-URL` (or EDGEVENTURE_OS_IMAGER_LIST).
public struct CommandLineChoices: Equatable {
    /// Sofa Box OS's list: ours on GitHub unless another is given.
    public var listURL: URL
    /// Who the Sofa Box OS versions are for: a Raspberry Pi unless `--for` says a PC or a DVD.
    public var target: CardTarget
    /// What `--for` said, as given ("edgeventure-os", "linux"...), for choices beyond Sofa Box OS's.
    public var forWord: String?
    /// EdgeVenture OS's list, only when one is given.
    public var osListURL: URL?

    public init(_ args: [String], environment: [String: String]) {
        func value(_ flag: String) -> String? {
            guard let i = args.firstIndex(of: flag), i + 1 < args.count else { return nil }
            return args[i + 1]
        }
        listURL = Self.url(value("--list") ?? environment["SOFA_BOX_IMAGER_LIST"]) ?? CardListSource.defaultURL
        forWord = value("--for")
        target = forWord.flatMap { CardTarget.named($0) } ?? .raspberryPi
        osListURL = Self.url(value("--edgeventure-os-list") ?? environment["EDGEVENTURE_OS_IMAGER_LIST"])
    }

    /// This process's own.
    public static var current: CommandLineChoices {
        CommandLineChoices(CommandLine.arguments, environment: ProcessInfo.processInfo.environment)
    }

    /// `--for edgeventure-os` (or one of its other spellings).
    public var wantsEdgeVentureOS: Bool {
        ["edgeventure-os", "edgeventureos", "edgeventure", "evos"].contains(forWord?.lowercased() ?? "")
    }

    /// A web address as it is, anything else a file on this computer.
    static func url(_ given: String?) -> URL? {
        guard let g = given, !g.isEmpty else { return nil }
        if g.contains("://") { return URL(string: g) }
        return fileURL(g)
    }

    /// A file on this computer (a leading ~ is the home folder).
    public static func fileURL(_ path: String) -> URL {
        if path == "~" || path.hasPrefix("~/") {
            let home = FileManager.default.homeDirectoryForCurrentUser.path
            return URL(fileURLWithPath: home + path.dropFirst())
        }
        return URL(fileURLWithPath: path)
    }
}

/// What went wrong, in the words the owner reads, for every error the core throws (nil for any other).
public enum ErrorWords {
    public static func text(_ error: Error) -> String? {
        switch error {
        case let e as WriteError: return e.description
        case let e as DownloadError: return e.description
        case let e as XZError: return e.description
        case let e as CardListError: return e.description
        case let e as BurnError: return e.description
        case let e as CatalogError: return e.description
        case let e as UDFError: return e.description
        case let e as WIMError: return e.description
        case let e as FATError: return e.description
        case let e as WindowsStickError: return e.description
        case let e as WindowsMedia.DetectError: return e.description
        case let e as ReadError: return e.description
        case let e as TestBuildError: return e.description
        case let e as EdgeVentureOSError: return e.description
        #if !os(Windows)
        case let e as LinuxDiskError: return e.description
        case let e as WriteRequest.Problem: return e.description
        #endif
        default: return nil
        }
    }

    public static func plain(_ error: Error) -> String { text(error) ?? error.localizedDescription }
}

/// A result handed from a task to the thread waiting for it.
final class ResultBox<T>: @unchecked Sendable { var result: Result<T, Error>? }

/// The reports EdgeFlash prints without a window: `--ours`, `--versions`, `--inspect FILE` and `--systems`. The same
/// code in the Mac app and in the program for Windows and Linux. They read only: no disk is opened, nothing is written.
/// Each writes its lines to `out` and returns the exit status (0, or 1 when something it was asked about failed).
public enum Reports {
    /// Waits for `work` on another task (these are command line reports, with nothing else to do meanwhile).
    public static func wait<T>(_ work: @escaping @Sendable () async throws -> T) -> Result<T, Error> {
        let box = ResultBox<T>()
        let done = DispatchSemaphore(value: 0)
        Task.detached {
            do { box.result = .success(try await work()) } catch { box.result = .failure(error) }
            done.signal()
        }
        done.wait()
        return box.result!
    }

    /// A list's bytes: a file on this computer, or over HTTPS.
    public static func fetchList(_ url: URL, userAgent: String = EdgeFlashInfo.userAgent) async throws -> Data {
        if url.isFileURL { return try Data(contentsOf: url) }
        var req = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 30)
        req.setValue(userAgent, forHTTPHeaderField: "User-Agent")
        let (data, resp) = try await URLSession.shared.data(for: req)
        if let code = (resp as? HTTPURLResponse)?.statusCode, code != 200 { throw DownloadError.http(code) }
        return data
    }

    /// Sofa Box OS's list for `target`, fetched and read.
    public static func sofaBoxList(_ url: URL, for target: CardTarget,
                                   userAgent: String = EdgeFlashInfo.userAgent) -> Result<CardList, Error> {
        wait { try CardListParser.parse(try await fetchList(url, userAgent: userAgent), for: target,
                                        allowLocalFiles: url.isFileURL) }
    }

    /// `--versions`: Sofa Box OS's versions for `target` in the list from `url`.
    public static func versions(_ result: Result<CardList, Error>, from url: URL, target: CardTarget,
                                out: (String) -> Void) -> Int32 {
        switch result {
        case .success(let list):
            out("Sofa Box OS versions \(target == .dvd ? "on a DVD" : target == .pc ? "for a PC" : "for a Raspberry Pi"), from \(url.absoluteString):")
            for c in list.all {
                let mark = c == list.newest ? "newest " : (list.earlier.contains(c) ? "earlier" : "       ")
                out("  \(mark)  \(c.name)  \(c.releaseDate)  \(ByteSize.text(c.downloadSize)) download, "
                    + "\(ByteSize.text(c.extractSize)) on the \(target.word)  \(c.url.absoluteString)")
            }
            for s in list.skipped { out("  left out: \(s)") }
            return 0
        case .failure(let error):
            out("Couldn't get the list of versions from \(url.absoluteString): \(ErrorWords.plain(error))")
            return 1
        }
    }

    /// `--versions --for edgeventure-os`: the entries of the list given, or that there is none yet.
    public static func edgeVentureOSVersions(_ url: URL?, userAgent: String = EdgeFlashInfo.userAgent,
                                             out: (String) -> Void) -> Int32 {
        guard let url else {
            out("EdgeVenture OS has no list yet: it's written from its image file (choose it in the window; --inspect FILE says what a file is).")
            return 0
        }
        let result = wait { try EdgeVentureOSList.parse(try await fetchList(url, userAgent: userAgent),
                                                        allowLocalFiles: url.isFileURL) }
        guard case .success(let list) = result else {
            if case .failure(let error) = result {
                out("Couldn't get the list of EdgeVenture OS images from \(url.absoluteString): \(ErrorWords.plain(error))")
            }
            return 1
        }
        out("EdgeVenture OS images, from \(url.absoluteString):")
        for c in list.all {
            out("  \(c.name)  \(c.releaseDate)  \(ByteSize.text(c.downloadSize)) download, "
                + "\(ByteSize.text(c.extractSize)) on the stick  \(c.url.absoluteString)")
        }
        for s in list.skipped { out("  left out: \(s)") }
        return 0
    }

    /// `--inspect FILE`: what EdgeFlash makes of an image file, and for a Windows ISO the stick it would make.
    public static func inspect(_ url: URL, out: (String) -> Void) -> Int32 {
        do {
            let file = try FileRandomAccess(url: url)
            out("\(url.path): \(ByteSize.text(file.size))")
            // A test build is never written: said first, whatever else the file is.
            try TestBuild.refuse(url.lastPathComponent)
            let kind = try ImageInspector.inspect(file, name: url.lastPathComponent)
            out("  \(kind.summary)")
            if kind.writtenWhole {
                do {
                    out("  \(try EdgeVentureOS.read(file, name: url.lastPathComponent).summary)")
                } catch EdgeVentureOSError.notOurs {
                } catch {
                    out("  \(ErrorWords.plain(error))")
                    return 1
                }
            }
            guard case .windows(let w) = kind else { return kind == .unknown || kind == .discOnly ? 1 : 0 }
            out("  \(w.starts)")
            out("  editions: \(w.editions.joined(separator: ", "))")
            out("  \(w.installPath): \(ByteSize.text(w.installBytes))\(w.installIsSolid ? " (solid, ESD)" : "")"
                + (w.needsSplit ? ", split into .swm parts for FAT32" : ""))
            out("  BOOTMGR \(ByteSize.text(w.bootmgrBytes)), UEFI loader: \(w.uefi)")
            if let why = w.refusal { out("  can't make a stick: \(why)"); return 1 }
            let size = max(Int64(16_000_000_000), w.stickBytesNeeded)
            let start = Date()
            let (stick, _) = try WindowsStick.build(iso: file, diskBytes: size, sectorBytes: 512)
            out("  on a \(ByteSize.text(size)) stick: FAT32, \(stick.clusterBytes / 1024) KB clusters, "
                + "\(stick.usedClusters) of \(stick.clusters) used, \(ByteSize.text(stick.layout.length)) written, "
                + "BOOTMGR at sector \(stick.loader.map { "\($0.sector), \($0.count) sectors" } ?? "none") "
                + "(planned in \(String(format: "%.1f", Date().timeIntervalSince(start))) s)")
            out("  needs a stick of \(ByteSize.text(w.stickBytesNeeded)) or more")
            return 0
        } catch {
            out("  \(ErrorWords.plain(error))")
            return 1
        }
    }

    /// `--systems`: the other systems' newest releases, as found on their own sites now.
    public static func systems(with fetcher: CatalogFetcher = URLSessionFetcher(userAgent: EdgeFlashInfo.userAgent),
                               out: (String) -> Void) -> Int32 {
        let lines = wait { () async -> ([String], Bool) in
            var lines: [String] = []
            var failed = false
            for e in Catalog.entries {
                do {
                    let c = try await CatalogResolver.resolve(e, with: fetcher)
                    lines.append("  \(c.name)  \(ByteSize.text(c.extractSize))  sha256 \(c.extractSHA256)  \(c.url.absoluteString)")
                } catch {
                    lines.append("  \(e.name): \(ErrorWords.plain(error))")
                    failed = true
                }
            }
            return (lines, failed)
        }
        guard case .success(let (found, failed)) = lines else { return 1 }
        out("Other systems, from each project's own site:")
        found.forEach(out)
        return failed ? 1 : 0
    }

    #if !os(Windows)
    /// `--disks` on Linux: the disks it would write, and the others with why not. Loop devices and the like, and card
    /// readers with nothing in them, only as a count.
    public static func linuxDisks(_ disks: [LinuxDisk], needs: Int64 = 1, out: (String) -> Void) -> Int32 {
        out(needs > 1 ? "Disks (it must hold \(ByteSize.text(needs))):" : "Disks (the size needed is checked when something is written):")
        var offered = 0, virtual = 0, empty = 0
        func say(_ mark: String, _ d: LinuxDisk) {
            out("  \(mark)  \(d.devicePath)  \(d.displayName)  \(ByteSize.text(d.sizeBytes))  \(d.connectionName)"
                + (d.contents.isEmpty ? "" : "  \(d.contents)"))
        }
        let judged = disks.map { ($0, LinuxDiskPolicy.refusals(for: $0, needs: needs)) }
        for (d, why) in judged where why.isEmpty { say("OFFERED", d); offered += 1 }
        for (d, why) in judged where !why.isEmpty {
            if d.connection == .virtual { virtual += 1; continue }
            if d.sizeBytes <= 0 { empty += 1; continue }
            say("refused", d)
            for w in why { out("             \(w.text)") }
        }
        if empty > 0 { out("  \(empty) with no card in \(empty == 1 ? "it" : "them").") }
        if virtual > 0 { out("  \(virtual) left out that \(virtual == 1 ? "isn't a disk of its own" : "aren't disks of their own") (loop devices and the like).") }
        if offered == 0 { out("  Nothing to write: put an SD card or a USB stick in.") }
        return 0
    }
    #endif
}
