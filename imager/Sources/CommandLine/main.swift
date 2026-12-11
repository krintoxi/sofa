import Foundation
import ImagerKit

// edgeflash: EdgeFlash on the command line, for Windows and Linux (and the Mac, where the app has the same reports).
// So far it reads only: what our systems are, what's in our list, what an image file is, and where the other systems'
// newest releases are. It opens no disk and writes nothing; listing and writing disks on Windows and Linux come next.

let args = Array(CommandLine.arguments.dropFirst())
let choices = CommandLineChoices.current
func say(_ line: String) { print(line) }

let help = """
    EdgeFlash \(EdgeFlashInfo.version): writes Sofa Box OS, EdgeVenture OS, other Linux systems, Windows installers and \
    your own images to SD cards and USB sticks, and reads every byte back.

    On this system it reads only, so far:
      edgeflash --ours                    our systems, and what each is written to
      edgeflash --versions [--for pc|dvd] Sofa Box OS's versions in our list (--list FILE-or-URL for another list)
      edgeflash --versions --for edgeventure-os --edgeventure-os-list FILE-or-URL
                                          EdgeVenture OS's images in the list given
      edgeflash --inspect FILE            what an image file is (and for a Windows ISO, the stick it would make)
      edgeflash --systems                 the other Linux systems' newest releases, from each project's own site
      edgeflash --version                 this program's version

    Listing and writing disks here (--disks, --write) aren't in this version: on a Mac, the EdgeFlash app does both.
    The guide: https://github.com/krintoxi/sofa/blob/main/imager/README.md
    """

if args.isEmpty || args.contains("--help") || args.contains("-h") {
    print(help)
    exit(args.isEmpty ? 2 : 0)
}
if args.contains("--version") { print("EdgeFlash \(EdgeFlashInfo.version)"); exit(0) }
if let i = args.firstIndex(of: "--inspect") {
    guard i + 1 < args.count else { print("--inspect needs a file."); exit(2) }
    exit(Reports.inspect(CommandLineChoices.fileURL(args[i + 1]), out: say))
}
if args.contains("--ours") { print(OurSystems.report()); exit(0) }
if args.contains("--systems") { exit(Reports.systems(out: say)) }
if args.contains("--disks") || args.contains("--write") {
    print("Listing and writing disks isn't in EdgeFlash \(EdgeFlashInfo.version) on this system yet: it reads only "
          + "(--ours, --versions, --inspect, --systems). On a Mac, the EdgeFlash app lists and writes disks.")
    exit(2)
}
if args.contains("--versions") {
    if choices.wantsEdgeVentureOS { exit(Reports.edgeVentureOSVersions(choices.osListURL, out: say)) }
    exit(Reports.versions(Reports.sofaBoxList(choices.listURL, for: choices.target), from: choices.listURL,
                          target: choices.target, out: say))
}
print("Not something edgeflash knows: \(args.joined(separator: " ")). edgeflash --help lists what it does.")
exit(2)
