#if !os(Windows)                                                // it reads Linux's own files, through links Windows won't make
import Foundation
@testable import ImagerKit
import XCTest

/// A made-up Linux: a folder with the kernel's files as they are on a real one (paths, spaces and all).
final class MadeUpLinux {
    let root: String
    init() throws {
        root = FileManager.default.temporaryDirectory.appendingPathComponent("edgeflash-linux-\(UUID().uuidString)").path
        try write("/proc/self/mountinfo", "")
        try write("/proc/swaps", "Filename\t\t\t\tType\t\tSize\t\tUsed\t\tPriority\n")
    }

    deinit { try? FileManager.default.removeItem(atPath: root) }

    func write(_ path: String, _ text: String) throws {
        let p = root + path
        try FileManager.default.createDirectory(atPath: (p as NSString).deletingLastPathComponent, withIntermediateDirectories: true)
        try Data(text.utf8).write(to: URL(fileURLWithPath: p))
    }

    func link(_ path: String, to target: String) throws {
        let p = root + path
        try FileManager.default.createDirectory(atPath: (p as NSString).deletingLastPathComponent, withIntermediateDirectories: true)
        try FileManager.default.createSymbolicLink(atPath: p, withDestinationPath: root + target)
    }

    static let usb = "/sys/devices/pci0000:00/0000:00:14.0/usb1/1-2/1-2:1.0/host6/target6:0:0/6:0:0:0/block/"

    func disk(_ name: String, at folder: String = usb, number: String, gigabytes: Double = 62, removable: String = "1",
              ro: String = "0", vendor: String = "SanDisk ", model: String = "Ultra           ", sequence: Int? = 9,
              parts: [(String, String)] = [], more: [String: String] = [:]) throws {
        let d = folder + name
        try link("/sys/block/" + name, to: d)
        try write(d + "/dev", number + "\n")
        try write(d + "/size", "\(Int64(gigabytes * 1e9) / 512)\n")
        try write(d + "/removable", removable + "\n")
        try write(d + "/ro", ro + "\n")
        try write(d + "/queue/logical_block_size", "512\n")
        if let sequence { try write(d + "/diskseq", "\(sequence)\n") }
        if !vendor.isEmpty { try write(d + "/device/vendor", vendor + "\n") }
        if !model.isEmpty { try write(d + "/device/model", model + "\n") }
        for (i, p) in parts.enumerated() {
            try write(d + "/" + p.0 + "/partition", "\(i + 1)\n")
            try write(d + "/" + p.0 + "/dev", p.1 + "\n")
        }
        for (k, v) in more { try write(d + "/" + k, v) }
    }

    func mounts(_ lines: [String]) throws { try write("/proc/self/mountinfo", lines.joined(separator: "\n") + "\n") }

    var disks: [LinuxDisk] { LinuxDisks.all(root: root) }
    func why(_ name: String, needs: Int64 = 5_000_000_000, files: [String] = []) throws -> [LinuxDiskRefusal] {
        LinuxDiskPolicy.refusals(for: try XCTUnwrap(disks.first { $0.name == name }), needs: needs, files: files)
    }
}

/// Which disks EdgeFlash may write on Linux, from the kernel's own files.
final class LinuxDisksTests: XCTestCase {
    func testAStickIsReadAndOffered() throws {
        let l = try MadeUpLinux()
        try l.disk("sdb", number: "8:16", parts: [("sdb1", "8:17"), ("sdb2", "8:18")])
        try l.write("/run/udev/data/b8:17", "S:disk/by-label/MY\\x20STICK\nE:ID_FS_LABEL=MY_STICK\nE:ID_FS_TYPE=vfat\n")
        try l.mounts(["22 1 259:2 / / rw,relatime shared:1 - ext4 /dev/nvme0n1p2 rw",
                      #"90 22 8:17 / /media/leo/MY\040STICK rw,nosuid shared:44 master:2 - vfat /dev/sdb1 rw,uid=1000"#])
        let d = try XCTUnwrap(l.disks.first)
        XCTAssertEqual(d.devicePath, "/dev/sdb")
        XCTAssertEqual(d.displayName, "SanDisk Ultra")
        XCTAssertEqual(LinuxDisk(name: "sdb", path: "", sizeBytes: 1, connection: .usb, vendor: "SanDisk", model: "SanDisk 3.2Gen1").displayName, "SanDisk 3.2Gen1")
        XCTAssertEqual(LinuxDisk(name: "sdb", path: "", sizeBytes: 1, connection: .usb).displayName, "sdb")
        XCTAssertEqual(d.connection, .usb)
        XCTAssertEqual(d.sizeBytes, 62_000_000_000)
        XCTAssertEqual(d.sequence, 9)
        XCTAssertEqual(d.mounts, [.init(device: "sdb1", mountPoint: "/media/leo/MY STICK")])
        XCTAssertEqual(d.contents, "\"MY_STICK\", mounted at /media/leo/MY STICK")
        XCTAssertTrue(d.path.hasPrefix("/sys/devices/pci0000:00/"), d.path)
        XCTAssertEqual(try l.why("sdb"), [])
        XCTAssertEqual(try l.why("sdb", needs: 63_000_000_000), [.tooSmall(need: 63_000_000_000)])
        XCTAssertEqual(try l.why("sdb", files: ["/media/leo/MY STICK/x.img"]), [.holdsTheFile("/media/leo/MY STICK/x.img")])
        XCTAssertEqual(try l.why("sdb", files: ["/media/leo/MY STICKER/x.img"]), [])
    }

    func testCardSlots() throws {
        let l = try MadeUpLinux()
        let mmc = "/sys/devices/platform/emmc2bus/fe340000.mmc/mmc_host/mmc0/mmc0:aaaa/block/"
        try l.disk("mmcblk0", at: mmc, number: "179:0", removable: "0", vendor: "", model: "",
                   more: ["device/type": "SD\n", "device/name": "SC64G\n"])
        XCTAssertEqual(l.disks[0].connection, .sdCard)
        XCTAssertEqual(l.disks[0].displayName, "SC64G")
        XCTAssertEqual(try l.why("mmcblk0"), [], "the kernel calls the slot fixed; the card in it says SD")
        let e = try MadeUpLinux()
        try e.disk("mmcblk1", at: mmc, number: "179:8", removable: "0", more: ["device/type": "MMC\n"])
        XCTAssertEqual(try e.why("mmcblk1"), [.builtInMemory])
        // A slot that doesn't say what's in it.
        let u = try MadeUpLinux()
        try u.disk("mmcblk1", at: mmc, number: "179:8", removable: "0")
        XCTAssertEqual(try u.why("mmcblk1"), [.builtInMemory])
    }

    func testDisksThatAreNeverOffered() throws {
        let l = try MadeUpLinux()
        try l.disk("sda", at: "/sys/devices/pci0000:00/0000:00:17.0/ata1/host0/target0:0:0/0:0:0:0/block/", number: "8:0", removable: "0")
        try l.disk("nvme0n1", at: "/sys/devices/pci0000:00/0000:00:1d.0/0000:03:00.0/nvme/nvme0/", number: "259:0", removable: "0")
        try l.disk("vda", at: "/sys/devices/pci0000:00/0000:00:03.0/virtio1/block/", number: "253:0", removable: "0")
        try l.disk("loop3", at: "/sys/devices/virtual/block/", number: "7:3", removable: "0")
        try l.disk("dm-0", at: "/sys/devices/virtual/block/", number: "252:0", removable: "0")
        try l.disk("sdc", number: "8:32", removable: "0")                       // a hard drive on USB
        try l.disk("sdd", number: "8:48", ro: "1")
        try l.disk("sde", number: "8:64", gigabytes: 1000)
        try l.disk("sdf", number: "8:80", gigabytes: 0)
        try l.disk("sdaa", number: "65:160")
        XCTAssertEqual(l.disks.map(\.name).sorted(), ["dm-0", "loop3", "nvme0n1", "sda", "sdaa", "sdc", "sdd", "sde", "sdf", "vda"])
        XCTAssertEqual(try l.why("sda"), [.inside])
        XCTAssertEqual(try l.why("nvme0n1"), [.inside])
        XCTAssertEqual(try l.why("vda"), [.inside])
        XCTAssertEqual(try l.why("loop3"), [.virtual])
        XCTAssertEqual(try l.why("dm-0"), [.virtual])
        XCTAssertEqual(try l.why("sdc"), [.fixedDisk])
        XCTAssertEqual(try l.why("sdd"), [.readOnly])
        XCTAssertEqual(try l.why("sde"), [.tooLarge(limit: DiskPolicy.largestDisk)])
        XCTAssertEqual(try l.why("sdf"), [.empty])
        XCTAssertEqual(try l.why("sdaa"), [])

        var out: [String] = []
        XCTAssertEqual(Reports.linuxDisks(l.disks) { out.append($0) }, 0)
        XCTAssertEqual(out.filter { $0.hasPrefix("  OFFERED") }.count, 1)
        XCTAssertFalse(out.contains { $0.contains("loop3") || $0.contains("dm-0") })
        XCTAssertTrue(out.contains("  2 left out that aren't disks of their own (loop devices and the like)."), "\(out)")
        XCTAssertTrue(out.contains("  1 with no card in it."), "\(out)")
    }

    /// Whatever the kernel doesn't say counts against the disk.
    func testWhatIsntSaidCountsAgainstIt() {
        let good = LinuxDisk(name: "sdb", path: "/x/usb1/y", sizeBytes: 8_000_000_000, connection: .usb)
        XCTAssertEqual(LinuxDiskPolicy.refusals(for: good, needs: 1), [])
        var d = good; d.isRemovable = nil
        XCTAssertEqual(LinuxDiskPolicy.refusals(for: d, needs: 1), [.fixedDisk])
        d = good; d.isReadOnly = nil
        XCTAssertEqual(LinuxDiskPolicy.refusals(for: d, needs: 1), [.readOnly])
        for size in [0, 256, 520, 8192] {
            d = good; d.blockSize = size
            XCTAssertEqual(LinuxDiskPolicy.refusals(for: d, needs: 1), [.oddBlockSize(size)])
        }
        for name in ["sdb1", "sd", "sdB", "sdb\n", "mmcblk", "mmcblk0p1", "mmcblk0boot0", "sr0", "nvme0n1", "../sdb", ""] {
            d = good; d.name = name
            XCTAssertEqual(LinuxDiskPolicy.refusals(for: d, needs: 1), [.oddName], name)
        }
        for (path, type, is_) in [("/sys/devices/pci0/usb2/2-1/block/sdb", "", LinuxDisk.Connection.usb),
                                  ("/sys/devices/pci0/usbish/block/sdb", "", .inside), ("/sys/devices/virtual/block/md0", "", .virtual),
                                  ("/sys/devices/x/mmc_host/mmc0/block/mmcblk0", "SDIO", .eMMC)] {
            XCTAssertEqual(LinuxDisks.connection(path: path, cardType: type), is_, path)
        }
    }

    /// The disk the system runs from is never offered, however it's mounted, even when it's a USB stick.
    func testTheSystemsOwnDiskIsRefused() throws {
        func stick(_ mounts: [String], _ set: (MadeUpLinux) throws -> Void = { _ in }) throws -> [LinuxDiskRefusal] {
            let l = try MadeUpLinux()
            try l.disk("sdb", number: "8:16", parts: [("sdb1", "8:17"), ("sdb2", "8:18")])
            try set(l)
            try l.mounts(mounts)
            return try l.why("sdb")
        }
        XCTAssertEqual(try stick(["22 1 8:18 / / rw - ext4 /dev/sdb2 rw", "23 22 8:17 / /boot/firmware rw - vfat /dev/sdb1 rw"]),
                       [.system("/"), .system("/boot/firmware")])
        // A live system, from the stick as a whole.
        XCTAssertEqual(try stick(["25 1 8:16 / /cdrom ro - iso9660 /dev/sdb ro"]), [.system("/cdrom")])
        XCTAssertEqual(try stick(["40 1 8:17 / /home rw - ext4 /dev/sdb1 rw"]), [.system("/home")])
        XCTAssertEqual(try stick(["40 1 8:17 / /mediathek rw - ext4 /dev/sdb1 rw"]), [.system("/mediathek")])
        // btrfs gives a number of its own: told by the device it names, through a link too.
        XCTAssertEqual(try stick(["30 1 0:29 /@ / rw - btrfs /dev/disk/by-uuid/abcd rw"]) {
            try $0.write("/dev/sdb2", "")
            try $0.link("/dev/disk/by-uuid/abcd", to: "/dev/sdb2")
        }, [.system("/")])
        // A btrfs over two disks names one of them; the other is part of it all the same.
        XCTAssertEqual(try stick(["30 1 0:29 /@ / rw - btrfs /dev/sdc1 rw"]) {
            try $0.write("/sys/fs/btrfs/abcd/devices/sdc1", "")
            try $0.write("/sys/fs/btrfs/abcd/devices/sdb2", "")
        }, [.system("/")])
        XCTAssertEqual(try stick([]) {
            try $0.write("/proc/swaps", "Filename Type Size Used Priority\n/dev/sdb2 partition 1 0 -2\n/swapfile file 1 0 -3\n")
        }, [.swap])
        XCTAssertEqual(try stick([]) { try $0.write(MadeUpLinux.usb + "sdb/sdb2/holders/dm-0", "") }, [.builtOn("dm-0")])
        // Someone else's mounts say nothing about it.
        XCTAssertEqual(try stick(["22 1 8:180 / / rw - ext4 /dev/sdbb rw", "31 1 0:5 / /dev rw - devtmpfs udev rw", "", "junk"]), [])
    }

    func testReadingTheKernelsText() {
        XCTAssertEqual(LinuxDisks.unescape(#"a\040b\134c\011"#), "a b\\c\t")
        XCTAssertEqual(LinuxDisks.unescape(#"a\04"#), #"a\04"#)
        let m = LinuxDisks.mountTable("36 35 98:0 /mnt1 /mnt2 rw,noatime master:1 propagate_from:2 - ext3 /dev/root rw,errors=continue")
        XCTAssertEqual(m, [.init(number: "98:0", mountPoint: "/mnt2", source: "/dev/root", type: "ext3")])
        XCTAssertNil(LinuxDisks.text("/no/such/file"))
    }
}

/// The write on Linux, step by step, with a stand-in for the system: nothing here opens a disk.
final class LinuxWriteJobTests: XCTestCase {
    final class StandIn: LinuxDiskSystem {
        final class Opened: OpenLinuxDisk {
            let device: BlockDevice
            var sizeBytes: Int64, blockSize = 512, number: String, sequence: UInt64?
            let did: (String) -> Void
            init(_ d: LinuxDisk, _ device: BlockDevice, _ did: @escaping (String) -> Void) {
                self.device = device; sizeBytes = d.sizeBytes; number = d.number; sequence = d.sequence; self.did = did
            }
            func eject() -> Bool { did("eject"); return true }
            func close() { did("close") }
        }

        let temp: TempDisk
        let device: RecordingDevice
        var now: LinuxDisk
        var opened: ((Opened) -> Void)?
        var unmountFails = false
        var openFails: LinuxDiskError?
        private(set) var did: [String] = []

        init(_ d: LinuxDisk) throws {
            temp = try TempDisk(size: d.sizeBytes)
            device = RecordingDevice(FileDescriptorDevice(fd: temp.fd))
            now = d
        }
        func disks() -> [LinuxDisk] { [now] }
        func unmount(_ mountPoint: String) throws {
            did.append("unmount \(mountPoint)")
            if unmountFails { throw LinuxDiskError.unmountFailed(mountPoint, EBUSY) }
        }
        func open(_ disk: LinuxDisk) throws -> OpenLinuxDisk {
            did.append("open \(disk.devicePath)")
            if let openFails { throw openFails }
            let o = Opened(disk, device) { self.did.append($0) }
            opened?(o)
            return o
        }
        var untouched: Bool { device.writes.isEmpty && temp.contents().allSatisfy { $0 == 0xEE } }
    }

    let image = noise(3 << 20 + 700, seed: 51)
    let stick = LinuxDisk(name: "sdb", path: "/sys/devices/x/usb1/block/sdb", sequence: 4, sizeBytes: 8 << 20, connection: .usb,
                          mounts: [.init(device: "sdb1", mountPoint: "/media/a"), .init(device: "sdb2", mountPoint: "/media/a/b")])

    private func job(_ s: StandIn, needs: Int64 = 1 << 20, confirmed: LinuxDisk? = nil) -> LinuxWriteJob {
        LinuxWriteJob(disk: confirmed ?? stick, needs: needs, system: s) { [image] _ in
            WritePlan(name: "x", size: Int64(image.count), sha256: nil, packed: false, downloads: false) {
                RandomAccessSource(DataRandomAccess(image))
            }
        }
    }

    func testAWholeWrite() throws {
        let s = try StandIn(stick)
        var last: LinuxWriteJob.Stage?
        XCTAssertEqual(try job(s).run { last = $0 }, sha256(image))
        XCTAssertEqual(s.did, ["unmount /media/a/b", "unmount /media/a", "open /dev/sdb", "eject", "close"], "the inner mount goes first")
        XCTAssertEqual(last, .done(ejected: true))
        XCTAssertEqual(s.temp.contents().prefix(image.count), image)
    }

    func testAnythingThatChangedStopsItBeforeADiskIsTouched() throws {
        let changes: [(inout LinuxDisk) -> Void] = [
            { $0.sequence = 5 }, { $0.sizeBytes += 512 }, { $0.model = "Other" }, { $0.path += "x" }, { $0.number = "8:32" },
        ]
        for change in changes {
            let s = try StandIn(stick)
            change(&s.now)
            XCTAssertThrowsError(try job(s).run { _ in }) { XCTAssertEqual($0 as? LinuxDiskError, .notTheSameDisk) }
            XCTAssertTrue(s.untouched && s.did.isEmpty)
        }
        // Mounted as the system's since: refused by the rule, looked at again.
        let s = try StandIn(stick)
        s.now.mounts = [.init(device: "sdb1", mountPoint: "/srv")]
        XCTAssertThrowsError(try job(s).run { _ in }) { XCTAssertEqual($0 as? LinuxDiskError, .refused([.system("/srv")])) }
        XCTAssertTrue(s.untouched && s.did.isEmpty)
        s.now.name = "sdc"
        XCTAssertThrowsError(try job(s).run { _ in }) { XCTAssertEqual($0 as? LinuxDiskError, .gone("/dev/sdb")) }
    }

    /// What opened is another disk than the one confirmed (swapped in the last instant): not a byte is written.
    func testWhatOpenedMustBeWhatWasConfirmed() throws {
        let changes: [(StandIn.Opened) -> Void] = [
            { $0.sequence = 5 }, { $0.sizeBytes -= 512 }, { $0.blockSize = 4096 }, { $0.number = "8:32" },
        ]
        for change in changes {
            let s = try StandIn(stick)
            s.opened = change
            XCTAssertThrowsError(try job(s).run { _ in }) { XCTAssertEqual($0 as? LinuxDiskError, .notTheSameDisk) }
            XCTAssertTrue(s.untouched)
            XCTAssertEqual(s.did.last, "close")
        }
        // An older kernel doesn't count disks: the rest still has to agree.
        let s = try StandIn(stick)
        s.opened = { $0.sequence = nil }
        XCTAssertNoThrow(try job(s).run { _ in })
    }

    func testAVolumeInUseOrADiskHeldStopsIt() throws {
        let s = try StandIn(stick)
        s.unmountFails = true
        XCTAssertThrowsError(try job(s).run { _ in }) { XCTAssertEqual($0 as? LinuxDiskError, .unmountFailed("/media/a/b", EBUSY)) }
        XCTAssertTrue(s.untouched)
        XCTAssertEqual(s.did, ["unmount /media/a/b"])
        let h = try StandIn(stick)
        h.openFails = .inUse
        XCTAssertThrowsError(try job(h).run { _ in }) { XCTAssertEqual($0 as? LinuxDiskError, .inUse) }
        XCTAssertTrue(h.untouched)
        XCTAssertEqual(h.did.last, "open /dev/sdb", "nothing was opened, so there's nothing to close")
    }

    func testStopping() throws {
        let s = try StandIn(stick)
        let before = job(s)
        before.cancel()
        XCTAssertThrowsError(try before.run { _ in }) { XCTAssertEqual($0 as? LinuxDiskError, .stoppedBefore) }
        XCTAssertTrue(s.untouched && s.did.isEmpty)
        let during = job(s)
        XCTAssertThrowsError(try during.run { if case .writing(let p) = $0, p.done >= 1 << 20 { during.cancel() } }) {
            XCTAssertEqual($0 as? WriteError, .cancelled)
        }
        XCTAssertTrue(s.temp.contents().prefix(1 << 20).allSatisfy { $0 == 0 }, "left blank")
        XCTAssertEqual(s.did.last, "close")
        XCTAssertFalse(s.did.contains("eject"))
    }

    func testTooBigForTheDisk() throws {
        let s = try StandIn(stick)
        XCTAssertThrowsError(try job(s, needs: 9 << 20).run { _ in }) { XCTAssertEqual($0 as? LinuxDiskError, .refused([.tooSmall(need: 9 << 20)])) }
        XCTAssertTrue(s.untouched && s.did.isEmpty)
    }

    // MARK: What --write writes

    private func find(_ what: String, _ line: [String] = []) throws -> WriteRequest {
        struct NoNetwork: CatalogFetcher {
            func text(_ url: URL) async throws -> String { throw DownloadError.http(404) }
            func length(_ url: URL) async throws -> Int64 { throw DownloadError.http(404) }
        }
        return try WriteRequest.find(what, choices: CommandLineChoices(["x"] + line, environment: [:]), fetcher: NoNetwork())
    }

    func testFindingWhatToWrite() throws {
        let packed = try find(Fixture.url("multiblock.img.xz").path)
        XCTAssertEqual(packed.needs, Fixture.cardSize)
        XCTAssertEqual(packed.title, "multiblock.img.xz")
        XCTAssertTrue(try XCTUnwrap(packed.file).hasSuffix("multiblock.img.xz"))
        XCTAssertEqual(try packed.plan(8 << 20, 512).packed, true)
        XCTAssertEqual(try find(Fixture.url("edgeventure-os-shape-arm64.img.xz").path).title, "EdgeVenture OS (Arm64)")

        let list = ["--list", Fixture.url("sofa-box.rpi-imager-manifest").path]
        XCTAssertEqual(try find("sofa-box", list).title, "Sofa Box OS 1.1.55")
        XCTAssertEqual(try find("sofa-box:1.1.54", list).title, "Sofa Box OS 1.1.54")
        XCTAssertEqual(try find("sofa-box:1.1.56", list).title, "Sofa Box OS 1.1.56, newest build (testing)")
        XCTAssertThrowsError(try find("sofa-box:1.1.5", list), "part of a version isn't one")
        XCTAssertThrowsError(try find("sofa-box", ["--for", "dvd"])) { XCTAssertEqual($0 as? WriteRequest.Problem, .onADisc) }
        XCTAssertThrowsError(try find("edgeventure-os")) { XCTAssertEqual($0 as? WriteRequest.Problem, .noList) }
        XCTAssertThrowsError(try find("debian")) { XCTAssertEqual($0 as? DownloadError, .http(404)) }
        XCTAssertThrowsError(try find("nonsense")) { XCTAssertEqual($0 as? WriteRequest.Problem, .unknown("nonsense")) }
        XCTAssertThrowsError(try find("/no/such.img")) { XCTAssertEqual($0 as? WriteRequest.Problem, .noFile("/no/such.img")) }
    }

    /// A test build is refused by its name, and through a link with an innocent one.
    func testATestBuildIsNeverWrittenThroughALinkEither() throws {
        let l = try MadeUpLinux()
        try l.write("/a-TEST.img", "x")
        try l.link("/fine.img", to: "/a-TEST.img")
        for f in ["/a-TEST.img", "/fine.img"] {
            XCTAssertThrowsError(try find(l.root + f), f) { XCTAssertTrue($0 is TestBuildError, "\($0)") }
        }
        try noise(70_000, seed: 52).write(to: URL(fileURLWithPath: l.root + "/junk.img"))
        XCTAssertThrowsError(try find(l.root + "/junk.img")) { XCTAssertEqual($0 as? WriteRequest.Problem, .cantBeWritten(ImageKind.unknown.summary)) }
    }

    func testEveryRefusalHasWords() {
        let all: [LinuxDiskRefusal] = [.oddName, .virtual, .inside, .builtInMemory, .fixedDisk, .readOnly, .system("/"), .swap, .builtOn("dm-0"),
                                       .holdsTheFile("x"), .empty, .tooSmall(need: 1), .tooLarge(limit: 1), .oddBlockSize(1)]
        XCTAssertEqual(Set(all.map(\.text)).count, all.count)
        let errors: [LinuxDiskError] = [.gone("x"), .notTheSameDisk, .refused(all), .notAdministrator, .unmountFailed("x", EBUSY), .inUse,
                                        .openFailed(EIO), .stoppedBefore]
        for e in errors { XCTAssertEqual(ErrorWords.text(e), e.description) }
    }
}
#endif
