import Foundation
@testable import ImagerKit
import XCTest

/// A made-up disk with an EdgeVenture OS image's shape (a GPT with "esp" and "root") and nothing on it.
enum ShapeDisk {
    static let esp = "C12A7328-F81F-11D2-BA4B-00A0C93EC93B"
    static let linuxData = "0FC63DAF-8483-4772-8E79-3D69D8477DE4"

    static func entry(_ type: String, _ first: UInt64, _ last: UInt64, _ name: String) -> Data {
        var e = Data(count: 128)
        e.replaceSubrange(0..<16, with: GPT.bytes(guid: type))
        e.put64(first, at: 32)
        e.put64(last, at: 40)
        for (i, u) in name.utf16.enumerated() { e.put16(u, at: 56 + i * 2) }
        return e
    }

    /// `megabytes` of zeros with a protective MBR and a GPT of `entries`.
    static func disk(megabytes: Int = 4, entries: [Data]) -> Data {
        var d = Data(count: megabytes << 20)
        d[446 + 4] = 0xEE
        d.put32(1, at: 446 + 8)
        d.put32(UInt32(d.count / 512 - 1), at: 446 + 12)
        d[510] = 0x55
        d[511] = 0xAA
        d.replaceSubrange(512..<520, with: Data("EFI PART".utf8))
        d.put64(2, at: 512 + 72)
        d.put32(128, at: 512 + 80)
        d.put32(128, at: 512 + 84)
        for (i, e) in entries.enumerated() { d.replaceSubrange(1024 + i * 128..<1152 + i * 128, with: e) }
        return d
    }

    static func ours(_ chip: EdgeVentureOSImage.Chip, megabytes: Int = 4) -> Data {
        let last = UInt64(megabytes << 20) / 512 - 34
        return disk(megabytes: megabytes, entries: [entry(esp, 2048, 4095, "esp"), entry(chip.rootType, 4096, last, "root")])
    }
}

/// Every system of ours the Imager writes, the rule that a test build is never written, and what an EdgeVenture OS
/// image is.
final class OurSystemsTests: XCTestCase {
    func testEachOfOurSystemsHasItsOwnNameAndOneLine() {
        let all = OurSystems.all
        XCTAssertEqual(all.map(\.id), ["sofa-box-pi", "sofa-box-pc", "sofa-box-dvd", "edgeventure-os-x86_64",
                                       "edgeventure-os-arm64"])
        XCTAssertEqual(Set(all.map(\.name)).count, all.count, "each has a name of its own")
        for s in all {
            XCTAssertFalse(s.summary.isEmpty, s.id)
            XCTAssertFalse(s.summary.contains("\n"), s.id)
            XCTAssertLessThanOrEqual(s.summary.count, 110, s.id)
            XCTAssertTrue(s.name.hasPrefix("Sofa Box OS") || s.name.hasPrefix("EdgeVenture OS"), s.name)
        }
        // Every Sofa Box OS the list carries, and EdgeVenture OS for both chips.
        XCTAssertEqual(all.compactMap { s -> CardTarget? in if case .list(let t) = s.from { return t } else { return nil } },
                       CardTarget.allCases)
        XCTAssertEqual(all.compactMap { s -> EdgeVentureOSImage.Chip? in
            if case .imageFile(let c) = s.from { return c } else { return nil }
        }, EdgeVentureOSImage.Chip.allCases)
        XCTAssertEqual(OurSystems.system("edgeventure-os-x86_64")?.name, "EdgeVenture OS for a PC")
        let report = OurSystems.report()
        for s in all {
            XCTAssertTrue(report.contains(s.name), s.name)
            XCTAssertTrue(report.contains(s.summary), s.name)
        }
        XCTAssertEqual(report.split(separator: "\n").count, 1 + all.count * 2)
    }

    func testATestBuildIsToldByItsName() {
        for name in ["edgeventure-os-installed-1.2.3-amd64-TEST.img", "edgeventure-os-installed-1.2.3-arm64-TEST.img",
                     "x-test.img", "x-Test.IMG", "sofa-box-os-1.2.3-pc-TEST.img.xz", "-TEST.img"] {
            XCTAssertTrue(TestBuild.isOne(name), name)
            XCTAssertThrowsError(try TestBuild.refuse(name), name) {
                XCTAssertEqual($0 as? TestBuildError, .neverWritten(name))
            }
        }
        for name in ["edgeventure-os-installed-1.2.3-amd64.img", "edgeventure-os-installed-1.2.3-arm64.img.xz",
                     "TEST.img", "latest.img", "contest.img", "x-TEST.iso", "x-TEST.img.zip", "x-TEST.img\n", ""] {
            XCTAssertFalse(TestBuild.isOne(name), name)
            XCTAssertNoThrow(try TestBuild.refuse(name), name)
        }
        XCTAssertTrue(TestBuildError.neverWritten("a-TEST.img").description.contains("never written"))
    }

    func testReadsAnEdgeVentureOSImage() throws {
        let pc = try EdgeVentureOS.read(DataRandomAccess(ShapeDisk.ours(.x86_64)), name: "edgeventure-os-installed-1.2.3-amd64.img")
        XCTAssertEqual(pc, EdgeVentureOSImage(chip: .x86_64, version: "1.2.3", bytes: 4 << 20, packed: false))
        XCTAssertEqual(pc.title, "EdgeVenture OS 1.2.3 (x86-64)")
        XCTAssertTrue(pc.summary.contains("a PC that starts by UEFI"))
        let arm = try EdgeVentureOS.read(DataRandomAccess(ShapeDisk.ours(.arm64, megabytes: 8)), name: "edgeventure-os-installed-1.2.10-arm64.img")
        XCTAssertEqual(arm, EdgeVentureOSImage(chip: .arm64, version: "1.2.10", bytes: 8 << 20, packed: false))
        XCTAssertTrue(arm.summary.contains("not a Raspberry Pi"))
        // The disk says which chip; a name that says nothing is fine, and has no version to show.
        let plain = try EdgeVentureOS.read(DataRandomAccess(ShapeDisk.ours(.arm64)), name: "disk.img")
        XCTAssertEqual(plain.chip, .arm64)
        XCTAssertEqual(plain.title, "EdgeVenture OS (Arm64)")
        // The inspector still sees a disk image written whole.
        XCTAssertEqual(try ImageInspector.inspect(DataRandomAccess(ShapeDisk.ours(.x86_64))), .diskImage(partitions: .gpt))
    }

    func testTheNameAndTheDiskMustAgree() {
        XCTAssertThrowsError(try EdgeVentureOS.read(DataRandomAccess(ShapeDisk.ours(.arm64)), name: "edgeventure-os-installed-1.2.3-amd64.img")) {
            XCTAssertEqual($0 as? EdgeVentureOSError, .chipMismatch(name: .x86_64, disk: .arm64))
        }
        XCTAssertThrowsError(try EdgeVentureOS.read(DataRandomAccess(ShapeDisk.ours(.x86_64)), name: "evos-aarch64.img")) {
            XCTAssertEqual($0 as? EdgeVentureOSError, .chipMismatch(name: .arm64, disk: .x86_64))
        }
        XCTAssertEqual(EdgeVentureOSImage.Chip.named(in: "a-x86_64.img"), .x86_64)
        XCTAssertEqual(EdgeVentureOSImage.Chip.named(in: "a-ARM64.img.xz"), .arm64)
        XCTAssertNil(EdgeVentureOSImage.Chip.named(in: "a.img"))
        XCTAssertNil(EdgeVentureOSImage.Chip.named(in: "amd64-or-arm64.img"))
    }

    func testATestBuildIsRefusedBeforeItsRead() {
        // A perfectly good disk: its name alone refuses it.
        XCTAssertThrowsError(try EdgeVentureOS.read(DataRandomAccess(ShapeDisk.ours(.x86_64)),
                                                    name: "edgeventure-os-installed-1.2.3-amd64-TEST.img")) {
            XCTAssertEqual($0 as? TestBuildError, .neverWritten("edgeventure-os-installed-1.2.3-amd64-TEST.img"))
        }
    }

    func testOtherDisksArentEdgeVentureOS() {
        func refused(_ d: Data, _ why: EdgeVentureOSError = .notOurs, file: StaticString = #filePath, line: UInt = #line) {
            XCTAssertThrowsError(try EdgeVentureOS.read(DataRandomAccess(d), name: "some.img"), file: file, line: line) {
                XCTAssertEqual($0 as? EdgeVentureOSError, why, file: file, line: line)
            }
        }
        let esp = ShapeDisk.entry(ShapeDisk.esp, 2048, 4095, "esp")
        let root = ShapeDisk.entry(EdgeVentureOSImage.Chip.x86_64.rootType, 4096, 8157, "root")
        refused(noise(200_000, seed: 3))
        refused(Data(count: 100))
        refused(ShapeDisk.disk(entries: []))
        // Another Linux's disk: an EFI partition and a plain Linux partition, or ours by name but not by type.
        refused(ShapeDisk.disk(entries: [ShapeDisk.entry(ShapeDisk.esp, 2048, 4095, "EFI System Partition"),
                                         ShapeDisk.entry(ShapeDisk.linuxData, 4096, 8157, "root")]))
        refused(ShapeDisk.disk(entries: [esp, ShapeDisk.entry(ShapeDisk.linuxData, 4096, 8157, "root")]))
        refused(ShapeDisk.disk(entries: [esp, ShapeDisk.entry(EdgeVentureOSImage.Chip.x86_64.rootType, 4096, 8157, "rootfs")]))
        refused(ShapeDisk.disk(entries: [ShapeDisk.entry(ShapeDisk.linuxData, 2048, 4095, "esp"), root]))
        refused(ShapeDisk.disk(entries: [root]))
        // An MBR disk (Sofa Box OS's own card is one).
        var mbr = Data(count: 1 << 20)
        mbr[446 + 4] = 0x0C
        mbr.put32(8192, at: 446 + 8)
        mbr.put32(1000, at: 446 + 12)
        mbr[510] = 0x55
        mbr[511] = 0xAA
        refused(mbr)
        // Ours, cut short: the root partition runs past the file's end.
        refused(ShapeDisk.ours(.x86_64).prefix(2 << 20), .damaged)
        refused(ShapeDisk.ours(.x86_64) + Data(count: 100), .damaged)
    }

    /// A packed image (`.img.xz`): the partition table is read from the first bytes unpacked, the size from the index.
    func testEachChipIsFoundByItsRootType() {
        for c in EdgeVentureOSImage.Chip.allCases { XCTAssertEqual(EdgeVentureOS.chip(rootType: c.rootType), c) }
        XCTAssertNotEqual(EdgeVentureOSImage.Chip.x86_64.rootType, EdgeVentureOSImage.Chip.arm64.rootType)
        XCTAssertNil(EdgeVentureOS.chip(rootType: ShapeDisk.linuxData))
        XCTAssertNil(EdgeVentureOS.chip(rootType: ""))
    }

    func testAPackedImage() throws {
        let name = "edgeventure-os-shape-arm64.img.xz"
        let f = try FileRandomAccess(url: Fixture.url(name))
        XCTAssertEqual(try EdgeVentureOS.read(f, name: name),
                       EdgeVentureOSImage(chip: .arm64, version: "", bytes: 4 << 20, packed: true))
        let head = try EdgeVentureOS.unpackedHead(f, count: 65536)
        XCTAssertEqual(head.count, 65536)
        XCTAssertEqual(GPT.partitions(head), GPT.partitions(ShapeDisk.ours(.arm64).prefix(65536)),
                       "the fixture has the partitions of the disk the tests make")
        XCTAssertThrowsError(try EdgeVentureOS.read(f, name: "edgeventure-os-installed-1.2.3-arm64-TEST.img.xz")) {
            XCTAssertTrue($0 is TestBuildError)
        }
        // A packed card that isn't ours (the Sofa Box test card).
        let card = try FileRandomAccess(url: Fixture.url("multiblock.img.xz"))
        XCTAssertThrowsError(try EdgeVentureOS.read(card, name: "multiblock.img.xz")) {
            XCTAssertEqual($0 as? EdgeVentureOSError, .notOurs)
        }
    }

    func testGUIDsAsADiskKeepsThem() {
        let d = GPT.bytes(guid: ShapeDisk.esp)
        XCTAssertEqual([UInt8](d), [0x28, 0x73, 0x2A, 0xC1, 0x1F, 0xF8, 0xD2, 0x11, 0xBA, 0x4B, 0x00, 0xA0, 0xC9, 0x3E, 0xC9, 0x3B])
        XCTAssertEqual(GPT.guid(d), ShapeDisk.esp)
        let parts = GPT.partitions(ShapeDisk.ours(.x86_64).prefix(65536))
        XCTAssertEqual(parts, [GPT.Partition(type: ShapeDisk.esp, name: "esp", first: 2048, last: 4095),
                               GPT.Partition(type: "4F68BCE3-E8CD-4DB1-96E7-FBCAF984B709", name: "root", first: 4096, last: 8158)])
        // Entries said to lie past what was read: none, never a read out of bounds.
        var far = ShapeDisk.ours(.x86_64).prefix(65536)
        far.put64(127, at: 512 + 72)
        XCTAssertEqual(GPT.partitions(far), [])
        far.put64(1 << 40, at: 512 + 72)
        XCTAssertEqual(GPT.partitions(far), [])
        XCTAssertEqual(GPT.partitions(Data(count: 1024)), [])
    }

    // MARK: in a list

    private func entry(_ name: String, _ file: String, _ devices: [String]) -> [String: Any] {
        ["name": name, "description": "x", "url": "https://example.org/downloads/" + file,
         "extract_size": 3_076_521_984, "image_download_size": 900_000_000,
         "extract_sha256": String(repeating: "ab", count: 32), "release_date": "2026-12-01",
         "devices": devices, "init_format": "none"]
    }

    func testEdgeVentureOSInAList() throws {
        let doc: [String: Any] = ["os_list": [
            entry("EdgeVenture OS 1.2.3 for a PC", "edgeventure-os-installed-1.2.3-amd64.img.xz", ["edgeventure-os-x86_64"]),
            entry("EdgeVenture OS 1.2.3 for an Arm computer", "edgeventure-os-installed-1.2.3-arm64.img.xz", ["edgeventure-os-arm64"]),
            entry("EdgeVenture OS 1.2.3 for a PC, test", "edgeventure-os-installed-1.2.3-amd64-TEST.img.xz", ["edgeventure-os-x86_64"]),
            entry("Sofa Box OS 9.9.9", "sofa-box-os-9.9.9.img.xz", ["pi5-64bit"]),
            entry("Sofa Box OS 9.9.9 for a PC (testing)", "sofa-box-os-9.9.9-pc.img.xz", ["sofa-box-pc-x86_64"]),
            entry("No devices", "something.img.xz", []),
        ]]
        let data = try JSONSerialization.data(withJSONObject: doc)
        let ours = try EdgeVentureOSList.parse(data)
        XCTAssertEqual(ours.all.map(\.name), ["EdgeVenture OS 1.2.3 for a PC", "EdgeVenture OS 1.2.3 for an Arm computer"])
        XCTAssertEqual(ours.newest?.extractSize, 3_076_521_984)
        XCTAssertTrue(ours.all.allSatisfy(\.isPacked))
        XCTAssertTrue(ours.skipped.contains("EdgeVenture OS 1.2.3 for a PC, test: a test build, never written"))
        XCTAssertTrue(ours.skipped.contains("Sofa Box OS 9.9.9: not EdgeVenture OS"))
        XCTAssertTrue(ours.skipped.contains("No devices: not EdgeVenture OS"))
        // Sofa Box OS's choices never show EdgeVenture OS, and the other way round.
        XCTAssertEqual(try CardListParser.parse(data).all.map(\.name), ["Sofa Box OS 9.9.9", "No devices"])
        XCTAssertEqual(try CardListParser.parse(data, for: .pc).all.map(\.name), ["Sofa Box OS 9.9.9 for a PC (testing)"])
        XCTAssertThrowsError(try EdgeVentureOSList.parse(Fixture.data("sofa-box.rpi-imager-manifest"))) {
            XCTAssertEqual($0 as? CardListError, .noEdgeVentureOS)
        }
    }

    /// A test build named in any list is left out: a Pi's, a PC's, a file on this computer.
    func testNoListOffersATestBuild() throws {
        let test = entry("Sofa Box OS 9.9.9", "sofa-box-os-9.9.9-TEST.img.xz", ["pi5-64bit"])
        XCTAssertThrowsError(try CardListParser.parse(try JSONSerialization.data(withJSONObject: ["os_list": [test]]))) {
            XCTAssertEqual($0 as? CardListError, .noCards)
        }
        var local = entry("EdgeVenture OS, test", "x", ["edgeventure-os-arm64"])
        local["url"] = "file:///tmp/edgeventure-os-installed-1.2.3-arm64-test.img.xz"
        XCTAssertThrowsError(try EdgeVentureOSList.parse(try JSONSerialization.data(withJSONObject: ["os_list": [local]]),
                                                         allowLocalFiles: true)) {
            XCTAssertEqual($0 as? CardListError, .noEdgeVentureOS)
        }
    }
}
