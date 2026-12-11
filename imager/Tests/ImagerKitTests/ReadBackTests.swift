import Foundation
@testable import ImagerKit
import XCTest

/// A disk that reads back wrong says where: each megabyte's mark, taken as it went to the disk, is compared as it's
/// read back. The whole SHA-256 still decides.
final class ReadBackTests: XCTestCase {
    let mb = 1 << 20

    /// Writes `image` through the pipeline onto `device` (a disk of `diskSize`), and returns what it threw.
    private func failure(_ image: Data, device: BlockDevice, diskSize: Int64, sha: Bool = true) -> ReadBackDamage? {
        let plan = WritePlan(name: "x.img", size: Int64(image.count), sha256: sha ? sha256(image) : nil, packed: false,
                             downloads: false) { RandomAccessSource(DataRandomAccess(image)) }
        do {
            try CardPipeline.run(plan: plan, device: device, diskSize: diskSize, sectorBytes: 512)
            XCTFail("it read back as written")
            return nil
        } catch WriteError.verifyMismatch(let damage) {
            return damage
        } catch {
            XCTFail("\(error)")
            return nil
        }
    }

    func testAFlippedBitIsFoundInTheMegabyteItIsIn() throws {
        let image = noise(5 * mb + 1000, seed: 31)
        // The first megabyte (held back and written last), one in the middle, and the last, padded one.
        for (at, block) in [(100, 0), (2 * mb + 77, 2), (5 * mb + 999, 5)] {
            let disk = try TempDisk(size: 16 << 20)
            let dev = RecordingDevice(FileDescriptorDevice(fd: disk.fd))
            dev.corruptReadAt = Int64(at)
            let d = try XCTUnwrap(failure(image, device: dev, diskSize: disk.size), "at \(at)")
            XCTAssertNil(d.echo)
            XCTAssertEqual(d.badIndexes, [block], "at \(at)")
            XCTAssertEqual(d.blocks, 6)
            XCTAssertEqual(d.pattern, .inPlaces)
            XCTAssertNil(d.stoppedAt)
            XCTAssertTrue(disk.contents().prefix(mb).allSatisfy { $0 == 0 }, "left blank")
        }
    }

    /// The zeros after the image's end up to the sector's end aren't in its SHA-256, but they were written, so a
    /// difference there is a difference.
    func testADifferenceInThePaddingAfterTheEndIsCaughtToo() throws {
        let image = noise(2 * mb + 100, seed: 32)
        let disk = try TempDisk(size: 8 << 20)
        let dev = RecordingDevice(FileDescriptorDevice(fd: disk.fd))
        dev.corruptReadAt = Int64(2 * mb + 300)
        let d = try XCTUnwrap(failure(image, device: dev, diskSize: disk.size))
        XCTAssertEqual(d.badIndexes, [2])
    }

    func testAnImageWithNoSHA256SaysWhereToo() throws {
        let image = noise(3 * mb, seed: 33)
        let disk = try TempDisk(size: 8 << 20)
        let dev = RecordingDevice(FileDescriptorDevice(fd: disk.fd))
        dev.corruptReadAt = Int64(mb + 5)
        let d = try XCTUnwrap(failure(image, device: dev, diskSize: disk.size, sha: false))
        XCTAssertEqual(d.badIndexes, [1])
    }

    /// A fake card that keeps only its first `real` bytes: writes past them vanish, and reads there give zeros.
    func testACardThatHoldsLessThanItClaimsIsNamed() throws {
        let image = noise(48 * mb, seed: 34)
        let fake = FakeCard(real: 20 * mb, claimed: 64 * mb, wraps: false)
        let d = try XCTUnwrap(failure(image, device: fake, diskSize: Int64(64 * mb)))
        XCTAssertEqual(d.pattern, .fromAPointOn)
        XCTAssertEqual(d.tailStart, 20)
        XCTAssertEqual(d.badIndexes, Array(20..<48))
        XCTAssertTrue(d.description.contains("from \(ByteSize.text(Int64(20 * mb))) on (28 of the 28 megabytes from there on)"), d.description)
        XCTAssertTrue(d.description.contains("may hold less than it claims"), d.description)
        XCTAssertTrue(fake.bytes.prefix(mb).allSatisfy { $0 == 0 }, "left blank")
    }

    /// One that wraps around: what goes past its real end lands on its start. Read back, the start holds megabytes
    /// written further on, and that distance is how much the card really holds.
    func testACardThatWrapsAroundSaysHowMuchItReallyHolds() throws {
        let image = noise(48 * mb, seed: 35)
        let fake = FakeCard(real: 32 * mb, claimed: 64 * mb, wraps: true)
        let d = try XCTUnwrap(failure(image, device: fake, diskSize: Int64(64 * mb)))
        // 1 to 15 were written over by 33 to 47 (0 itself was written last), and 32 reads back as 0.
        XCTAssertEqual(d.badIndexes, Array(1..<16) + [32])
        XCTAssertEqual(d.pattern, .wrapsAround)
        XCTAssertEqual(d.realSize, Int64(32 * mb))
        XCTAssertTrue(d.description.contains("the megabyte at \(ByteSize.text(Int64(mb))) came back as the one written at "
                                             + "\(ByteSize.text(Int64(33 * mb))). The card wraps around: it holds about "
                                             + "\(ByteSize.text(Int64(32 * mb))), not the \(ByteSize.text(Int64(64 * mb))) it claims."), d.description)
    }

    /// Megabytes that are alike (zeros, often) can't say where they came from, so they never suggest a wrap.
    func testMegabytesThatAreAlikeNeverSuggestAWrap() throws {
        var image = noise(48 * mb, seed: 40)
        image.replaceSubrange(33 * mb..<35 * mb, with: Data(count: 2 * mb))
        image.replaceSubrange(1 * mb..<2 * mb, with: Data(count: mb))
        let fake = FakeCard(real: 32 * mb, claimed: 64 * mb, wraps: true)
        let d = try XCTUnwrap(failure(image, device: fake, diskSize: Int64(64 * mb)))
        XCTAssertEqual(d.echo?.read, 3, "1 and 2 read back as zeros, which were written more than once")
        XCTAssertEqual(d.realSize, Int64(32 * mb))
    }

    func testNothingComingBackIsSaidAsSuch() throws {
        let image = noise(20 * mb, seed: 36)
        let fake = FakeCard(real: 0, claimed: 64 * mb, wraps: false)
        let d = try XCTUnwrap(failure(image, device: fake, diskSize: Int64(64 * mb)))
        XCTAssertEqual(d.pattern, .everywhere)
        XCTAssertEqual(d.badBlocks, 20)
        XCTAssertTrue(d.description.contains("almost everywhere (20 of its 20 megabytes)"), d.description)
    }

    /// A stick that drops off the USB bus while being read back: the difference already found is what's reported, with
    /// where it stopped, not only the read error.
    func testAStickThatGoesAwayAfterADifferenceStillSaysWhere() throws {
        let image = noise(10 * mb, seed: 37)
        let disk = try TempDisk(size: 16 << 20)
        let dev = RecordingDevice(FileDescriptorDevice(fd: disk.fd))
        dev.corruptReadAt = Int64(2 * mb + 9)
        dev.failReadFrom = Int64(6 * mb)
        let d = try XCTUnwrap(failure(image, device: dev, diskSize: disk.size))
        XCTAssertEqual(d.badIndexes, [2])
        XCTAssertEqual(d.stoppedAt, Int64(6 * mb))
        XCTAssertEqual(d.checked, Int64(6 * mb))
        XCTAssertTrue(d.description.contains("Then it stopped answering at \(ByteSize.text(Int64(6 * mb)))"), d.description)
    }

    /// Gone before any difference: the read error, as before.
    func testAStickThatGoesAwayBeforeAnyDifferenceIsAReadError() throws {
        let image = noise(10 * mb, seed: 38)
        let disk = try TempDisk(size: 16 << 20)
        let dev = RecordingDevice(FileDescriptorDevice(fd: disk.fd))
        dev.failReadFrom = Int64(6 * mb)
        let plan = WritePlan(name: "x.img", size: Int64(image.count), sha256: sha256(image), packed: false,
                             downloads: false) { RandomAccessSource(DataRandomAccess(image)) }
        XCTAssertThrowsError(try CardPipeline.run(plan: plan, device: dev, diskSize: disk.size, sectorBytes: 512)) {
            guard case .io(let op, let offset, _)? = $0 as? WriteError else { return XCTFail("\($0)") }
            XCTAssertEqual(op, "reading back")
            XCTAssertEqual(offset, Int64(6 * mb))
        }
        XCTAssertTrue(disk.contents().prefix(mb).allSatisfy { $0 == 0 })
    }

    func testTheWordsForEachPattern() {
        var d = ReadBackDamage(blockBytes: 1 << 20, total: 5_000 << 20)
        d.checked = d.total
        for i in [1_234, 1_240, 4_001] { d.bad(at: Int64(i) << 20) }
        XCTAssertEqual(d.pattern, .inPlaces)
        XCTAssertEqual(d.description, "Reading the card back gave different bytes from the ones written in 3 of its "
                       + "5,000 megabytes, the first at \(ByteSize.text(1_234 << 20)) and the last at \(ByteSize.text(4_001 << 20)): the card may be failing, or the "
                       + "reader or USB port lost bytes on the way. It's left blank: try another port or reader, then another card.")
        XCTAssertEqual(Count.text(0), "0")
        XCTAssertEqual(Count.text(999), "999")
        XCTAssertEqual(Count.text(1_000), "1,000")
        XCTAssertEqual(Count.text(1_234_567), "1,234,567")
        // A short run at the very end isn't taken for a card that holds less.
        var short = ReadBackDamage(blockBytes: 1 << 20, total: 100 << 20)
        short.checked = short.total
        for i in 90..<100 { short.bad(at: Int64(i) << 20) }
        XCTAssertNil(short.tailStart)
        XCTAssertEqual(short.pattern, .inPlaces)
    }

    /// The marks: one changed word, anywhere, always changes the mark; and what they cost.
    func testAMarkChangesWithAnyOneWord() {
        var block = [UInt8](noise(mb, seed: 39))
        let base = block.withUnsafeBytes { BlockMark.of($0.baseAddress!, count: $0.count) }
        for at in stride(from: 0, to: mb, by: 4_099) + [mb - 1] {
            block[at] ^= 0x80
            XCTAssertNotEqual(block.withUnsafeBytes { BlockMark.of($0.baseAddress!, count: $0.count) }, base, "at \(at)")
            block[at] ^= 0x80
        }
        // The same bytes at another length, or zeros of two lengths, differ too.
        XCTAssertNotEqual(block.withUnsafeBytes { BlockMark.of($0.baseAddress!, count: 512) },
                          block.withUnsafeBytes { BlockMark.of($0.baseAddress!, count: 1024) })
        let zeros = [UInt8](repeating: 0, count: mb)
        XCTAssertNotEqual(zeros.withUnsafeBytes { BlockMark.of($0.baseAddress!, count: 512) },
                          zeros.withUnsafeBytes { BlockMark.of($0.baseAddress!, count: 1024) })
    }
}

/// A counterfeit card: claims `claimed` bytes, keeps `real`. Past that, writes vanish and reads give zeros, or (when it
/// wraps) both land at the offset modulo `real`.
final class FakeCard: BlockDevice {
    let real: Int
    let wraps: Bool
    var bytes: [UInt8]

    init(real: Int, claimed: Int, wraps: Bool) {
        self.real = real
        self.wraps = wraps
        bytes = [UInt8](repeating: 0xEE, count: real)
    }

    private func place(_ offset: Int) -> Int? {
        if offset < real { return offset }
        return wraps && real > 0 ? offset % real : nil
    }

    /// Runs of the buffer and where each lands (nil: nowhere), split at the card's real end and where it wraps.
    private func runs(_ count: Int, at offset: Int) -> [(from: Int, count: Int, to: Int?)] {
        var out: [(Int, Int, Int?)] = []
        var i = 0
        while i < count {
            let o = offset + i
            if o < real {
                let n = min(count - i, real - o)
                out.append((i, n, o)); i += n
            } else if wraps, real > 0 {
                let p = o % real
                let n = min(count - i, real - p)
                out.append((i, n, p)); i += n
            } else {
                out.append((i, count - i, nil)); i = count
            }
        }
        return out
    }

    func write(_ buffer: UnsafeRawBufferPointer, at offset: Int64) throws {
        for (from, n, to) in runs(buffer.count, at: Int(offset)) {
            guard let to else { continue }
            bytes.withUnsafeMutableBytes { _ = memcpy($0.baseAddress! + to, buffer.baseAddress! + from, n) }
        }
    }

    func read(into buffer: UnsafeMutableRawBufferPointer, at offset: Int64) throws {
        for (from, n, to) in runs(buffer.count, at: Int(offset)) {
            if let to {
                bytes.withUnsafeBytes { _ = memcpy(buffer.baseAddress! + from, $0.baseAddress! + to, n) }
            } else {
                memset(buffer.baseAddress! + from, 0, n)
            }
        }
    }

    func synchronize() throws {}
}
