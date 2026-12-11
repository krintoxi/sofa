import Foundation
@testable import ImagerKit
import XCTest

/// The write-and-verify engine on a plain file standing in for a disk.
final class CardWriterTests: XCTestCase {
    let diskSize: Int64 = 4 << 20
    let mb: Int64 = 1 << 20

    private func run(_ card: Card, disk: TempDisk, device: BlockDevice? = nil, sector: Int = 512,
                     cancelAfter: Int64? = nil, endTimeout: Double = 10) throws {
        var written: Int64 = 0
        try CardPipeline.run(source: try FileSource(url: card.url),
                             device: device ?? FileDescriptorDevice(fd: disk.fd), card: card, diskSize: disk.size,
                             sectorBytes: sector, endTimeout: endTimeout,
                             progress: { p in if p.phase == .writing { written = p.done } },
                             isCancelled: { cancelAfter.map { written >= $0 } ?? false })
    }

    private func card(on disk: TempDisk) -> Data { disk.contents().prefix(Int(Fixture.cardSize)) }

    func testWritesAndChecksTheCard() throws {
        for file in ["multiblock.img.xz", "multistream.img.xz"] {
            let disk = try TempDisk(size: diskSize)
            try run(Fixture.card(file), disk: disk)
            let all = disk.contents()
            XCTAssertEqual(sha256(all.prefix(Int(Fixture.cardSize))), Fixture.cardSHA256, file)
            // Exactly as far as the card reaches: nothing after its last sector is touched, but the disk's last
            // megabyte (where an old GPT keeps its backup), which is blanked.
            XCTAssertTrue(all[Int(Fixture.cardSize)..<Int(3 * mb)].allSatisfy { $0 == 0xEE }, file)
            XCTAssertTrue(all.suffix(from: Int(3 * mb)).allSatisfy { $0 == 0 }, file)
        }
    }

    /// Our unpacker hands the writer up to 2 MiB at a time (Apple's, 1 MiB): the writer takes a piece of any size,
    /// all of the card in one call or in odd pieces, and the card is the same.
    func testOurUnpackersPiecesOfAnySizeWriteTheSameCard() throws {
        let dec = try XZUnpacker()
        var whole = Data()
        try dec.feed(Fixture.data("multiblock.img.xz")) { whole.append(contentsOf: $0) }
        try dec.finish { _ in }
        XCTAssertGreaterThan(whole.count, 2 << 20)
        for cuts in [[whole.count], [3, (1 << 20) + 5, whole.count - 3 - (1 << 20) - 5], [whole.count - 1, 1]] {
            let disk = try TempDisk(size: diskSize)
            let w = CardWriter(device: FileDescriptorDevice(fd: disk.fd), expectedSize: Fixture.cardSize,
                               expectedSHA256: Fixture.cardSHA256, diskSize: disk.size, sectorBytes: 512)
            try w.begin()
            var at = 0
            for n in cuts {
                try whole[at..<at + n].withUnsafeBytes { try w.write($0) }
                at += n
            }
            try w.finish()
            try w.verify()
            XCTAssertEqual(sha256(card(on: disk)), Fixture.cardSHA256, "pieces \(cuts)")
        }
    }

    func testOnlyAlignedWritesTheFirstMegabyteLastAndNothingPastTheCard() throws {
        let disk = try TempDisk(size: diskSize)
        let rec = RecordingDevice(FileDescriptorDevice(fd: disk.fd))
        try run(Fixture.card(), disk: disk, device: rec, sector: 4096)
        let w = rec.writes
        // First: the old partition table blanked, then the last megabyte (an old GPT's backup).
        XCTAssertEqual(w[0], .init(offset: 0, length: 1 << 20, allZero: true))
        XCTAssertEqual(w[1], .init(offset: 3 * mb, length: 1 << 20, allZero: true))
        XCTAssertEqual(w.filter { $0.offset == 3 * mb }.count, 1)
        // Last: the real first megabyte, after everything else.
        XCTAssertEqual(w.last?.offset, 0)
        XCTAssertEqual(w.last?.allZero, false)
        XCTAssertEqual(w.filter { $0.offset == 0 }.count, 2)
        for x in w {
            XCTAssertEqual(x.offset % 4096, 0)
            XCTAssertEqual(x.length % 4096, 0)
            XCTAssertLessThanOrEqual(x.length, 1 << 20)
            XCTAssertEqual(x.offset % (1 << 20), 0)
        }
        // The card is 2,100,736 bytes: 2 MiB plus 3,584, padded to one 4096-byte sector.
        let end = w.filter { $0.offset != 3 * mb }.map { $0.offset + Int64($0.length) }.max()!
        XCTAssertEqual(end, (2 << 20) + 4096)
        XCTAssertGreaterThanOrEqual(rec.syncs, 3)
        XCTAssertEqual(sha256(card(on: disk)), Fixture.cardSHA256)
        XCTAssertTrue(disk.contents()[Int(Fixture.cardSize)..<Int(end)].allSatisfy { $0 == 0 })
    }

    func testADownloadThatIsntTheCardLeavesItBlank() throws {
        let disk = try TempDisk(size: diskSize)
        let rec = RecordingDevice(FileDescriptorDevice(fd: disk.fd))
        let wrong = Fixture.card(sha: String(repeating: "0", count: 64))
        XCTAssertThrowsError(try run(wrong, disk: disk, device: rec)) {
            XCTAssertEqual($0 as? WriteError, .downloadMismatch)
        }
        // The real first megabyte was never written; the first megabyte is zeros.
        XCTAssertFalse(rec.writes.contains { $0.offset == 0 && !$0.allZero })
        XCTAssertTrue(disk.contents().prefix(1 << 20).allSatisfy { $0 == 0 })
    }

    func testMoreDataThanTheListSaysStopsBeforeWritingIt() throws {
        let disk = try TempDisk(size: diskSize)
        let rec = RecordingDevice(FileDescriptorDevice(fd: disk.fd))
        let short = Fixture.card(size: 1 << 20)
        XCTAssertThrowsError(try run(short, disk: disk, device: rec)) {
            XCTAssertEqual($0 as? WriteError, .tooMuchData(expected: 1 << 20))
        }
        XCTAssertTrue(rec.writes.allSatisfy { $0.offset + Int64($0.length) <= 1 << 20 || $0.offset == 3 * mb })
        XCTAssertTrue(disk.contents()[Int(mb)..<Int(3 * mb)].allSatisfy { $0 == 0xEE })
    }

    func testLessDataThanTheListSays() throws {
        let disk = try TempDisk(size: diskSize)
        let long = Fixture.card(size: Fixture.cardSize + 512)
        XCTAssertThrowsError(try run(long, disk: disk)) {
            XCTAssertEqual($0 as? WriteError, .tooLittleData(got: Fixture.cardSize, expected: Fixture.cardSize + 512))
        }
        XCTAssertTrue(disk.contents().prefix(1 << 20).allSatisfy { $0 == 0 })
    }

    func testACardThatReadsBackWrongIsCaughtAndBlanked() throws {
        let disk = try TempDisk(size: diskSize)
        let rec = RecordingDevice(FileDescriptorDevice(fd: disk.fd))
        rec.corruptReadAt = 1_500_000
        XCTAssertThrowsError(try run(Fixture.card(), disk: disk, device: rec)) {
            guard case .verifyMismatch(let damage?)? = $0 as? WriteError else { return XCTFail("\($0)") }
            // The second megabyte, and only that one.
            XCTAssertEqual(damage.firstBad, mb)
            XCTAssertEqual(damage.lastBad, mb)
            XCTAssertEqual(damage.badBlocks, 1)
            XCTAssertEqual(damage.blocks, 3)
            XCTAssertEqual(damage.pattern, .inPlaces)
            XCTAssertTrue(damage.description.contains("in one megabyte, at \(ByteSize.text(mb))"), damage.description)
        }
        XCTAssertTrue(disk.contents().prefix(1 << 20).allSatisfy { $0 == 0 })
    }

    func testStoppingLeavesItBlank() throws {
        let disk = try TempDisk(size: diskSize)
        XCTAssertThrowsError(try run(Fixture.card(), disk: disk, cancelAfter: 1 << 20)) {
            XCTAssertEqual($0 as? WriteError, .cancelled)
        }
        XCTAssertTrue(disk.contents().prefix(1 << 20).allSatisfy { $0 == 0 })
    }

    func testACardTooBigForTheDiskWritesNothing() throws {
        let disk = try TempDisk(size: 2 << 20)
        let rec = RecordingDevice(FileDescriptorDevice(fd: disk.fd))
        XCTAssertThrowsError(try run(Fixture.card(), disk: disk, device: rec)) {
            XCTAssertEqual($0 as? WriteError, .cardTooBig(card: Fixture.cardSize, disk: 2 << 20))
        }
        XCTAssertEqual(rec.writes, [])
        XCTAssertTrue(disk.contents().allSatisfy { $0 == 0xEE })
    }

    func testAWriteErrorStopsIt() throws {
        let disk = try TempDisk(size: diskSize)
        let rec = RecordingDevice(FileDescriptorDevice(fd: disk.fd))
        rec.failWriteAt = 2 << 20
        XCTAssertThrowsError(try run(Fixture.card(), disk: disk, device: rec)) {
            guard case .io(let op, let offset, let code)? = $0 as? WriteError else { return XCTFail("\($0)") }
            XCTAssertEqual(op, "writing")
            XCTAssertEqual(offset, 2 << 20)
            XCTAssertEqual(code, EIO)
        }
    }

    /// A counterfeit card that claims more room than it has may never answer a write to its end.
    func testACardThatNeverAnswersAtItsEndIsNamed() throws {
        let disk = try TempDisk(size: diskSize)
        let rec = RecordingDevice(FileDescriptorDevice(fd: disk.fd))
        rec.hangWriteAt = 3 * mb
        defer { rec.release() }
        let start = Date()
        XCTAssertThrowsError(try run(Fixture.card(), disk: disk, device: rec, endTimeout: 0.3)) {
            XCTAssertEqual($0 as? WriteError, .cardNotAnswering)
        }
        XCTAssertLessThan(Date().timeIntervalSince(start), 5)
        // The first megabyte was blanked, and nothing was written after the card stopped answering.
        XCTAssertEqual(rec.writes, [.init(offset: 0, length: 1 << 20, allZero: true)])
        XCTAssertTrue(disk.contents().prefix(1 << 20).allSatisfy { $0 == 0 })
        XCTAssertTrue(disk.contents().suffix(from: 1 << 20).allSatisfy { $0 == 0xEE })
    }

    func testACardThatReachesIntoTheLastMegabyteStillChecks() throws {
        // A disk barely bigger than the card: the card's tail lies in the megabyte that was blanked first.
        let disk = try TempDisk(size: 3 * mb)
        try run(Fixture.card(), disk: disk)
        XCTAssertEqual(sha256(card(on: disk)), Fixture.cardSHA256)
        XCTAssertTrue(disk.contents().suffix(from: Int(Fixture.cardSize)).allSatisfy { $0 == 0 })
    }

    func testADiskOfOneMegabyteHasNoSeparateEnd() throws {
        let disk = try TempDisk(size: mb)
        let rec = RecordingDevice(FileDescriptorDevice(fd: disk.fd))
        XCTAssertThrowsError(try run(Fixture.card(size: 1024), disk: disk, device: rec))     // too much data
        XCTAssertTrue(rec.writes.allSatisfy { $0.offset == 0 })
    }

    func testMessagesAreSaid() {
        let all: [WriteError] = [.cancelled, .cardTooBig(card: 1, disk: 1), .tooMuchData(expected: 1),
                                 .tooLittleData(got: 1, expected: 2), .downloadMismatch, .verifyMismatch(nil),
                                 .cardNotAnswering,
                                 .io(operation: "writing", offset: 0, code: EIO)]
        for e in all { XCTAssertFalse(e.description.isEmpty) }
    }
}

/// Images written as they are (an ISO, the owner's own, a Windows stick laid out by the Imager): the same writer, with
/// the list's SHA-256 when there is one and the streamed bytes' own when there isn't.
final class RawPlanTests: XCTestCase {
    func testAnISOIsWrittenWholeAndCheckedAgainstItsSHA256() throws {
        let iso = noise(3 << 20 + 4096, seed: 21)
        let disk = try TempDisk(size: 8 << 20)
        let plan = WritePlan(name: "x.iso", size: Int64(iso.count), sha256: sha256(iso), packed: false, downloads: false) {
            RandomAccessSource(DataRandomAccess(iso))
        }
        let got = try CardPipeline.run(plan: plan, device: FileDescriptorDevice(fd: disk.fd), diskSize: disk.size, sectorBytes: 512)
        XCTAssertEqual(got, sha256(iso))
        XCTAssertEqual(disk.contents().prefix(iso.count), iso)
    }

    func testAnImageWithNoSHA256MustReadBackAsWhatWasStreamed() throws {
        let img = noise(2 << 20 + 512, seed: 22)
        let disk = try TempDisk(size: 8 << 20)
        let plan = WritePlan(name: "own.img", size: Int64(img.count), sha256: nil, packed: false, downloads: false) {
            RandomAccessSource(DataRandomAccess(img))
        }
        XCTAssertEqual(try CardPipeline.run(plan: plan, device: FileDescriptorDevice(fd: disk.fd), diskSize: disk.size,
                                            sectorBytes: 512), sha256(img))
        // A disk that reads back wrong fails, and is left without its first megabyte.
        let bad = try TempDisk(size: 8 << 20)
        let dev = RecordingDevice(FileDescriptorDevice(fd: bad.fd))
        dev.corruptReadAt = 1_500_000
        XCTAssertThrowsError(try CardPipeline.run(plan: plan, device: dev, diskSize: bad.size, sectorBytes: 512)) {
            guard case .verifyMismatch(let damage?)? = $0 as? WriteError else { return XCTFail("\($0)") }
            XCTAssertEqual(damage.firstBad, 1 << 20)
        }
        XCTAssertTrue(bad.contents().prefix(1 << 20).allSatisfy { $0 == 0 })
    }

    func testAnISOThatIsntTheOneListedIsNeverFinished() throws {
        let iso = noise(2 << 20, seed: 23)
        let disk = try TempDisk(size: 8 << 20)
        let plan = WritePlan(name: "x.iso", size: Int64(iso.count), sha256: String(repeating: "0", count: 64), packed: false,
                             downloads: true) { RandomAccessSource(DataRandomAccess(iso)) }
        XCTAssertThrowsError(try CardPipeline.run(plan: plan, device: FileDescriptorDevice(fd: disk.fd), diskSize: disk.size,
                                                  sectorBytes: 512)) {
            XCTAssertEqual($0 as? WriteError, .downloadMismatch)
        }
        XCTAssertTrue(disk.contents().prefix(1 << 20).allSatisfy { $0 == 0 }, "no partition table: it can't start half right")
    }

    func testALayoutStreamsAsItReads() throws {
        var l = Layout()
        let a = DataRandomAccess(noise(3000, seed: 1))
        l.append(Data([1, 2, 3]))
        l.append(.zeros(5000))
        l.append(.copy(a, offset: 10, length: 1000))
        l.append(.copy(a, offset: 1010, length: 1000))         // joins the copy before it
        l.append(.zeros(10))
        XCTAssertEqual(l.pieces.count, 4)
        XCTAssertEqual(l.length, 3 + 5000 + 2000 + 10)
        var streamed = Data()
        let s = LayoutSource(l, chunk: 777)
        while let d = try s.next() { streamed.append(d) }
        XCTAssertEqual(streamed, try l.read(at: 0, count: Int(l.length)))
        XCTAssertEqual(try l.read(at: 5003, count: 2000), a.data.subdata(in: 10..<2010))
        XCTAssertThrowsError(try l.read(at: l.length - 5, count: 10))
    }
}
