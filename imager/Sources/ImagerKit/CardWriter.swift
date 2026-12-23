import Foundation
#if os(Windows)
import CRT
#endif

/// Somewhere a card can be written: a raw disk (`/dev/rdiskN`) in the app, a plain file in tests.
public protocol BlockDevice: AnyObject {
    /// Writes all of `buffer` at `offset`, or throws.
    func write(_ buffer: UnsafeRawBufferPointer, at offset: Int64) throws
    /// Fills all of `buffer` from `offset`, or throws.
    func read(into buffer: UnsafeMutableRawBufferPointer, at offset: Int64) throws
    /// Everything written so far is on the card, not in a cache.
    func synchronize() throws
}

public enum WriteError: Error, Equatable, CustomStringConvertible {
    case cancelled
    case cardTooBig(card: Int64, disk: Int64)
    case tooMuchData(expected: Int64)
    case tooLittleData(got: Int64, expected: Int64)
    case downloadMismatch
    /// The disk read back differently from what was written; where, when the megabytes say (nil: only the whole
    /// SHA-256 differed).
    case verifyMismatch(ReadBackDamage?)
    case cardNotAnswering
    case io(operation: String, offset: Int64, code: Int32)

    public var description: String {
        switch self {
        case .cancelled:
            #if os(macOS)
            return "Stopped. The card is blank now: write it again, or erase it in Disk Utility."
            #else
            return "Stopped. The card is blank now: write it again, or format it."
            #endif
        case .cardTooBig(let card, let disk):
            return "What's being written needs \(ByteSize.text(card)) and the disk holds \(ByteSize.text(disk))."
        case .tooMuchData:
            return "The download unpacked to more than the list says. Nothing past that was written; the card is blank."
        case .tooLittleData(let got, let expected):
            return "The download unpacked to \(ByteSize.text(got)), not \(ByteSize.text(expected)). The card is blank."
        case .downloadMismatch:
            return "The download isn't the card the list describes (its SHA-256 differs). The card is left blank so it can't start half right."
        case .verifyMismatch(let damage):
            guard let damage else {
                return "Reading the card back gave different bytes from the ones written: the card may be failing or fake. It's left blank; try another card."
            }
            return damage.description
        case .cardNotAnswering:
            return "The card stopped answering when its last megabyte was written. Cards that claim more room than they have do this: try another card. Take this one out before writing again."
        case .io(let op, let offset, let code):
            let what = FileIO.words(for: code)
            return "The card stopped \(op) at \(ByteSize.text(offset)) (\(what)). It may have been removed, or be failing."
        }
    }
}

public struct WriteProgress: Equatable {
    public enum Phase: Equatable { case writing, finishing, verifying }
    public var phase: Phase
    public var done: Int64
    public var total: Int64
    public var fraction: Double { total > 0 ? min(1, Double(done) / Double(total)) : 0 }
}

/// Writes one card: unpacked bytes in, aligned 1 MiB writes out, then every byte read back and checked.
///
/// - Its first megabyte (the partition table and the start of the boot partition) is blanked before anything else and
///   written last, only once everything else is on the card and the download's SHA-256 matched the list. A card that
///   is stopped, pulled out or wrong is left without a partition table: it can't start a Pi half-written, and macOS
///   doesn't try to mount it.
/// - The disk's last megabyte is blanked at the start too: a card that once had a GPT keeps a backup of it there, which
///   would outlive the new card and confuse the box's first-start resize. A counterfeit card that claims more room
///   than it has may never answer that write, so it has a time limit and says so.
/// - Apart from that last megabyte, nothing is ever written past the card's own size (`extract_size`, rounded up to
///   the disk's sector), and nothing at all past the disk's.
public final class CardWriter {
    public static let blockBytes = 1 << 20
    static let alignment = 16384                         // a page on Apple silicon, four on Intel
    /// How long the write to the disk's last megabyte may take.
    public static let endTimeout: Double = 30

    private let device: BlockDevice
    private let expectedSize: Int64
    /// The SHA-256 the bytes must have; nil when there's none to check against (a stick built by the Imager, an image
    /// of the owner's own): then the bytes streamed are hashed as they go, and the card must read back the same.
    private let expectedSHA256: String?
    /// What the card must read back as: the list's SHA-256, or the streamed bytes' own.
    public private(set) var reference: String?
    private let diskSize: Int64
    private let sectorBytes: Int
    private let progress: (WriteProgress) -> Void
    private let isCancelled: () -> Bool
    private let endTimeout: Double

    private let buffer: UnsafeMutableRawPointer
    private var filled = 0
    private var offset: Int64 = 0                         // where `buffer` goes on the disk
    private var firstBlock: Data?
    private var received: Int64 = 0
    private var hasher = WriterSHA256()
    private var started = false
    private var unresponsive = false
    /// One mark for each megabyte as it went to the disk (the held-back first one and the padded last one included), so
    /// a read-back that differs can say where.
    private(set) var marks: [UInt64] = []

    public init(device: BlockDevice, expectedSize: Int64, expectedSHA256: String?, diskSize: Int64, sectorBytes: Int,
                endTimeout: Double = CardWriter.endTimeout,
                progress: @escaping (WriteProgress) -> Void = { _ in }, isCancelled: @escaping () -> Bool = { false }) {
        self.endTimeout = endTimeout
        self.device = device
        self.expectedSize = expectedSize
        self.expectedSHA256 = expectedSHA256?.lowercased()
        self.diskSize = diskSize
        self.sectorBytes = max(512, sectorBytes)
        self.progress = progress
        self.isCancelled = isCancelled
        buffer = .allocate(byteCount: CardWriter.blockBytes, alignment: CardWriter.alignment)
    }

    deinit { buffer.deallocate() }

    /// How far the card reaches on the disk: its size rounded up to a whole sector.
    var writtenLength: Int64 {
        let s = Int64(sectorBytes)
        return (expectedSize + s - 1) / s * s
    }

    /// Blanks the first megabyte (the old partition table goes, so macOS lets go of the old volumes) and the last (an
    /// old GPT's backup copy).
    public func begin() throws {
        guard expectedSize > 0, writtenLength <= diskSize else {
            throw WriteError.cardTooBig(card: expectedSize, disk: diskSize)
        }
        let n = Int(min(Int64(CardWriter.blockBytes), diskSize))
        memset(buffer, 0, n)
        try device.write(UnsafeRawBufferPointer(start: buffer, count: n), at: 0)
        try device.synchronize()
        started = true
        try blankEnd()
        progress(WriteProgress(phase: .writing, done: 0, total: expectedSize))
    }

    /// The write to the end, on its own thread with its own buffer: if the card never answers, that thread is left
    /// behind (it can't be stopped) and the write ends with `.cardNotAnswering`.
    private final class EndWrite: @unchecked Sendable {
        let device: BlockDevice
        let zeros: UnsafeMutableRawPointer
        let done = DispatchSemaphore(value: 0)
        var failure: Error?

        init(device: BlockDevice) {
            self.device = device
            zeros = .allocate(byteCount: CardWriter.blockBytes, alignment: CardWriter.alignment)
            memset(zeros, 0, CardWriter.blockBytes)
        }

        deinit { zeros.deallocate() }
    }

    private func blankEnd() throws {
        let block = Int64(CardWriter.blockBytes)
        let at = diskSize - block
        // Only where it's a megabyte of its own, on a sector boundary. (Where the card reaches into it, the card's
        // own bytes are written over it afterwards.)
        guard at >= block, at % Int64(sectorBytes) == 0 else { return }
        let end = EndWrite(device: device)
        Thread.detachNewThread {
            do {
                try end.device.write(UnsafeRawBufferPointer(start: end.zeros, count: CardWriter.blockBytes), at: at)
            } catch {
                end.failure = error
            }
            end.done.signal()
        }
        if end.done.wait(timeout: .now() + endTimeout) == .timedOut {
            unresponsive = true
            throw WriteError.cardNotAnswering
        }
        if let e = end.failure { throw e }
    }

    /// The next unpacked bytes of the card, in order.
    public func write(_ chunk: UnsafeRawBufferPointer) throws {
        precondition(started, "begin() first")
        guard received + Int64(chunk.count) <= expectedSize else { throw WriteError.tooMuchData(expected: expectedSize) }
        hasher.update(bufferPointer: chunk)
        received += Int64(chunk.count)
        var src = chunk.baseAddress!
        var left = chunk.count
        while left > 0 {
            let n = min(left, CardWriter.blockBytes - filled)
            memcpy(buffer + filled, src, n)
            filled += n
            src += n
            left -= n
            if filled == CardWriter.blockBytes { try flush(length: filled) }
        }
    }

    private func flush(length: Int) throws {
        if isCancelled() { throw WriteError.cancelled }
        precondition(offset + Int64(length) <= writtenLength && offset + Int64(length) <= diskSize)
        marks.append(BlockMark.of(UnsafeRawPointer(buffer), count: length))
        if offset == 0 {
            firstBlock = Data(bytes: buffer, count: length)        // written last, in finish()
        } else {
            try device.write(UnsafeRawBufferPointer(start: buffer, count: length), at: offset)
        }
        offset += Int64(length)
        filled = 0
        progress(WriteProgress(phase: .writing, done: received, total: expectedSize))
    }

    /// All bytes are in: writes the rest, checks the download against the list, then writes the first megabyte and
    /// makes sure it's all on the card.
    public func finish() throws {
        guard received == expectedSize else { throw WriteError.tooLittleData(got: received, expected: expectedSize) }
        if filled > 0 {
            // The last part, padded with zeros to a whole sector.
            let padded = Int((Int64(filled) + Int64(sectorBytes) - 1) / Int64(sectorBytes)) * sectorBytes
            memset(buffer + filled, 0, padded - filled)
            try flush(length: padded)
        }
        progress(WriteProgress(phase: .finishing, done: received, total: expectedSize))
        let got = hasher.finalize().map { String(format: "%02x", $0) }.joined()
        if let want = expectedSHA256, got != want { throw WriteError.downloadMismatch }
        reference = got
        try device.synchronize()
        if let first = firstBlock {
            first.copyBytes(to: buffer.assumingMemoryBound(to: UInt8.self), count: first.count)
            try device.write(UnsafeRawBufferPointer(start: buffer, count: first.count), at: 0)
        }
        try device.synchronize()
    }

    /// Reads every byte of the card back and checks it against the list's SHA-256. The whole SHA-256 decides; each
    /// megabyte's mark only says where it went wrong. After the first megabyte that differs it reads on to the end, so
    /// the owner learns whether it's a few places (a failing card, a reader or port losing bytes) or everything from
    /// some point on (a card holding less than it claims); if the card then stops answering, that's said too, and the
    /// difference already found is still what's reported.
    public func verify() throws {
        var h = WriterSHA256()
        var at: Int64 = 0
        let total = writtenLength
        var damage = ReadBackDamage(blockBytes: Int64(CardWriter.blockBytes), total: total, claimed: diskSize)
        var block = 0
        // Made at the first difference: which megabyte each mark was written as, for marks written only once.
        var written: [UInt64: Int]?
        while at < total {
            if isCancelled() { throw WriteError.cancelled }
            let n = Int(min(Int64(CardWriter.blockBytes), total - at))
            do {
                try device.read(into: UnsafeMutableRawBufferPointer(start: buffer, count: n), at: at)
            } catch {
                guard damage.badBlocks > 0 else { throw error }
                damage.stopped(at: at, error)
                throw WriteError.verifyMismatch(damage)
            }
            let useful = Int(min(Int64(n), expectedSize - at))
            if useful > 0 { h.update(bufferPointer: UnsafeRawBufferPointer(start: buffer, count: useful)) }
            let mark = block < marks.count ? BlockMark.of(UnsafeRawPointer(buffer), count: n) : nil
            if let mark, mark != marks[block] {
                damage.bad(at: at)
                if written == nil {
                    var once: [UInt64: Int] = [:]
                    var twice: Set<UInt64> = []
                    for (i, m) in marks.enumerated() where !twice.contains(m) {
                        if once.updateValue(i, forKey: m) != nil { once[m] = nil; twice.insert(m) }
                    }
                    written = once
                }
                if let j = written?[mark] { damage.readAs(block, written: j) }
            }
            block += 1
            at += Int64(n)
            damage.checked = at
            progress(WriteProgress(phase: .verifying, done: min(at, expectedSize), total: expectedSize))
        }
        let got = h.finalize().map { String(format: "%02x", $0) }.joined()
        guard let want = reference ?? expectedSHA256, got == want, damage.badBlocks == 0 else {
            throw WriteError.verifyMismatch(damage.badBlocks > 0 ? damage : nil)
        }
    }

    /// After a failure: blanks the first megabyte again, so a half-written or wrong card can't start. Best effort.
    public func spoil() {
        // A card that stopped answering already has a blank first megabyte, and another write would only hang too.
        guard started, !unresponsive else { return }
        let n = Int(min(Int64(CardWriter.blockBytes), diskSize))
        memset(buffer, 0, n)
        try? device.write(UnsafeRawBufferPointer(start: buffer, count: n), at: 0)
        try? device.synchronize()
    }
}

/// Where a disk read back differently from what was written, counted in megabytes, and what that suggests.
public struct ReadBackDamage: Equatable, Sendable {
    public var blockBytes: Int64
    /// How far the disk was written (and is read back).
    public var total: Int64
    /// How far it was read back.
    public var checked: Int64 = 0
    /// Which megabytes differed (0 is the first), in order.
    public private(set) var badIndexes: [Int] = []
    /// The card stopped answering here, after a difference was found, with this error code.
    public private(set) var stoppedAt: Int64?
    public private(set) var stoppedCode: Int32?

    /// The size the disk says it is.
    public var claimed: Int64
    /// The first megabyte that read back as another one written further on (a card that wraps around past its real
    /// end, so writing there lands on its start): which one, and which it read as.
    public private(set) var echo: (read: Int, written: Int)?

    public init(blockBytes: Int64, total: Int64, claimed: Int64 = 0) {
        self.blockBytes = blockBytes
        self.total = total
        self.claimed = claimed
    }

    mutating func bad(at offset: Int64) { badIndexes.append(Int(offset / blockBytes)) }

    mutating func readAs(_ block: Int, written: Int) {
        if echo == nil, written > block { echo = (block, written) }
    }

    public static func == (a: ReadBackDamage, b: ReadBackDamage) -> Bool {
        a.blockBytes == b.blockBytes && a.total == b.total && a.checked == b.checked && a.badIndexes == b.badIndexes
            && a.stoppedAt == b.stoppedAt && a.stoppedCode == b.stoppedCode && a.claimed == b.claimed
            && a.echo?.read == b.echo?.read && a.echo?.written == b.echo?.written
    }

    /// How much a card that wraps around really holds: the distance between a megabyte and the one it read back as.
    public var realSize: Int64? { echo.map { Int64($0.written - $0.read) * blockBytes } }

    mutating func stopped(at offset: Int64, _ error: Error) {
        stoppedAt = offset
        if case .io(_, _, let code)? = error as? WriteError { stoppedCode = code } else { stoppedCode = EIO }
    }

    public var badBlocks: Int { badIndexes.count }
    /// Where the first and the last megabyte that differed start (-1: none did).
    public var firstBad: Int64 { badIndexes.first.map { Int64($0) * blockBytes } ?? -1 }
    public var lastBad: Int64 { badIndexes.last.map { Int64($0) * blockBytes } ?? -1 }
    /// How many megabytes the disk was written in, and how many were read back.
    public var blocks: Int { Int((total + blockBytes - 1) / blockBytes) }
    public var readBlocks: Int { Int((checked + blockBytes - 1) / blockBytes) }

    /// Where the run of wrong megabytes that goes on to the end of what was read starts: the first wrong megabyte from
    /// which at least nine in ten are wrong. (Not all: a megabyte of zeros can read back as zeros from wherever a fake
    /// card really keeps it.) nil when there's no such run of 16 MB or more.
    public var tailStart: Int? {
        var start: Int?
        for k in stride(from: badIndexes.count - 1, through: 0, by: -1) {
            let b = badIndexes[k]
            if (badIndexes.count - k) * 10 >= (readBlocks - b) * 9 { start = b }
        }
        guard let t = start, readBlocks - t >= 16 else { return nil }
        return t
    }

    public enum Pattern: Equatable, Sendable {
        /// A megabyte read back as one written further on: the card wraps around after `realSize`.
        case wrapsAround
        /// (Nearly) all of it: nothing written came back.
        case everywhere
        /// Fine up to a point, then (nearly) all wrong to the end: what a card that holds less than it claims does
        /// (one that wraps around also spoils its start, written over by what went past its real end).
        case fromAPointOn
        /// Here and there.
        case inPlaces
    }

    public var pattern: Pattern {
        if echo != nil { return .wrapsAround }
        if readBlocks > 0, badBlocks * 10 >= readBlocks * 9 { return .everywhere }
        if let t = tailStart, t > 0 { return .fromAPointOn }
        return .inPlaces
    }

    public var description: String {
        var s = "Reading the card back gave different bytes from the ones written"
        switch pattern {
        case .wrapsAround:
            let (r, w) = echo ?? (0, 0)
            s += ": the megabyte at \(ByteSize.text(Int64(r) * blockBytes)) came back as the one written at"
                + " \(ByteSize.text(Int64(w) * blockBytes)). The card wraps around: it holds about \(ByteSize.text(realSize ?? 0))"
                + (claimed > 0 ? ", not the \(ByteSize.text(claimed)) it claims" : "") + ". Fake cards do this."
        case .everywhere:
            s += " almost everywhere (\(Count.text(badBlocks)) of its \(Count.text(readBlocks)) megabytes): "
                + "nothing written came back as it was. The card may be fake or broken."
        case .fromAPointOn:
            let t = tailStart ?? 0
            let inTail = badIndexes.filter { $0 >= t }.count
            let before = badBlocks - inTail
            s += " from \(ByteSize.text(Int64(t) * blockBytes)) on (\(Count.text(inTail)) of the \(Count.text(readBlocks - t)) megabytes"
                + " from there on\(before > 0 ? ", and \(Count.text(before)) before that, the first at \(ByteSize.text(firstBad))" : "")):"
                + " the card may hold less than it claims, as fake cards do, or have failed there."
        case .inPlaces:
            let places = badBlocks == 1 ? "in one megabyte, at \(ByteSize.text(firstBad))"
                : "in \(Count.text(badBlocks)) of its \(Count.text(blocks)) megabytes, the first at \(ByteSize.text(firstBad)) and the last at \(ByteSize.text(lastBad))"
            s += " \(places): the card may be failing, or the reader or USB port lost bytes on the way."
        }
        if let at = stoppedAt {
            s += " Then it stopped answering at \(ByteSize.text(at)) (\(FileIO.words(for: stoppedCode ?? EIO)))."
        }
        s += pattern == .inPlaces ? " It's left blank: try another port or reader, then another card."
            : " It's left blank; try another card."
        return s
    }
}

/// A whole number as the owner reads it: "4,985".
enum Count {
    static func text(_ n: Int) -> String {
        let digits = Array(String(n.magnitude))
        var out = ""
        for (i, c) in digits.enumerated() {
            if i > 0, (digits.count - i) % 3 == 0 { out.append(",") }
            out.append(c)
        }
        return (n < 0 ? "-" : "") + out
    }
}

/// A quick 64-bit mark of one megabyte as written, to find which megabyte read back differently. Not a checksum
/// anyone relies on (the whole SHA-256 is the verdict): four lanes of multiply-and-xor, each step one-to-one, so any
/// single changed word always changes the mark.
enum BlockMark {
    static let prime: UInt64 = 0x9E37_79B9_7F4A_7C15

    static func of(_ p: UnsafeRawPointer, count: Int) -> UInt64 {
        var a: UInt64 = 0x243F_6A88_85A3_08D3, b: UInt64 = 0x1319_8A2E_0370_7344
        var c: UInt64 = 0xA409_3822_299F_31D0, d: UInt64 = 0x082E_FA98_EC4E_6C89
        var i = 0
        while i + 32 <= count {
            a = (a ^ p.loadUnaligned(fromByteOffset: i, as: UInt64.self)) &* prime
            b = (b ^ p.loadUnaligned(fromByteOffset: i + 8, as: UInt64.self)) &* prime
            c = (c ^ p.loadUnaligned(fromByteOffset: i + 16, as: UInt64.self)) &* prime
            d = (d ^ p.loadUnaligned(fromByteOffset: i + 24, as: UInt64.self)) &* prime
            i += 32
        }
        while i < count {
            a = (a ^ UInt64(p.load(fromByteOffset: i, as: UInt8.self))) &* prime
            i += 1
        }
        var h = a
        for lane in [b, c, d, UInt64(count)] { h = (h &* prime) ^ lane }
        return h &* prime
    }
}

/// What goes on a disk: a stream of its bytes, how many there are, and the SHA-256 they must have (nil: none to check
/// against before writing; the disk must still read back as what was streamed).
public struct WritePlan {
    public var name: String
    public var size: Int64
    public var sha256: String?
    /// An `.xz` stream, unpacked as it's written (a Sofa Box card, Raspberry Pi OS); otherwise the bytes as they are.
    public var packed: Bool
    /// Downloaded as it's written (the window says "Downloading and writing"), or read from this Mac.
    public var downloads: Bool
    public var makeSource: () throws -> PackedSource

    public init(name: String, size: Int64, sha256: String?, packed: Bool, downloads: Bool,
                makeSource: @escaping () throws -> PackedSource) {
        self.name = name
        self.size = size
        self.sha256 = sha256
        self.packed = packed
        self.downloads = downloads
        self.makeSource = makeSource
    }

    /// A card from a list: packed (`.img.xz`) or a whole ISO, checked against the list's SHA-256.
    public static func card(_ card: Card, source: @escaping () throws -> PackedSource) -> WritePlan {
        WritePlan(name: card.name, size: card.extractSize, sha256: card.extractSHA256, packed: card.isPacked,
                  downloads: !card.url.isFileURL, makeSource: source)
    }
}

/// The whole write, from the packed download to a checked card. Used by the app (on a raw disk) and by the tests (on
/// plain files and RAM disks), so they run the same code.
public enum CardPipeline {
    /// Any plan: unpacked as it streams when it's packed, written as it comes when it isn't. Returns the SHA-256 the
    /// disk read back as.
    @discardableResult
    public static func run(plan: WritePlan, device: BlockDevice, diskSize: Int64, sectorBytes: Int,
                           endTimeout: Double = CardWriter.endTimeout,
                           progress: @escaping (WriteProgress) -> Void = { _ in },
                           isCancelled: @escaping () -> Bool = { false }) throws -> String {
        let writer = CardWriter(device: device, expectedSize: plan.size, expectedSHA256: plan.sha256,
                                diskSize: diskSize, sectorBytes: sectorBytes, endTimeout: endTimeout,
                                progress: progress, isCancelled: isCancelled)
        var source: PackedSource?
        do {
            try writer.begin()
            let src = try plan.makeSource()
            source = src
            if plan.packed {
                let decoder = try WriterXZDecoder()
                while let packed = try src.next() {
                    if isCancelled() { throw WriteError.cancelled }
                    try decoder.feed(packed) { try writer.write($0) }
                }
                try decoder.finish { try writer.write($0) }
            } else {
                while let chunk = try src.next() {
                    if isCancelled() { throw WriteError.cancelled }
                    try chunk.withUnsafeBytes { try writer.write($0) }
                }
            }
            try writer.finish()
            try writer.verify()
            return writer.reference ?? ""
        } catch {
            source?.cancel()
            writer.spoil()
            throw error
        }
    }

    public static func run(source: PackedSource, device: BlockDevice, card: Card, diskSize: Int64, sectorBytes: Int,
                           endTimeout: Double = CardWriter.endTimeout,
                           progress: @escaping (WriteProgress) -> Void = { _ in },
                           isCancelled: @escaping () -> Bool = { false }) throws {
        let writer = CardWriter(device: device, expectedSize: card.extractSize, expectedSHA256: card.extractSHA256,
                                diskSize: diskSize, sectorBytes: sectorBytes, endTimeout: endTimeout,
                                progress: progress, isCancelled: isCancelled)
        do {
            try writer.begin()
            let decoder = try WriterXZDecoder()
            while let packed = try source.next() {
                if isCancelled() { throw WriteError.cancelled }
                try decoder.feed(packed) { try writer.write($0) }
            }
            try decoder.finish { try writer.write($0) }
            try writer.finish()
            try writer.verify()
        } catch {
            source.cancel()
            writer.spoil()
            throw error
        }
    }
}

/// A plain file standing in for a disk (tests), or any descriptor (the app's raw disk, through `ImagerMac`).
public final class FileDescriptorDevice: BlockDevice {
    public let fd: Int32
    private let extraSync: ((Int32) -> Void)?

    /// - Parameter extraSync: run after the flush (`fsync`), e.g. to ask the card reader to flush its own cache.
    public init(fd: Int32, extraSync: ((Int32) -> Void)? = nil) {
        self.fd = fd
        self.extraSync = extraSync
    }

    public func write(_ buffer: UnsafeRawBufferPointer, at offset: Int64) throws {
        var done = 0
        while done < buffer.count {
            let (n, code) = FileIO.write(fd, from: buffer.baseAddress! + done, count: buffer.count - done, at: offset + Int64(done))
            if n < 0 {
                if code == EINTR { continue }
                throw WriteError.io(operation: "writing", offset: offset + Int64(done), code: code)
            }
            if n == 0 { throw WriteError.io(operation: "writing", offset: offset + Int64(done), code: EIO) }
            done += n
        }
    }

    public func read(into buffer: UnsafeMutableRawBufferPointer, at offset: Int64) throws {
        var done = 0
        while done < buffer.count {
            let (n, code) = FileIO.read(fd, into: buffer.baseAddress! + done, count: buffer.count - done, at: offset + Int64(done))
            if n < 0 {
                if code == EINTR { continue }
                throw WriteError.io(operation: "reading back", offset: offset + Int64(done), code: code)
            }
            if n == 0 { throw WriteError.io(operation: "reading back", offset: offset + Int64(done), code: EIO) }
            done += n
        }
    }

    public func synchronize() throws {
        let code = FileIO.flush(fd)
        if code != 0 { throw WriteError.io(operation: "finishing", offset: 0, code: code) }
        extraSync?(fd)
    }
}
