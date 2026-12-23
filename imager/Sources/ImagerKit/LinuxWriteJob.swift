#if !os(Windows)
import Foundation

/// A disk opened for writing by EdgeFlash alone, with what it says about itself.
public protocol OpenLinuxDisk: AnyObject {
    var device: BlockDevice { get }
    var sizeBytes: Int64 { get }
    var blockSize: Int { get }
    /// "8:16"
    var number: String { get }
    /// The kernel's count for this very disk (nil before Linux 5.15).
    var sequence: UInt64? { get }
    /// Lets go of the medium, so nothing mounts what was just written. False when the reader can't.
    func eject() -> Bool
    func close()
}

/// The system's side of a write: `ImagerLinux` does it for real, the tests stand in for it.
public protocol LinuxDiskSystem {
    func disks() -> [LinuxDisk]
    /// Unmounts what's mounted there, never by force: something using it stops the write.
    func unmount(_ mountPoint: String) throws
    /// Opens it for reading and writing, for no one else meanwhile: the kernel refuses when any part of it is mounted or
    /// otherwise held, and refuses mounts from it until it's closed.
    func open(_ disk: LinuxDisk) throws -> OpenLinuxDisk
}

public enum LinuxDiskError: Error, Equatable, CustomStringConvertible {
    case gone(String)
    case notTheSameDisk
    case refused([LinuxDiskRefusal])
    case notAdministrator
    case unmountFailed(String, Int32)
    case inUse
    case openFailed(Int32)
    case stoppedBefore

    public var description: String {
        switch self {
        case .gone(let name): return "Nothing was written: there's no \(name) any more."
        case .notTheSameDisk: return "Nothing was written: the disk changed since you chose it. Choose it again."
        case .refused(let why):
            return "Nothing was written: EdgeFlash won't write this disk. " + why.map { $0.text }.joined(separator: " ")
        case .notAdministrator:
            return "Nothing was written: writing a disk needs an administrator. Run the same line with sudo in front of it."
        case .unmountFailed(let at, let code):
            return "Nothing was written: \(at) couldn't be unmounted (\(FileIO.words(for: code))). Close anything using it, then try again."
        case .inUse: return "Nothing was written: something on this computer is still using the disk. Close it, then try again."
        case .stoppedBefore: return "Stopped. Nothing was written."
        case .openFailed(let code): return "Nothing was written: the disk couldn't be opened (\(FileIO.words(for: code)))."
        }
    }
}

/// One disk written on Linux, start to finish, in the Mac's order (`WriteJob`):
///
/// 1. Look at the disk again: it must be the very disk confirmed, and `LinuxDiskPolicy` must still allow it.
/// 2. Make the plan (what goes on it), for this disk's size.
/// 3. Unmount what's on it.
/// 4. Open it for EdgeFlash alone, past the system's cache, and check that what opened is what was confirmed.
/// 5. Write and read back (`CardPipeline`): the first megabyte last, every byte checked.
/// 6. Eject, where the reader can.
public final class LinuxWriteJob: @unchecked Sendable {       // its state is behind `lock`
    public enum Stage: Equatable {
        case preparing
        case unmounting
        case writing(WriteProgress)
        /// Written and checked; whether the medium was ejected.
        case done(ejected: Bool)
    }

    public let confirmed: LinuxDisk
    public let needs: Int64
    /// Files that must not be on the disk: the image being written.
    public let files: [String]
    private let system: LinuxDiskSystem
    private let makePlan: (LinuxDisk) throws -> WritePlan
    private let lock = NSLock()
    private var cancelled = false
    private var source: PackedSource?

    public init(disk: LinuxDisk, needs: Int64, files: [String] = [], system: LinuxDiskSystem,
                plan: @escaping (LinuxDisk) throws -> WritePlan) {
        confirmed = disk
        self.needs = needs
        self.files = files
        self.system = system
        makePlan = plan
    }

    public func cancel() {
        lock.lock()
        cancelled = true
        let s = source
        lock.unlock()
        s?.cancel()
    }

    private var isCancelled: Bool {
        lock.lock()
        defer { lock.unlock() }
        return cancelled
    }

    /// Returns the SHA-256 the disk read back as.
    @discardableResult
    public func run(stage: @escaping (Stage) -> Void) throws -> String {
        guard let now = system.disks().first(where: { $0.name == confirmed.name }) else { throw LinuxDiskError.gone(confirmed.devicePath) }
        guard now.isSameDisk(as: confirmed) else { throw LinuxDiskError.notTheSameDisk }
        let why = LinuxDiskPolicy.refusals(for: now, needs: needs, files: files)
        if !why.isEmpty { throw LinuxDiskError.refused(why) }

        stage(.preparing)
        let plan = try makePlan(now)
        guard plan.size <= now.sizeBytes else { throw WriteError.cardTooBig(card: plan.size, disk: now.sizeBytes) }
        if isCancelled { throw LinuxDiskError.stoppedBefore }

        stage(.unmounting)
        // The newest first: one mounted inside another has to go before it.
        for m in now.mounts.reversed() { try system.unmount(m.mountPoint) }

        let open = try system.open(now)
        defer { open.close() }
        guard open.sizeBytes == confirmed.sizeBytes, open.blockSize == confirmed.blockSize, open.number == confirmed.number,
              open.sequence == nil || confirmed.sequence == nil || open.sequence == confirmed.sequence else {
            throw LinuxDiskError.notTheSameDisk
        }
        if isCancelled { throw LinuxDiskError.stoppedBefore }

        let tracked = WritePlan(name: plan.name, size: plan.size, sha256: plan.sha256, packed: plan.packed,
                                downloads: plan.downloads) { [self] in
            let src = try plan.makeSource()
            lock.lock()
            source = src
            let stop = cancelled
            lock.unlock()
            if stop { src.cancel(); throw WriteError.cancelled }
            return src
        }
        let sha: String
        do {
            sha = try CardPipeline.run(plan: tracked, device: open.device, diskSize: open.sizeBytes,
                                       sectorBytes: open.blockSize, progress: { stage(.writing($0)) },
                                       isCancelled: { self.isCancelled })
        } catch DownloadError.cancelled {
            throw WriteError.cancelled                       // the source saw the stop first: the disk is blank all the same
        }
        stage(.done(ejected: open.eject()))
        return sha
    }
}

/// What `--write` was asked to write, found and named, before any disk is touched.
public struct WriteRequest {
    public var title: String
    /// The smallest disk it fits on.
    public var needs: Int64
    /// The file on this computer it's read from, if it is.
    public var file: String?
    /// Made for a disk of this size and sector size.
    public var plan: (_ diskBytes: Int64, _ sectorBytes: Int) throws -> WritePlan

    public enum Problem: Error, Equatable, CustomStringConvertible {
        case unknown(String)
        case noFile(String)
        case cantBeWritten(String)
        case noVersion(String, [String])
        case onADisc
        case noList
        case account(String)

        public var description: String {
            switch self {
            case .unknown(let w):
                return "Nothing called \(w): give a file on this computer, sofa-box, edgeventure-os (with its list), or one of "
                    + Catalog.entries.map(\.id).joined(separator: ", ") + "."
            case .noFile(let f): return "There's no file \(f)."
            case .cantBeWritten(let why): return why
            case .noVersion(let v, let have): return "There's no version \(v) in the list. It has: \(have.joined(separator: "; "))."
            case .onADisc: return "A DVD is burned, not written: EdgeFlash does that on a Mac."
            case .noList:
                return "EdgeVenture OS has no list yet: give its image file, or --edgeventure-os-list FILE-or-URL."
            case .account(let why): return why
            }
        }
    }

    /// - Parameter what: a file; "sofa-box" or "sofa-box:1.1.107" (for `choices.target`); "edgeventure-os" (from the list
    ///   given); or a system's id ("debian").
    public static func find(_ what: String, choices: CommandLineChoices, options: WindowsOptions = .init(),
                            fetcher: CatalogFetcher = URLSessionFetcher(userAgent: EdgeFlashInfo.userAgent)) throws -> WriteRequest {
        if let name = options.localAccount, let why = WindowsOptions.accountNameProblem(name) { throw Problem.account(why) }
        let word = what.lowercased()
        let url = CommandLineChoices.fileURL(what)
        // A name of ours is ours, unless it's written as a path ("./debian").
        if word == "sofa-box" || word.hasPrefix("sofa-box:") {
            if choices.target.burns { throw Problem.onADisc }
            let list = try Reports.sofaBoxList(choices.listURL, for: choices.target).get()
            return try card(from: list, version: word.dropFirst("sofa-box:".count).description)
        }
        if word == "edgeventure-os" || word.hasPrefix("edgeventure-os:") {
            guard let from = choices.osListURL else { throw Problem.noList }
            let list = try Reports.wait { try EdgeVentureOSList.parse(try await Reports.fetchList(from), allowLocalFiles: from.isFileURL) }.get()
            return try card(from: list, version: word.dropFirst("edgeventure-os:".count).description)
        }
        if let e = Catalog.entry(word) {
            return fetched(try Reports.wait { try await CatalogResolver.resolve(e, with: fetcher) }.get())
        }
        guard FileManager.default.fileExists(atPath: url.path) else {
            throw what.contains("/") || what.contains(".") ? Problem.noFile(url.path) : Problem.unknown(what)
        }
        return try file(url, options: options)
    }

    static func fetched(_ card: Card) -> WriteRequest {
        WriteRequest(title: card.name, needs: card.extractSize, file: card.url.isFileURL ? card.url.path : nil) { _, _ in
            try .fetched(card)
        }
    }

    /// The newest, or the one whose name holds exactly this version ("1.1.10" isn't "1.1.107").
    static func card(from list: CardList, version: String) throws -> WriteRequest {
        if version.isEmpty, let c = list.newest ?? list.all.first { return fetched(c) }
        let hit = list.all.first { $0.name.split(whereSeparator: { " ,()".contains($0) }).contains { $0 == version } }
        guard let hit else { throw Problem.noVersion(version, list.all.map(\.name)) }
        return fetched(hit)
    }

    static func file(_ given: URL, options: WindowsOptions) throws -> WriteRequest {
        let url = given.resolvingSymlinksInPath()
        try TestBuild.refuse(given.lastPathComponent)
        try TestBuild.refuse(url.lastPathComponent)
        let f = try FileRandomAccess(url: url)
        let kind = try ImageInspector.inspect(f, name: url.lastPathComponent)
        if case .windows(let w) = kind {
            if let why = w.refusal { throw Problem.cantBeWritten(why) }
            return WriteRequest(title: w.title, needs: w.stickBytesNeeded, file: url.path) { bytes, sector in
                try .windows(iso: url, options: options, diskBytes: bytes, sectorBytes: sector)
            }
        }
        guard kind.writtenWhole else { throw Problem.cantBeWritten(kind.summary) }
        do {
            let os = try EdgeVentureOS.read(f, name: url.lastPathComponent)
            return WriteRequest(title: os.title, needs: os.bytes, file: url.path) { _, _ in try .edgeVentureOS(url, image: os) }
        } catch EdgeVentureOSError.notOurs {}
        var bytes = f.size
        if case .packedImage(let n) = kind { bytes = n }
        return WriteRequest(title: url.lastPathComponent, needs: bytes, file: url.path) { _, _ in
            try .image(url, kind: kind, bytes: bytes)
        }
    }
}
#endif
