import Foundation
import ImagerKit

// edgeflash: EdgeFlash on the command line, for Windows and Linux (and the Mac, where the app has the same reports).
// On Linux it lists disks and writes them. On Windows it only reads so far.

setvbuf(stdout, nil, _IOLBF, 1 << 16)                         // each line as it's said, through a pipe too

let args = Array(CommandLine.arguments.dropFirst())
let choices = CommandLineChoices.current
func say(_ line: String) { print(line) }

#if os(Linux)
let disksHelp = """
      edgeflash --disks                   the USB sticks and SD cards it would write, and why not the others
      sudo edgeflash --write WHAT --to /dev/sdX
                                          writes WHAT to that disk, erasing it, and reads every byte back
          WHAT  a file here (.img, .img.xz, a Linux or Windows .iso), or fetched as it's written:
                sofa-box (with --for pc for a PC; sofa-box:1.1.107 for that version),
                \(Catalog.entries.map(\.id).joined(separator: ", "))
          --yes                           doesn't ask first (for scripts)
          --windows11-skip-checks, --windows11-account NAME
                                          for a Windows 11 ISO, the app's two switches

    """
#else
let disksHelp = """

    Listing and writing disks (--disks, --write) aren't here yet: the EdgeFlash app does both on a Mac, and edgeflash \
    does on Linux.
    """
#endif

let help = """
    EdgeFlash \(EdgeFlashInfo.version): writes Sofa Box OS, EdgeVenture OS, other Linux systems, Windows installers and \
    your own images to SD cards and USB sticks, and reads every byte back.

      edgeflash --ours                    our systems, and what each is written to
      edgeflash --versions [--for pc|dvd] Sofa Box OS's versions in our list (--list FILE-or-URL for another list)
      edgeflash --versions --for edgeventure-os --edgeventure-os-list FILE-or-URL
                                          EdgeVenture OS's images in the list given
      edgeflash --inspect FILE            what an image file is (and for a Windows ISO, the stick it would make)
      edgeflash --systems                 the other Linux systems' newest releases, from each project's own site
      edgeflash --version                 this program's version
    \(disksHelp)
    The guide: https://github.com/krintoxi/sofa/blob/main/imager/README.md
    """

if args.isEmpty || args.contains("--help") || args.contains("-h") {
    print(help)
    exit(args.isEmpty ? 2 : 0)
}
if args.contains("--version") { print("EdgeFlash \(EdgeFlashInfo.version)"); exit(0) }
if args.contains("--write") {                                  // first: its line may hold the others' words
    #if os(Linux)
    exit(writeDisk(args))
    #else
    print(notHere)
    exit(2)
    #endif
}
if let i = args.firstIndex(of: "--inspect") {
    guard i + 1 < args.count else { print("--inspect needs a file."); exit(2) }
    exit(Reports.inspect(CommandLineChoices.fileURL(args[i + 1]), out: say))
}
if args.contains("--ours") { print(OurSystems.report()); exit(0) }
if args.contains("--systems") { exit(Reports.systems(out: say)) }
if args.contains("--disks") {
    #if os(Linux)
    exit(Reports.linuxDisks(LinuxDisks.all(), out: say))
    #else
    print(notHere)
    exit(2)
    #endif
}
if args.contains("--versions") {
    if choices.wantsEdgeVentureOS { exit(Reports.edgeVentureOSVersions(choices.osListURL, out: say)) }
    exit(Reports.versions(Reports.sofaBoxList(choices.listURL, for: choices.target), from: choices.listURL,
                          target: choices.target, out: say))
}
print("Not something edgeflash knows: \(args.joined(separator: " ")). edgeflash --help lists what it does.")
exit(2)
