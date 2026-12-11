import Foundation

/// Every operating system we make that goes on a card, a stick or a disc, each with its own name and one line. The
/// window's choices, `--ours` and the docs all say the same; nothing here is fetched.
public struct OurSystem: Identifiable, Equatable {
    /// Where the Imager gets it from.
    public enum From: Equatable {
        /// Our list on GitHub (downloaded and checked against the list's SHA-256).
        case list(CardTarget)
        /// An image file on this computer, or a list given by hand: it has no download of its own yet.
        case imageFile(EdgeVentureOSImage.Chip)
    }

    public let id: String
    public let name: String
    public let summary: String
    /// "SD card" / "USB stick" / "DVD" / "USB stick or drive".
    public let medium: String
    public let from: From
    /// `--for pi`, `--for pc`, `--for dvd`, `--for edgeventure-os`.
    public let flag: String
}

public enum OurSystems {
    /// The list, in the order it's shown.
    public static let all: [OurSystem] = [
        OurSystem(id: "sofa-box-pi", name: "Sofa Box OS for a Raspberry Pi",
                  summary: "Your own TV box on a Raspberry Pi 3, 4 or 5: the stable version, the newest, and earlier ones.",
                  medium: "SD card", from: .list(.raspberryPi), flag: "pi"),
        OurSystem(id: "sofa-box-pc", name: "Sofa Box OS for a PC",
                  summary: "The same TV box on a PC (x86-64): it starts from the stick and runs from it.",
                  medium: "USB stick", from: .list(.pc), flag: "pc"),
        OurSystem(id: "sofa-box-dvd", name: "Sofa Box OS for a PC, on a DVD",
                  summary: "The live DVD: the PC starts from the disc, and can install Sofa Box OS on its own drive.",
                  medium: "DVD", from: .list(.dvd), flag: "dvd"),
        OurSystem(id: "edgeventure-os-x86_64", name: "EdgeVenture OS for a PC",
                  summary: "Our desktop system, installed: a PC (x86-64, UEFI) starts straight into it. Debian 13 underneath.",
                  medium: "USB stick or drive", from: .imageFile(.x86_64), flag: "edgeventure-os"),
        OurSystem(id: "edgeventure-os-arm64", name: "EdgeVenture OS for an Arm computer",
                  summary: "The same, for an Arm computer that starts by UEFI (not a Raspberry Pi).",
                  medium: "USB stick or drive", from: .imageFile(.arm64), flag: "edgeventure-os"),
    ]

    /// The first entry for `id`.
    public static func system(_ id: String) -> OurSystem? { all.first { $0.id == id } }

    /// The table `--ours` prints: one system per two lines, its name and what it's written to, then its one line.
    public static func report() -> String {
        var out = ["Our systems, and what each is written to:"]
        for s in all {
            let from: String
            switch s.from {
            case .list: from = "from our list"
            case .imageFile: from = "from its image file on this computer"
            }
            out.append("  \(s.name)  [\(s.medium), \(from), --for \(s.flag)]")
            out.append("      \(s.summary)")
        }
        return out.joined(separator: "\n")
    }
}

/// A test build of one of our systems: made for our own test machines, with a way in that a real one must never have.
/// Its file's name ends in `-TEST.img` (or `-TEST.img.xz`), and the Imager never writes one, from a file or from a list.
/// The whole name's end is compared in lower case, with no pattern: it decides the same on every system.
public enum TestBuild {
    public static let endings = ["-test.img", "-test.img.xz"]

    public static func isOne(_ name: String) -> Bool {
        let n = name.lowercased()
        return endings.contains { n.hasSuffix($0) }
    }

    /// Throws for a test build's file; nothing otherwise.
    public static func refuse(_ name: String) throws {
        if isOne(name) { throw TestBuildError.neverWritten(name) }
    }
}

public enum TestBuildError: Error, Equatable, CustomStringConvertible {
    case neverWritten(String)

    public var description: String {
        switch self {
        case .neverWritten(let name):
            return "“\(name)” is a test build (its name ends in -TEST): it's for our own test machines and is never "
                + "written to a disk. Use the image without -TEST in its name."
        }
    }
}

/// An EdgeVenture OS installed image: a whole disk (GPT, an EFI partition named `esp` and the system's partition named
/// `root`), for a PC or an Arm computer that starts by UEFI. Written to a stick or a drive byte for byte; the system
/// grows its own partition to fill the disk at its first start.
public struct EdgeVentureOSImage: Equatable, Sendable {
    public enum Chip: String, CaseIterable, Sendable {
        case x86_64, arm64

        /// "x86-64" / "Arm64", as the window says it.
        public var words: String { self == .x86_64 ? "x86-64" : "Arm64" }
        /// What it starts: "a PC" / "an Arm computer".
        public var machine: String { self == .x86_64 ? "a PC" : "an Arm computer" }
        /// The list's device tag for it.
        public var tag: String { "edgeventure-os-" + rawValue }
        /// The GPT type of its root partition (the Discoverable Partitions Specification's, one per chip).
        static let x86RootType = "4F68BCE3-E8CD-4DB1-96E7-FBCAF984B709"
        static let arm64RootType = "B921B045-1DF0-41C3-AF44-4C6F280D3FAE"

        var rootType: String {
            switch self {
            case .x86_64: return Chip.x86RootType
            case .arm64: return Chip.arm64RootType
            }
        }

        /// The chip a file's name says ("…-amd64.img", "…-arm64.img.xz"), when it says one and only one.
        @inline(never)
        public static func named(in fileName: String) -> Chip? {
            let n = fileName.lowercased()
            var x86 = false
            for w in ["amd64", "x86_64", "x86-64", "x64"] where n.contains(w) { x86 = true }
            var arm = false
            for w in ["arm64", "aarch64"] where n.contains(w) { arm = true }
            if x86 == arm { return nil }
            return x86 ? .x86_64 : .arm64
        }
    }

    public var chip: Chip
    /// "1.2.3", from the file's name; "" when the name doesn't say.
    public var version: String
    /// The disk's size, unpacked.
    public var bytes: Int64
    /// An `.img.xz`, unpacked as it's written.
    public var packed: Bool

    public init(chip: Chip, version: String, bytes: Int64, packed: Bool) {
        self.chip = chip
        self.version = version
        self.bytes = bytes
        self.packed = packed
    }

    /// "EdgeVenture OS 1.2.3 (x86-64)".
    public var title: String { "EdgeVenture OS" + (version.isEmpty ? "" : " " + version) + " (\(chip.words))" }
    /// In the owner's words, under the file's name.
    public var summary: String {
        "\(title), for \(chip.machine) that starts by UEFI\(chip == .arm64 ? " (not a Raspberry Pi)" : ""). "
            + "\(ByteSize.text(bytes)) on the disk\(packed ? ", unpacked as it's written" : ""); it grows to fill the disk at its first start."
    }
}

public enum EdgeVentureOSError: Error, Equatable, CustomStringConvertible {
    case notOurs
    case chipMismatch(name: EdgeVentureOSImage.Chip, disk: EdgeVentureOSImage.Chip)
    case damaged
    case changed

    public var description: String {
        switch self {
        case .notOurs:
            return "This isn't an EdgeVenture OS image: it has no GPT with our esp and root partitions. "
                + "Any other image goes under Your own image."
        case .chipMismatch(let name, let disk):
            return "The file's name says \(name.words), but the image inside is for \(disk.words). Nothing is written from a file that doesn't agree with itself."
        case .damaged:
            return "The image is cut short or damaged: its partitions run past its end."
        case .changed:
            return "The image file changed after it was chosen. Nothing was written: choose it again."
        }
    }
}

public enum EdgeVentureOS {
    static let espType = "C12A7328-F81F-11D2-BA4B-00A0C93EC93B"
    /// The lists' device tags, for either chip.
    public static let tags: Set<String> = Set(EdgeVentureOSImage.Chip.allCases.map(\.tag))

    /// Reads an image file: refuses a test build by its name, then reads the partition table (from the first unpacked
    /// megabyte of an `.img.xz`) and tells the chip from the root partition's type. Throws when it isn't ours.
    public static func read(_ file: RandomAccess, name: String) throws -> EdgeVentureOSImage {
        try TestBuild.refuse(name)
        var head = try file.read(at: 0, count: Int(min(file.size, 65536)))
        var bytes = file.size
        var packed = false
        if head.count >= 6, head.prefix(6) == Data([0xFD, 0x37, 0x7A, 0x58, 0x5A, 0x00]) {
            packed = true
            bytes = try XZIndex.unpackedSize(file)
            head = try unpackedHead(file, count: 65536)
        }
        let (chip, rootLast) = try layout(GPT.partitions(head))
        guard bytes % 512 == 0, (rootLast + 1) <= UInt64(bytes / 512) else { throw EdgeVentureOSError.damaged }
        if let said = EdgeVentureOSImage.Chip.named(in: name), said != chip {
            throw EdgeVentureOSError.chipMismatch(name: said, disk: chip)
        }
        return EdgeVentureOSImage(chip: chip, version: version(in: name), bytes: bytes, packed: packed)
    }

    /// Our partitions in a GPT: the first "esp" of the EFI type, then the first "root", whose type says the chip and
    /// which starts after the esp. Its chip and last sector; `notOurs` otherwise. (Plain loops, kept apart from `read`:
    /// Swift 6.4's optimiser on Windows crashed on the chained lookups this replaced.)
    @inline(never)
    static func layout(_ parts: [GPT.Partition]) throws -> (chip: EdgeVentureOSImage.Chip, rootLast: UInt64) {
        var espFirst: UInt64?
        for p in parts where p.name == "esp" && p.type == espType {
            espFirst = p.first
            break
        }
        var root: GPT.Partition?
        for p in parts where p.name == "root" {
            root = p
            break
        }
        guard let espFirst, let root, let found = chip(rootType: root.type), espFirst < root.first else {
            throw EdgeVentureOSError.notOurs
        }
        return (found, root.last)
    }

    @inline(never)
    static func chip(rootType: String) -> EdgeVentureOSImage.Chip? {
        // Each compared on its own: Swift 6.4's optimiser on Windows crashed on a loop comparing with `rootType`.
        if rootType == EdgeVentureOSImage.Chip.x86RootType { return .x86_64 }
        if rootType == EdgeVentureOSImage.Chip.arm64RootType { return .arm64 }
        return nil
    }

    /// The first "N.N.N" in a file's name ("" when there's none).
    @inline(never)
    static func version(in name: String) -> String {
        guard let r = name.range(of: #"[0-9]+\.[0-9]+\.[0-9]+"#, options: .regularExpression) else { return "" }
        return String(name[r])
    }

    /// The first `count` bytes of a packed image, unpacked from as little of the file as gives them.
    static func unpackedHead(_ file: RandomAccess, count: Int) throws -> Data {
        struct Enough: Error {}
        let unpacker = try XZUnpacker()
        var out = Data()
        var at: Int64 = 0
        do {
            while at < file.size, out.count < count, at < 8 << 20 {
                let piece = try file.read(at: at, count: Int(min(file.size - at, 1 << 16)))
                at += Int64(piece.count)
                try unpacker.feed(piece) { buf in
                    out.append(contentsOf: buf.prefix(count - out.count))
                    if out.count >= count { throw Enough() }
                }
            }
        } catch is Enough {}
        return out
    }
}

/// A GUID partition table's entries, read from a disk's first sectors (512-byte sectors, as our images have).
public enum GPT {
    public struct Partition: Equatable {
        /// "C12A7328-F81F-11D2-BA4B-00A0C93EC93B", upper case.
        public var type: String
        public var name: String
        public var first: UInt64
        public var last: UInt64
    }

    /// Every used entry; none when `head` has no GPT, or its entries aren't all in `head`.
    public static func partitions(_ head: Data) -> [Partition] {
        guard head.count >= 1024, head.slice(512, 8) == Data("EFI PART".utf8) else { return [] }
        let at = head.le64(512 + 72)
        let count = Int(head.le32(512 + 80))
        let size = Int(head.le32(512 + 84))
        guard at >= 2, at < 128, size >= 128, size <= 1024, count > 0, count <= 256 else { return [] }
        var out: [Partition] = []
        for i in 0..<count {
            let o = Int(at) * 512 + i * size
            guard o + size <= head.count else { return [] }
            let e = head.slice(o, size)
            if e.slice(0, 16) == Data(count: 16) { continue }
            var units: [UInt16] = []
            for c in 0..<36 {
                let u = e.le16(56 + c * 2)
                if u == 0 { break }
                units.append(u)
            }
            out.append(Partition(type: guid(e.slice(0, 16)), name: String(decoding: units, as: UTF16.self),
                                 first: e.le64(32), last: e.le64(40)))
        }
        return out
    }

    /// A GUID as it's kept on a disk (its first three fields little-endian) to the way it's written.
    static func guid(_ d: Data) -> String {
        let order = [3, 2, 1, 0, 5, 4, 7, 6, 8, 9, 10, 11, 12, 13, 14, 15]
        var s = ""
        for (i, b) in order.enumerated() {
            if [4, 6, 8, 10].contains(i) { s += "-" }
            let v = d.byte(b)
            s += String(v >> 4, radix: 16, uppercase: true) + String(v & 15, radix: 16, uppercase: true)
        }
        return s
    }

    /// The other way, for the tests that make a disk.
    static func bytes(guid text: String) -> Data {
        let hex = Array(text.replacingOccurrences(of: "-", with: ""))
        var raw = [UInt8](repeating: 0, count: 16)
        for i in 0..<16 { raw[i] = UInt8(String(hex[i * 2...i * 2 + 1]), radix: 16) ?? 0 }
        let order = [3, 2, 1, 0, 5, 4, 7, 6, 8, 9, 10, 11, 12, 13, 14, 15]
        return Data(order.map { raw[$0] })
    }
}

/// EdgeVenture OS in a list: the same list format as Sofa Box OS's, in a list of its own, its entries tagged
/// `edgeventure-os-x86_64` or `edgeventure-os-arm64`. No list is published yet, so the Imager reads one only when it's
/// given (`--edgeventure-os-list FILE-or-URL`, or the EDGEVENTURE_OS_IMAGER_LIST environment variable).
public enum EdgeVentureOSList {
    public static func parse(_ data: Data, allowLocalFiles: Bool = false) throws -> CardList {
        try CardListParser.parse(data, rule: .edgeVentureOS, allowLocalFiles: allowLocalFiles)
    }
}
