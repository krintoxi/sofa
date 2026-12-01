import Foundation
@testable import ImagerKit
@testable import ImagerMac
import XCTest

/// The whole write, end to end, on a RAM disk the test attached itself: the same `WriteJob` the app runs, with two
/// differences only. The disk is opened directly (a disk image's device belongs to the user, so `authopen` isn't
/// needed), and the policy is told to accept this one RAM disk, which it otherwise refuses as a disk image.
final class WriteJobTests: XCTestCase {
    /// The policy, except that this RAM disk's being a disk image (and not saying where it is) is let through.
    private func allowOnly(_ ram: TestDisk) -> (DiskDescription, DiskSnapshot) -> [DiskRefusal] {
        { d, snap in
            guard d.bsdName == ram.bsd, d.model == "Disk Image", d.sizeBytes == ram.size else { return [.diskImage] }
            return snap.refusals(for: d, needs: TestCard.size).filter { $0 != .diskImage && $0 != .unknownLocation }
        }
    }

    func testWritesChecksAndEjectsARAMDisk() throws {
        let ram = try TestDisk(ramMegabytes: 64)
        defer { ram.detach() }
        // Something on it to unmount first, as an owner's card would have.
        try shell("/usr/sbin/diskutil", ["eraseDisk", "FAT32", "OLDCARD", "MBRFormat", ram.device])
        XCTAssertFalse(DiskList.mounts(on: ram.bsd).isEmpty)
        let confirmed = try XCTUnwrap(DiskList.snapshot().disk(ram.bsd))

        let card = TestCard.card()
        let job = WriteJob(card: card, disk: confirmed, opener: DirectOpener()) { try FileSource(url: card.url) }
        job.vet = allowOnly(ram)
        var stages: [String] = []
        var lastVerified: Int64 = 0
        try job.run { s in
            switch s {
            case .writing(let p):
                if stages.last != "\(p.phase)" { stages.append("\(p.phase)") }
                if p.phase == .verifying { lastVerified = p.done }
            default:
                stages.append("\(s)")
            }
        }
        // The plan is made once the disk is looked at again, before anything on it is unmounted.
        XCTAssertEqual(stages, ["checking", "preparing", "unmounting", "waitingForPassword", "writing", "finishing",
                                "verifying", "ejecting", "done"])
        XCTAssertEqual(lastVerified, TestCard.size)
        // Ejecting a disk image detaches it.
        let gone = Date().addingTimeInterval(10)
        while ram.exists && Date() < gone { usleep(100_000) }
        XCTAssertFalse(ram.exists, "\(ram.device) is still there after the eject")
    }

    /// The pipeline on the raw device, read back independently of the writer.
    func testWhatsOnTheDiskIsTheCard() throws {
        let ram = try TestDisk(ramMegabytes: 16)
        defer { ram.detach() }
        let fd = try DirectOpener().open(rawPath: ram.raw)
        defer { close(fd) }
        _ = fcntl(fd, F_NOCACHE, 1)
        let card = TestCard.card("multiblock.img.xz")
        try CardPipeline.run(source: try FileSource(url: card.url), device: FileDescriptorDevice(fd: fd), card: card,
                             diskSize: ram.size, sectorBytes: 512)
        XCTAssertEqual(try sha256(of: ram.raw, bytes: TestCard.size), TestCard.sha)
    }

    func testRefusesADiskThatChanged() throws {
        let ram = try TestDisk(ramMegabytes: 16)
        defer { ram.detach() }
        var confirmed = try XCTUnwrap(DiskList.snapshot().disk(ram.bsd))
        confirmed.appearanceTime = (confirmed.appearanceTime ?? 0) - 1       // as if it were another card
        let card = TestCard.card()
        let job = WriteJob(card: card, disk: confirmed, opener: DirectOpener()) { try FileSource(url: card.url) }
        job.vet = allowOnly(ram)
        XCTAssertThrowsError(try job.run { _ in }) { XCTAssertEqual($0 as? DiskOpError, .notTheSameDisk) }
    }

    func testThePolicyStopsItBeforeAnythingHappens() throws {
        let ram = try TestDisk(ramMegabytes: 64)
        defer { ram.detach() }
        try shell("/usr/sbin/diskutil", ["eraseDisk", "FAT32", "KEEPME", "MBRFormat", ram.device])
        let confirmed = try XCTUnwrap(DiskList.snapshot().disk(ram.bsd))
        let card = TestCard.card()
        // The real policy: a disk image is refused, and nothing is unmounted, opened or written.
        let job = WriteJob(card: card, disk: confirmed, opener: DirectOpener()) { try FileSource(url: card.url) }
        var stages: [WriteJob.Stage] = []
        XCTAssertThrowsError(try job.run { stages.append($0) }) {
            guard case .refused(let why)? = $0 as? JobError else { return XCTFail("\($0)") }
            XCTAssertTrue(why.contains(.diskImage))
        }
        XCTAssertEqual(stages, [.checking])
        XCTAssertTrue(DiskList.snapshot().disk(ram.bsd)?.volumes.contains { $0.name == "KEEPME" } ?? false)
    }

    /// If the device that opens isn't the disk confirmed (its number taken by another disk in between), the opened
    /// disk's own size gives it away and nothing is written.
    func testRefusesWhenTheOpenedDiskIsntTheConfirmedOne() throws {
        let ram = try TestDisk(ramMegabytes: 16)
        defer { ram.detach() }
        let other = try TestDisk(ramMegabytes: 32)
        defer { other.detach() }
        let confirmed = try XCTUnwrap(DiskList.snapshot().disk(ram.bsd))
        struct WrongOpener: DiskOpener {
            let path: String
            func open(rawPath: String) throws -> Int32 { try DirectOpener().open(rawPath: path) }
        }
        let card = TestCard.card()
        let job = WriteJob(card: card, disk: confirmed, opener: WrongOpener(path: other.raw)) { try FileSource(url: card.url) }
        job.vet = allowOnly(ram)
        XCTAssertThrowsError(try job.run { _ in }) { XCTAssertEqual($0 as? DiskOpError, .notTheSameDisk) }
        // Nothing reached the other disk.
        XCTAssertEqual(try sha256(of: other.raw, bytes: 1 << 20), try sha256(of: "/dev/zero", bytes: 1 << 20))
    }

    // MARK: EdgeVenture OS, and test builds

    /// A made-up disk with an EdgeVenture OS image's shape (a GPT with "esp" and "root"), its other bytes filled so
    /// that every megabyte differs.
    private func shapeDisk(megabytes: Int = 8) -> Data {
        func entry(_ type: String, _ first: UInt64, _ last: UInt64, _ name: String) -> Data {
            var e = Data(count: 128)
            e.replaceSubrange(0..<16, with: GPT.bytes(guid: type))
            e.put64(first, at: 32)
            e.put64(last, at: 40)
            for (i, u) in name.utf16.enumerated() { e.put16(u, at: 56 + i * 2) }
            return e
        }
        var d = Data(count: megabytes << 20)
        for i in stride(from: 1 << 20, to: d.count, by: 4096) { d.put32(UInt32(truncatingIfNeeded: i &* 2_654_435_761), at: i) }
        d[446 + 4] = 0xEE
        d.put32(1, at: 446 + 8)
        d.put32(UInt32(d.count / 512 - 1), at: 446 + 12)
        d[510] = 0x55
        d[511] = 0xAA
        d.replaceSubrange(512..<520, with: Data("EFI PART".utf8))
        d.put64(2, at: 512 + 72)
        d.put32(128, at: 512 + 80)
        d.put32(128, at: 512 + 84)
        d.replaceSubrange(1024..<1152, with: entry("C12A7328-F81F-11D2-BA4B-00A0C93EC93B", 2048, 4095, "esp"))
        d.replaceSubrange(1152..<1280, with: entry("4F68BCE3-E8CD-4DB1-96E7-FBCAF984B709", 4096, UInt64(d.count / 512 - 34), "root"))
        return d
    }

    private func scratch(_ name: String, _ data: Data) throws -> URL {
        let folder = FileManager.default.temporaryDirectory.appendingPathComponent("sofa-imager-evos-\(UUID().uuidString)")
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        let url = folder.appendingPathComponent(name)
        try data.write(to: url)
        addTeardownBlock { try? FileManager.default.removeItem(at: folder) }
        return url
    }

    /// An EdgeVenture OS image from a file on this Mac, through the app's own job, onto a bigger disk: what's on the
    /// disk is the file, byte for byte.
    func testWritesAnEdgeVentureOSImageFromAFile() throws {
        let disk = shapeDisk()
        let url = try scratch("edgeventure-os-installed-1.2.3-amd64.img", disk)
        let image = try EdgeVentureOS.read(try FileRandomAccess(url: url), name: url.lastPathComponent)
        XCTAssertEqual(image, EdgeVentureOSImage(chip: .x86_64, version: "1.2.3", bytes: 8 << 20, packed: false))
        let ram = try TestDisk(ramMegabytes: 64)
        defer { ram.detach() }
        let confirmed = try XCTUnwrap(DiskList.snapshot().disk(ram.bsd))
        let job = WriteJob.edgeVentureOS(url, image: image, disk: confirmed, opener: DirectOpener())
        XCTAssertEqual(job.title, "EdgeVenture OS 1.2.3 (x86-64)")
        job.vet = { d, snap in
            guard d.bsdName == ram.bsd, d.model == "Disk Image", d.sizeBytes == ram.size else { return [.diskImage] }
            return snap.refusals(for: d, needs: image.bytes).filter { $0 != .diskImage && $0 != .unknownLocation }
        }
        // Read back before the eject detaches the RAM disk: at the job's last stage but one.
        var onDisk = ""
        try job.run { stage in
            if stage == .ejecting { onDisk = (try? sha256(of: ram.raw, bytes: image.bytes)) ?? "unreadable" }
        }
        XCTAssertEqual(onDisk, sha256(disk))
        XCTAssertEqual(job.writtenSHA256, sha256(disk))
    }

    /// A test build is never written: not as an EdgeVenture OS image, not as an image of the owner's own, not from a
    /// list. The job stops before anything on the disk is unmounted, and the disk keeps what it had.
    func testATestBuildIsNeverWritten() throws {
        let disk = shapeDisk()
        let url = try scratch("edgeventure-os-installed-1.2.3-amd64-TEST.img", disk)
        let ram = try TestDisk(ramMegabytes: 64)
        defer { ram.detach() }
        try shell("/usr/sbin/diskutil", ["eraseDisk", "FAT32", "KEEPME", "MBRFormat", ram.device])
        let confirmed = try XCTUnwrap(DiskList.snapshot().disk(ram.bsd))
        let allow: (DiskDescription, DiskSnapshot) -> [DiskRefusal] = { d, snap in
            guard d.bsdName == ram.bsd, d.model == "Disk Image", d.sizeBytes == ram.size else { return [.diskImage] }
            return snap.refusals(for: d, needs: 8 << 20).filter { $0 != .diskImage && $0 != .unknownLocation }
        }
        let image = EdgeVentureOSImage(chip: .x86_64, version: "1.2.3", bytes: 8 << 20, packed: false)
        let card = Card(name: "EdgeVenture OS, test", summary: "", url: url, downloadSize: 8 << 20, extractSize: 8 << 20,
                        extractSHA256: sha256(disk), releaseDate: "", website: nil)
        let jobs = [
            WriteJob.edgeVentureOS(url, image: image, disk: confirmed, opener: DirectOpener()),
            WriteJob.image(url, kind: .diskImage(partitions: .gpt), bytes: 8 << 20, disk: confirmed, opener: DirectOpener()),
            WriteJob(card: card, disk: confirmed, opener: DirectOpener()) { RandomAccessSource(try FileRandomAccess(url: url)) },
        ]
        for job in jobs {
            job.vet = allow
            var stages: [WriteJob.Stage] = []
            XCTAssertThrowsError(try job.run { stages.append($0) }) {
                XCTAssertEqual($0 as? TestBuildError, .neverWritten(url.lastPathComponent))
                XCTAssertTrue(plainWords($0).contains("test build"))
            }
            XCTAssertEqual(stages, [.checking, .preparing])
        }
        XCTAssertTrue(DiskList.snapshot().disk(ram.bsd)?.volumes.contains { $0.name == "KEEPME" } ?? false)
    }

    /// The file is read again as the job starts: one swapped for another since it was chosen writes nothing.
    func testAnImageThatChangedSinceItWasChosenIsntWritten() throws {
        let url = try scratch("edgeventure-os-installed-1.2.3-amd64.img", shapeDisk())
        let ram = try TestDisk(ramMegabytes: 64)
        defer { ram.detach() }
        let confirmed = try XCTUnwrap(DiskList.snapshot().disk(ram.bsd))
        let shown = EdgeVentureOSImage(chip: .x86_64, version: "1.2.3", bytes: 4 << 20, packed: false)
        let job = WriteJob.edgeVentureOS(url, image: shown, disk: confirmed, opener: DirectOpener())
        job.vet = { _, _ in [] }
        XCTAssertThrowsError(try job.run { _ in }) { XCTAssertEqual($0 as? EdgeVentureOSError, .changed) }
        XCTAssertEqual(try sha256(of: ram.raw, bytes: 1 << 20), try sha256(of: "/dev/zero", bytes: 1 << 20))
    }
}
