#if !os(Windows)
import Foundation

/// What Linux says about one whole disk: the kernel's own files under /sys/block, /proc/self/mountinfo and
/// /proc/swaps, and udev's names for what's on it. `LinuxDisks` fills it; everything EdgeFlash decides about a disk on
/// Linux is decided from this, by `LinuxDiskPolicy`.
public struct LinuxDisk: Equatable, Sendable {
    /// How the disk is connected, told from where the kernel hangs it (its path under /sys/devices).
    public enum Connection: Equatable, Sendable {
        case usb
        /// An SD card in a card slot of the computer's own.
        case sdCard
        /// Memory soldered in, which the kernel lists beside SD cards.
        case eMMC
        /// Loop devices, encrypted and logical volumes, RAID sets, RAM disks: not disks of their own.
        case virtual
        /// Anything else: SATA, NVMe, a virtual PC's own disk...
        case inside
    }

    public struct Mount: Equatable, Sendable {
        /// "sdb1", as the kernel names the part it's mounted from.
        public var device: String
        public var mountPoint: String
    }

    /// "sdb", "mmcblk0". The device written is /dev/ + this.
    public var name: String
    /// Where it hangs under /sys/devices, and the kernel's count of every disk that ever appeared (`diskseq`, Linux
    /// 5.15 and newer): together, which disk this is.
    public var path: String
    public var sequence: UInt64?
    /// "8:16"
    public var number: String
    public var sizeBytes: Int64
    public var blockSize: Int
    /// nil when the kernel doesn't say, which counts against the disk.
    public var isReadOnly: Bool?
    public var isRemovable: Bool?
    public var connection: Connection
    public var vendor: String
    public var model: String
    /// The names of what's on it ("SOFABOX", "KINGSTON"), mounted or not, where udev knows them.
    public var labels: [String]
    public var mounts: [Mount]
    /// Parts of it something else is built on ("dm-0": an unlocked encrypted volume or LVM; "md0": RAID).
    public var holders: [String]
    public var isSwap: Bool

    public init(name: String, path: String, sequence: UInt64? = nil, number: String = "8:16", sizeBytes: Int64,
                blockSize: Int = 512, isReadOnly: Bool? = false, isRemovable: Bool? = true, connection: Connection,
                vendor: String = "", model: String = "", labels: [String] = [], mounts: [Mount] = [],
                holders: [String] = [], isSwap: Bool = false) {
        self.name = name
        self.path = path
        self.sequence = sequence
        self.number = number
        self.sizeBytes = sizeBytes
        self.blockSize = blockSize
        self.isReadOnly = isReadOnly
        self.isRemovable = isRemovable
        self.connection = connection
        self.vendor = vendor
        self.model = model
        self.labels = labels
        self.mounts = mounts
        self.holders = holders
        self.isSwap = isSwap
    }

    public var devicePath: String { "/dev/" + name }

    public var displayName: String {
        // Many sticks have their maker's name in both.
        let maker = model.lowercased().hasPrefix(vendor.lowercased()) ? "" : vendor
        let n = DiskPolicy.printable([maker, model].filter { !$0.isEmpty }.joined(separator: " "))
        return n.isEmpty ? name : n
    }

    public var connectionName: String {
        switch connection {
        case .usb: return "USB"
        case .sdCard: return "SD card"
        case .eMMC: return "built-in memory"
        case .virtual: return "virtual"
        case .inside: return "inside"
        }
    }

    /// What's on it, in a line: names, and where they're mounted. "" when nothing is known.
    public var contents: String {
        var out = labels.map { "\"\(DiskPolicy.printable($0))\"" }
        if !mounts.isEmpty { out.append("mounted at " + mounts.map { DiskPolicy.printable($0.mountPoint) }.joined(separator: ", ")) }
        return out.joined(separator: ", ")
    }

    /// The same disk as `other`: a stick swapped for another in the same port gets a new number in the kernel's count.
    public func isSameDisk(as other: LinuxDisk) -> Bool {
        name == other.name && path == other.path && sequence == other.sequence && number == other.number
            && sizeBytes == other.sizeBytes && blockSize == other.blockSize && vendor == other.vendor && model == other.model
    }
}

/// Why EdgeFlash won't write a disk on Linux, in plain words.
public enum LinuxDiskRefusal: Equatable, Hashable, Sendable {
    case oddName
    case virtual
    case inside
    case builtInMemory
    case fixedDisk
    case readOnly
    case system(String)
    case swap
    case builtOn(String)
    case holdsTheFile(String)
    case empty
    case tooSmall(need: Int64)
    case tooLarge(limit: Int64)
    case oddBlockSize(Int)

    public var text: String {
        switch self {
        case .oddName: return "It isn't named like a USB stick or an SD card."
        case .virtual: return "It isn't a disk of its own (a loop device, an encrypted or logical volume, or similar)."
        case .inside: return "It's inside the computer."
        case .builtInMemory: return "It's memory built into the computer, not a card."
        case .fixedDisk: return "Linux says it isn't removable: a hard drive or SSD, not a stick or card."
        case .readOnly: return "It's read-only. If it's an SD card, slide the lock switch on its side."
        case .system(let at): return "This system uses it: it's mounted at \(at)."
        case .swap: return "This system uses it as swap."
        case .builtOn(let what): return "Something else is built on it (\(what): an unlocked encrypted volume, LVM or RAID). Close that first."
        case .holdsTheFile(let f): return "What's being written (\(f)) is on it."
        case .empty: return "There's no card in it."
        case .tooSmall(let need): return "It's too small: what's being written needs \(ByteSize.text(need))."
        case .tooLarge(let limit):
            return "It's bigger than \(ByteSize.text(limit)), more than any SD card or USB stick: almost certainly a hard drive or SSD."
        case .oddBlockSize(let n): return "Its sectors are \(n) bytes, which EdgeFlash doesn't write."
        }
    }
}

/// The one place that decides which disks EdgeFlash may write on Linux: the Mac's rule (`DiskPolicy`) in Linux's terms.
/// Pure. A disk is offered only when nothing refuses it, and whatever the system doesn't say counts against it.
public enum LinuxDiskPolicy {
    /// "sd" and lower-case letters, or "mmcblk" and digits; never a part ("sdb1", "mmcblk0p1", "mmcblk0boot0").
    static func isDiskName(_ name: String) -> Bool {
        let b = Array(name.utf8)
        if b.starts(with: Array("mmcblk".utf8)) { return b.count > 6 && b[6...].allSatisfy { $0 >= 0x30 && $0 <= 0x39 } }
        return b.starts(with: Array("sd".utf8)) && b.count > 2 && b[2...].allSatisfy { $0 >= 0x61 && $0 <= 0x7A }
    }

    /// Where desktops and people mount sticks and cards. Anything mounted anywhere else is taken as the system's own:
    /// "/", "/boot", "/home", a live system's "/cdrom", a server's "/srv".
    static func isForVisitors(_ mountPoint: String) -> Bool {
        ["/media/", "/run/media/", "/mnt/"].contains { mountPoint.hasPrefix($0) } || mountPoint == "/mnt"
    }

    /// - Parameter files: files that must stay readable (the image being written): a disk holding one is refused.
    public static func refusals(for d: LinuxDisk, needs: Int64, files: [String] = []) -> [LinuxDiskRefusal] {
        var why: [LinuxDiskRefusal] = []
        switch d.connection {
        case .virtual: why.append(.virtual)
        case .inside: why.append(.inside)
        case .eMMC: why.append(.builtInMemory)
        case .usb:
            if d.isRemovable != true { why.append(.fixedDisk) }
        case .sdCard: break                                  // the kernel calls the slot fixed; the card's type says SD
        }
        if why.isEmpty, !isDiskName(d.name) { why.append(.oddName) }
        for m in d.mounts where !isForVisitors(m.mountPoint) { why.append(.system(DiskPolicy.printable(m.mountPoint))) }
        if d.isSwap { why.append(.swap) }
        for h in d.holders { why.append(.builtOn(DiskPolicy.printable(h))) }
        for f in files where d.mounts.contains(where: { f.hasPrefix($0.mountPoint.hasSuffix("/") ? $0.mountPoint : $0.mountPoint + "/") }) {
            why.append(.holdsTheFile(DiskPolicy.printable(f)))
        }
        if d.sizeBytes <= 0 {
            why.append(.empty)
        } else {
            if d.isReadOnly != false { why.append(.readOnly) }
            if needs <= 0 || d.sizeBytes < needs {
                why.append(.tooSmall(need: needs))
            } else if d.sizeBytes > DiskPolicy.largestDisk {
                why.append(.tooLarge(limit: DiskPolicy.largestDisk))
            }
            let b = d.blockSize
            if b < 512 || b > 4096 || b & (b - 1) != 0 { why.append(.oddBlockSize(b)) }
        }
        var seen: Set<LinuxDiskRefusal> = []
        return why.filter { seen.insert($0).inserted }
    }
}

/// Reads the disks from the kernel's files. Opens no disk, runs no program and needs no privileges.
public enum LinuxDisks {
    /// Every whole disk, by name. `root` is "" for the real system; tests give a folder holding a made-up sys and proc.
    public static func all(root: String = "") -> [LinuxDisk] {
        let block = root + "/sys/block"
        let mounts = mountTable(text(root + "/proc/self/mountinfo") ?? "")
        let swaps = swapDevices(text(root + "/proc/swaps") ?? "")
        let btrfs = btrfsMembers(root: root)
        return names(in: block).sorted(by: naturalOrder).compactMap {
            disk($0, root: root, mounts: mounts, swaps: swaps, btrfs: btrfs)
        }
    }

    struct MountLine: Equatable { var number: String; var mountPoint: String; var source: String; var type: String }

    static func disk(_ name: String, root: String, mounts: [MountLine], swaps: Set<String>, btrfs: [Set<String>]) -> LinuxDisk? {
        let link = root + "/sys/block/" + name
        guard let real = realPath(link), let number = line(real + "/dev") else { return nil }
        let path = root.isEmpty ? real : String(real.dropFirst((realPath(root) ?? root).count))
        // Its parts: the folders inside it that say they're partitions.
        var members = [name: number]
        for p in names(in: real) where line(real + "/" + p + "/partition") != nil {
            members[p] = line(real + "/" + p + "/dev") ?? ""
        }
        var holders: [String] = names(in: real + "/holders")
        for p in members.keys where p != name { holders += names(in: real + "/" + p + "/holders") }
        // A btrfs over several disks names only one of them where it's mounted: the others count as mounted there too.
        var devices = Set(members.keys)
        for set in btrfs where !set.isDisjoint(with: devices) { devices.formUnion(set) }
        var found: [LinuxDisk.Mount] = []
        for m in mounts {
            let source = m.source.hasPrefix("/dev/") ? deviceName(m.source, root: root) : nil
            if let hit = members.first(where: { !$0.value.isEmpty && $0.value == m.number })?.key {
                found.append(.init(device: hit, mountPoint: m.mountPoint))
            } else if let source, devices.contains(source) {
                found.append(.init(device: source, mountPoint: m.mountPoint))
            }
        }
        let kind = line(real + "/device/type") ?? ""
        let sectors = Int64(line(real + "/size") ?? "") ?? 0
        let vendor = line(real + "/device/vendor") ?? ""
        return LinuxDisk(
            name: name, path: path, sequence: line(real + "/diskseq").flatMap { UInt64($0) }, number: number,
            sizeBytes: sectors > Int64.max / 512 ? 0 : sectors * 512,        // always counted in 512s, whatever its own sectors
            blockSize: Int(line(real + "/queue/logical_block_size") ?? "") ?? 0,
            isReadOnly: flag(line(real + "/ro")), isRemovable: flag(line(real + "/removable")),
            connection: connection(path: path, cardType: kind),
            vendor: vendor, model: line(real + "/device/model") ?? line(real + "/device/name") ?? "",
            labels: members.sorted { naturalOrder($0.key, $1.key) }.compactMap { label($0.value, root: root) },
            mounts: found, holders: Array(Set(holders)).sorted(),
            isSwap: swaps.contains { s in deviceName(s, root: root).map { members[$0] != nil } ?? false })
    }

    /// From where it hangs: ".../usb1/1-2/..." is USB, ".../mmc_host/mmc0/..." a card slot ("SD" is a card, "MMC" is
    /// soldered in), "/devices/virtual/..." no disk at all. Anything else is inside.
    static func connection(path: String, cardType: String) -> LinuxDisk.Connection {
        let parts = path.split(separator: "/").map(String.init)
        if parts.contains("virtual") { return .virtual }
        if parts.contains(where: { $0.hasPrefix("usb") && $0.count > 3 && $0.dropFirst(3).allSatisfy(\.isNumber) }) { return .usb }
        if parts.contains("mmc_host") { return cardType == "SD" ? .sdCard : .eMMC }
        return .inside
    }

    /// /proc/self/mountinfo: "36 35 8:17 / /media/leo/STICK rw,noatime shared:1 - vfat /dev/sdb1 rw". The kernel writes a
    /// space in a name as \040.
    static func mountTable(_ text: String) -> [MountLine] {
        text.split(separator: "\n").compactMap { l in
            let f = l.split(separator: " ", omittingEmptySubsequences: false).map(String.init)
            guard f.count >= 10, let dash = f.dropFirst(6).firstIndex(of: "-"), f.count > dash + 2 else { return nil }
            return MountLine(number: f[2], mountPoint: unescape(f[4]), source: unescape(f[dash + 2]), type: f[dash + 1])
        }
    }

    /// /proc/swaps' devices (a swap file is on a mounted disk, which the mounts already say).
    static func swapDevices(_ text: String) -> Set<String> {
        Set(text.split(separator: "\n").dropFirst().compactMap { l in
            guard let first = l.split(whereSeparator: { $0 == " " || $0 == "\t" }).first, first.hasPrefix("/dev/") else { return nil }
            return unescape(String(first))
        })
    }

    static func unescape(_ s: String) -> String {
        guard s.contains("\\") else { return s }
        let b = Array(s.utf8)
        var out: [UInt8] = []
        var i = 0
        while i < b.count {
            if b[i] == 0x5C, i + 3 < b.count, b[(i + 1)...(i + 3)].allSatisfy({ $0 >= 0x30 && $0 <= 0x37 }) {
                out.append(UInt8(truncatingIfNeeded: Int(b[i + 1] - 0x30) * 64 + Int(b[i + 2] - 0x30) * 8 + Int(b[i + 3] - 0x30)))
                i += 4
            } else {
                out.append(b[i])
                i += 1
            }
        }
        return String(decoding: out, as: UTF8.self)
    }

    /// Each mounted btrfs' member devices.
    static func btrfsMembers(root: String) -> [Set<String>] {
        let base = root + "/sys/fs/btrfs"
        return names(in: base).map { Set(names(in: base + "/" + $0 + "/devices")) }.filter { !$0.isEmpty }
    }

    /// "/dev/disk/by-uuid/..." or "/dev/mapper/x" -> "sdb1", "dm-0": what the kernel calls it.
    static func deviceName(_ path: String, root: String) -> String? {
        let real = realPath(root + path) ?? path
        return real.split(separator: "/").last.map(String.init)
    }

    /// The name of what's on a part, from udev's own record of it.
    static func label(_ number: String, root: String) -> String? {
        guard !number.isEmpty, let t = text(root + "/run/udev/data/b" + number) else { return nil }
        for l in t.split(separator: "\n") where l.hasPrefix("E:ID_FS_LABEL=") {
            let v = String(l.dropFirst("E:ID_FS_LABEL=".count))
            return v.isEmpty ? nil : v
        }
        return nil
    }

    static func flag(_ s: String?) -> Bool? { s == "1" ? true : s == "0" ? false : nil }

    /// "sda" < "sdb" < "sdaa"; "sdb2" < "sdb10".
    static func naturalOrder(_ a: String, _ b: String) -> Bool { a.compare(b, options: .numeric) == .orderedAscending }

    static func names(in folder: String) -> [String] { (try? FileManager.default.contentsOfDirectory(atPath: folder)) ?? [] }

    static func realPath(_ path: String) -> String? {
        guard let p = realpath(path, nil) else { return nil }
        defer { free(p) }
        return String(cString: p)
    }

    static func line(_ path: String) -> String? {
        guard let t = text(path) else { return nil }
        return t.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    /// A small file of the kernel's, read to its end (their sizes say 0 or 4096 whatever they hold). At most 4 MB.
    static func text(_ path: String) -> String? {
        let fd = FileIO.openFile(URL(fileURLWithPath: path))
        guard fd >= 0 else { return nil }
        defer { FileIO.closeFile(fd) }
        var out: [UInt8] = []
        var piece = [UInt8](repeating: 0, count: 65536)
        while out.count < 4 << 20 {
            let (n, code) = piece.withUnsafeMutableBytes { FileIO.read(fd, into: $0.baseAddress!, count: $0.count, at: Int64(out.count)) }
            if n < 0 { if code == EINTR { continue }; return nil }
            if n == 0 { break }
            out += piece[0..<n]
        }
        return String(decoding: out, as: UTF8.self)
    }
}
#endif
