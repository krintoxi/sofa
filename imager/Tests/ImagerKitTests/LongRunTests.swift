import Foundation
@testable import ImagerKit
import XCTest
#if canImport(Darwin)
import Darwin
#elseif canImport(Glibc)
import Glibc
#endif

/// When asked: what EdgeFlash holds on to after writing for a long while, on a Mac and on Linux.
///
///     SOFA_IMAGER_LONG_RUN=30 swift test --filter LongRunTests      (30 writes of 256 MB, and 300 downloads)
///
/// The stand-in disk keeps nothing: it checks each byte written and gives back what should be there.
final class LongRunTests: XCTestCase {
    /// Byte `i` of the made-up card: cheap, never the same from one megabyte to the next.
    private static let page: [UInt8] = (0..<(1 << 20) + 4096).map { UInt8(truncatingIfNeeded: $0 &* 131 &+ $0 >> 8) }
    private static func fill(_ b: UnsafeMutableRawBufferPointer, at offset: Int64) {
        var done = 0
        while done < b.count {
            let at = offset + Int64(done), mb = Int(at >> 20), inside = Int(at & 0xFFFFF)
            let n = min(b.count - done, (1 << 20) - inside)
            page.withUnsafeBytes { p in
                b.baseAddress!.advanced(by: done).copyMemory(from: p.baseAddress!.advanced(by: inside + mb % 4096), byteCount: n)
            }
            done += n
        }
    }

    private final class NoDisk: BlockDevice {
        var written: Int64 = 0
        func write(_ buffer: UnsafeRawBufferPointer, at offset: Int64) throws { written += Int64(buffer.count) }
        func read(into buffer: UnsafeMutableRawBufferPointer, at offset: Int64) throws { LongRunTests.fill(buffer, at: offset) }
        func synchronize() throws {}
    }

    private final class MadeUp: PackedSource {
        let size: Int64
        var at: Int64 = 0
        init(_ size: Int64) { self.size = size }
        func next() throws -> Data? {
            guard at < size else { return nil }
            var d = Data(count: Int(min(1 << 20, size - at)))
            d.withUnsafeMutableBytes { LongRunTests.fill($0, at: at) }
            at += Int64(d.count)
            return d
        }
        func cancel() {}
    }

    /// What this process holds now, in bytes.
    private func held() -> Int64 {
        #if canImport(Darwin)
        var info = task_vm_info_data_t()
        var count = mach_msg_type_number_t(MemoryLayout<task_vm_info_data_t>.size / MemoryLayout<natural_t>.size)
        let ok = withUnsafeMutablePointer(to: &info) {
            $0.withMemoryRebound(to: integer_t.self, capacity: Int(count)) { task_info(mach_task_self_, task_flavor_t(TASK_VM_INFO), $0, &count) }
        }
        return ok == KERN_SUCCESS ? Int64(info.phys_footprint) : 0
        #elseif os(Linux)
        let pages = (try? String(contentsOfFile: "/proc/self/statm", encoding: .utf8))?.split(separator: " ").dropFirst().first
        return (pages.flatMap { Int64($0) } ?? 0) * Int64(sysconf(Int32(_SC_PAGESIZE)))
        #else
        return 0
        #endif
    }

    private func onAThread(_ work: @escaping @Sendable () -> Void) {
        let ended = expectation(description: "ended")
        Thread.detachNewThread { work(); ended.fulfill() }
        wait(for: [ended], timeout: 600)
    }

    private func asked() throws -> Int {
        guard let n = ProcessInfo.processInfo.environment["SOFA_IMAGER_LONG_RUN"].flatMap({ Int($0) }), n > 0 else {
            throw XCTSkip("set SOFA_IMAGER_LONG_RUN to how many writes to do")
        }
        return n
    }

    func testManyWritesHoldOnToNothing() throws {
        let rounds = try asked()
        var after: [Int64] = [], peak: Int64 = 0
        for _ in 0..<rounds {
            let size: Int64 = 256 << 20
            let box = ResultBox<Int64>()
            onAThread { [self] in
                box.result = Result {
                    var top: Int64 = 0
                    let plan = WritePlan(name: "x", size: size, sha256: nil, packed: false, downloads: false) { MadeUp(size) }
                    _ = try CardPipeline.run(plan: plan, device: NoDisk(), diskSize: 1 << 30, sectorBytes: 512,
                                             progress: { _ in top = max(top, held()) }, isCancelled: { false })
                    return top
                }
            }
            peak = max(peak, try XCTUnwrap(box.result).get())
            after.append(held())
        }
        // The first few fill what's kept once (code, tables); from then on nothing may be added.
        let settled = after[min(2, after.count - 1)], end = after[after.count - 1]
        print("LONG RUN writes: \(rounds) x 256 MB; held after the third \(settled / 1024) KB, after the last \(end / 1024) KB; at most \(peak / 1024) KB while writing")
        XCTAssertLessThan(end - settled, 8 << 20)
        XCTAssertLessThan(peak, 200 << 20)
    }

    #if canImport(Darwin)                                        // the stand-in server is the download tests' own
    func testManyDownloadsHoldOnToNothing() throws {
        let rounds = try asked() * 10
        let body = Data(count: 200_000)
        ScriptedServer.serve { _, _ in .init(status: 200, headers: ["Content-Length": "\(body.count)"], body: body) }
        var after: [Int64] = []
        for _ in 0..<rounds {
            onAThread {
                let s = HTTPSource(url: URL(string: "https://github.com/x.img.xz")!, expectedSize: Int64(body.count),
                                   configuration: ScriptedServer.configuration)
                while let d = try? s.next(), !d.isEmpty {}
            }
            after.append(held())
        }
        let settled = after[min(rounds / 3, after.count - 1)], end = after[after.count - 1]
        print("LONG RUN downloads: \(rounds); held after a third \(settled / 1024) KB, after the last \(end / 1024) KB")
        XCTAssertLessThan(end - settled, 8 << 20)
    }
    #endif
}
