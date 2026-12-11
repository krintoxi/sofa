import Foundation
@testable import ImagerKit
import XCTest

/// The reports EdgeFlash prints without a window, shared by the Mac app and the edgeflash program for Windows and
/// Linux, and how the command line is read. Nothing here uses the network: lists are files.
final class ReportsTests: XCTestCase {
    private func lines(_ report: ((String) -> Void) -> Int32) -> (Int32, [String]) {
        var out: [String] = []
        let status = report { out.append($0) }
        return (status, out)
    }

    func testTheVersionIsTheOneInVERSION() throws {
        let file = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
            .deletingLastPathComponent().appendingPathComponent("VERSION")
        let wanted = try String(contentsOf: file, encoding: .utf8).trimmingCharacters(in: .whitespacesAndNewlines)
        XCTAssertEqual(EdgeFlashInfo.version, wanted)
        XCTAssertEqual(EdgeFlashInfo.userAgent, "EdgeFlash/\(wanted)")
    }

    func testTheCommandLineIsReadTheSameEverywhere() {
        let none = CommandLineChoices(["edgeflash", "--versions"], environment: [:])
        XCTAssertEqual(none.listURL, CardListSource.defaultURL)
        XCTAssertEqual(none.target, .raspberryPi)
        XCTAssertNil(none.osListURL)
        XCTAssertFalse(none.wantsEdgeVentureOS)

        let pc = CommandLineChoices(["edgeflash", "--for", "pc", "--list", "https://example.com/l.json"], environment: [:])
        XCTAssertEqual(pc.target, .pc)
        XCTAssertEqual(pc.listURL, URL(string: "https://example.com/l.json"))
        XCTAssertEqual(CommandLineChoices(["x", "--for", "dvd"], environment: [:]).target, .dvd)

        // The environment gives a list when the command line doesn't, and the command line wins.
        let env = ["SOFA_BOX_IMAGER_LIST": "/tmp/a.json", "EDGEVENTURE_OS_IMAGER_LIST": "https://example.com/os.json"]
        let fromEnv = CommandLineChoices(["x"], environment: env)
        XCTAssertEqual(fromEnv.listURL, URL(fileURLWithPath: "/tmp/a.json"))
        XCTAssertEqual(fromEnv.osListURL, URL(string: "https://example.com/os.json"))
        XCTAssertEqual(CommandLineChoices(["x", "--list", "/tmp/b.json"], environment: env).listURL,
                       URL(fileURLWithPath: "/tmp/b.json"))

        for word in ["edgeventure-os", "EdgeVenture", "evos"] {
            let c = CommandLineChoices(["x", "--for", word], environment: [:])
            XCTAssertTrue(c.wantsEdgeVentureOS, word)
            XCTAssertEqual(c.target, .raspberryPi, "Sofa Box OS's own choice is left as it was")
        }
        // A flag at the very end, with nothing after it, is as if it weren't there.
        XCTAssertEqual(CommandLineChoices(["x", "--list"], environment: [:]).listURL, CardListSource.defaultURL)
        // ~ is the home folder.
        let home = FileManager.default.homeDirectoryForCurrentUser.path
        XCTAssertEqual(CommandLineChoices.fileURL("~/x.img").path, URL(fileURLWithPath: home + "/x.img").path)
    }

    func testVersionsFromAListFile() {
        let url = Fixture.url("sofa-box.rpi-imager-manifest")
        let (status, out) = lines { Reports.versions(Reports.sofaBoxList(url, for: .raspberryPi), from: url, target: .raspberryPi, out: $0) }
        XCTAssertEqual(status, 0, "\(out)")
        XCTAssertTrue(out[0].hasPrefix("Sofa Box OS versions for a Raspberry Pi, from file:"), out[0])
        XCTAssertTrue(out.dropFirst().contains { $0.hasPrefix("  newest   Sofa Box OS") }, "\(out)")
        XCTAssertTrue(out.dropFirst().allSatisfy { $0.hasPrefix("  ") })
        // That list has no PC's images: said, and the report fails.
        let (pc, said) = lines { Reports.versions(Reports.sofaBoxList(url, for: .pc), from: url, target: .pc, out: $0) }
        XCTAssertEqual(pc, 1)
        XCTAssertEqual(said.count, 1)
        XCTAssertTrue(said[0].hasPrefix("Couldn't get the list of versions from file:"), said[0])
        let missing = URL(fileURLWithPath: "/no/such/list.json")
        XCTAssertEqual(lines { Reports.versions(Reports.sofaBoxList(missing, for: .raspberryPi), from: missing,
                                                target: .raspberryPi, out: $0) }.0, 1)
    }

    func testEdgeVentureOSHasNoListUnlessOneIsGiven() {
        let (status, out) = lines { Reports.edgeVentureOSVersions(nil, out: $0) }
        XCTAssertEqual(status, 0)
        XCTAssertTrue(out[0].hasPrefix("EdgeVenture OS has no list yet"))
        let (bad, said) = lines { Reports.edgeVentureOSVersions(URL(fileURLWithPath: "/no/such/os.json"), out: $0) }
        XCTAssertEqual(bad, 1)
        XCTAssertTrue(said[0].hasPrefix("Couldn't get the list of EdgeVenture OS images"), said[0])
    }

    func testInspectSaysWhatAFileIs() throws {
        // An EdgeVenture OS image, packed.
        let (s1, o1) = lines { Reports.inspect(Fixture.url("edgeventure-os-shape-arm64.img.xz"), out: $0) }
        XCTAssertEqual(s1, 0, "\(o1)")
        XCTAssertTrue(o1.contains { $0.contains("EdgeVenture OS") && $0.contains("Arm64") }, "\(o1)")

        let dir = FileManager.default.temporaryDirectory.appendingPathComponent("edgeflash-inspect-\(UUID().uuidString)")
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: dir) }
        // A test build is refused by its name, said straight after the size, and the report fails.
        let test = dir.appendingPathComponent("edgeventure-os-installed-1.2.3-amd64-TEST.img")
        try ShapeDisk.ours(.x86_64).write(to: test)
        let (s2, o2) = lines { Reports.inspect(test, out: $0) }
        XCTAssertEqual(s2, 1)
        XCTAssertEqual(o2.count, 2, "\(o2)")
        XCTAssertEqual(o2[1], "  " + TestBuildError.neverWritten(test.lastPathComponent).description)
        // Noise isn't anything it writes.
        let junk = dir.appendingPathComponent("junk.bin")
        try noise(70_000, seed: 41).write(to: junk)
        XCTAssertEqual(lines { Reports.inspect(junk, out: $0) }.0, 1)
        // A file that isn't there.
        let (s3, o3) = lines { Reports.inspect(dir.appendingPathComponent("gone.img"), out: $0) }
        XCTAssertEqual(s3, 1)
        XCTAssertEqual(o3.count, 1)
    }

    func testEveryErrorOfTheCoreHasWords() {
        let errors: [Error] = [WriteError.cancelled, DownloadError.http(404), CardListError.tooBig,
                               TestBuildError.neverWritten("a-TEST.img"), EdgeVentureOSError.notOurs]
        for e in errors {
            XCTAssertNotNil(ErrorWords.text(e), "\(e)")
            XCTAssertEqual(ErrorWords.plain(e), ErrorWords.text(e))
        }
        struct Other: Error {}
        XCTAssertNil(ErrorWords.text(Other()))
        XCTAssertFalse(ErrorWords.plain(Other()).isEmpty)
    }
}
