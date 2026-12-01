import Foundation
@testable import ImagerKit
@testable import ImagerMac
import XCTest

/// A real EdgeVenture OS image, written by the app's own job to a plain file attached as a disk, then compared with the
/// image byte for byte. Run when asked (it needs the image, and room for a file of its size plus 1 GB):
///
///     SOFA_IMAGER_EDGEVENTURE_OS_IMAGE=<the .img> [SOFA_IMAGER_EDGEVENTURE_OS_SHA256=<its SHA-256>] \
///     [SOFA_IMAGER_SCRATCH=<folder>] swift test --filter RealEdgeVentureOSTests
final class RealEdgeVentureOSTests: XCTestCase {
    func testWritesTheRealImageToADiskOfItsOwn() throws {
        let env = ProcessInfo.processInfo.environment
        guard let given = env["SOFA_IMAGER_EDGEVENTURE_OS_IMAGE"], !given.isEmpty else {
            throw XCTSkip("set SOFA_IMAGER_EDGEVENTURE_OS_IMAGE to run it")
        }
        let url = URL(fileURLWithPath: (given as NSString).expandingTildeInPath)
        let image = try EdgeVentureOS.read(try FileRandomAccess(url: url), name: url.lastPathComponent)
        print("\(url.lastPathComponent): \(image.summary)")
        // A "stick" 1 GB bigger than the image, as a real one is bigger: a file that takes no room until it's written.
        let megabytes = Int((image.bytes + (1 << 20) - 1) >> 20) + 1024
        let folder = URL(fileURLWithPath: env["SOFA_IMAGER_SCRATCH"] ?? NSTemporaryDirectory())
        let backing = folder.appendingPathComponent("sofa-imager-evos-stick-\(UUID().uuidString).img")
        defer { try? FileManager.default.removeItem(at: backing) }
        let stick = try TestDisk(sparseFile: backing, megabytes: megabytes)
        defer { stick.detach() }
        let confirmed = try XCTUnwrap(DiskList.snapshot().disk(stick.bsd))
        let job = WriteJob.edgeVentureOS(url, image: image, disk: confirmed, opener: DirectOpener())
        job.vet = { d, snap in
            guard d.bsdName == stick.bsd, d.model == "Disk Image", d.sizeBytes == stick.size else { return [.diskImage] }
            return snap.refusals(for: d, needs: image.bytes).filter { $0 != .diskImage && $0 != .unknownLocation }
        }
        let start = Date()
        try job.run { _ in }
        print(String(format: "written and read back in %.0f s", Date().timeIntervalSince(start)))
        // Ejecting a disk image detaches it: what's left is the file, read here apart from the writer.
        let gone = Date().addingTimeInterval(20)
        while stick.exists && Date() < gone { usleep(100_000) }
        let onStick = try sha256(of: backing.path, bytes: image.bytes)
        XCTAssertEqual(onStick, job.writtenSHA256)
        if !image.packed { XCTAssertEqual(onStick, try sha256(of: url.path, bytes: image.bytes), "the stick isn't the image") }
        if let want = env["SOFA_IMAGER_EDGEVENTURE_OS_SHA256"], !want.isEmpty {
            XCTAssertEqual(onStick, want.lowercased(), "the stick isn't the image that was checked")
        }
        // The stick's own partition table is the image's.
        let parts = GPT.partitions(try FileRandomAccess(url: backing).read(at: 0, count: 65536))
        XCTAssertEqual(parts.map(\.name), ["esp", "root"])
        print("on the stick: \(onStick)")
    }
}
