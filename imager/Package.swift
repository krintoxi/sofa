// swift-tools-version:5.9
// EdgeFlash (formerly Sofa Box Imager): EdgeVenture's own app for writing disks: Sofa Box OS, EdgeVenture OS, other Linux
// systems, Windows installers and images of your own, to SD cards, USB sticks and DVDs. The app is macOS 13 or newer; the shared core also builds on
// Windows and Linux.
import PackageDescription

// On Windows and Linux the shared core, its tests and the command line (edgeflash) are built. On Linux it lists and
// writes disks (ImagerLinux, CLinuxDisk); on Windows it only reads so far, and there is no window on either yet (see
// README, "On Windows and Linux").
#if os(macOS)
let targets: [Target] = [
    // Spawns /usr/libexec/authopen and receives the disk's file descriptor from it (C: SCM_RIGHTS needs the CMSG macros).
    .target(name: "CAuthOpen"),
    // Pure Swift, no disks: the lists, which disks may be written (DiskPolicy), the xz unpacker, the write-and-verify
    // engine, and the Windows stick (UDF and WIM readers, the WIM splitter, FAT32, the boot code).
    .target(name: "ImagerKit"),
    // macOS: DiskArbitration and IOKit (finding, unmounting and ejecting disks), authopen, keeping the Mac awake;
    // DiscRecording (the DVD burners) and hdiutil (burning).
    .target(name: "ImagerMac", dependencies: ["ImagerKit", "CAuthOpen"],
            linkerSettings: [.linkedFramework("DiskArbitration"), .linkedFramework("IOKit"),
                             .linkedFramework("Security"), .linkedFramework("DiscRecording")]),
    .executableTarget(name: "EdgeFlash", dependencies: ["ImagerKit", "ImagerMac"]),
    // The command line for Windows and Linux, built here too so the Mac's tests cover it. Named apart from the app:
    // "edgeflash" and "EdgeFlash" would be the same file on a Mac's disk.
    .executableTarget(name: "EdgeFlashCLI", dependencies: ["ImagerKit"], path: "Sources/CommandLine"),
    .testTarget(name: "ImagerKitTests", dependencies: ["ImagerKit"], resources: [.copy("Fixtures")]),
    .testTarget(name: "EdgeFlashTests", dependencies: ["EdgeFlash", "ImagerKit", "ImagerMac"]),
    // Tests only: a stand-in for authopen, so the descriptor hand-over is tested without a password.
    .executableTarget(name: "FakeAuthOpen", path: "Tests/FakeAuthOpen"),
    .testTarget(name: "ImagerMacTests", dependencies: ["ImagerKit", "ImagerMac", "CAuthOpen", "FakeAuthOpen"]),
]
let products: [Product] = [.executable(name: "EdgeFlash", targets: ["EdgeFlash"])]
#else
#if os(Linux)
let system: [Target] = [
    // Opening a disk alone and past the cache, unmounting, ejecting: ioctls Swift doesn't see.
    .target(name: "CLinuxDisk"),
    .target(name: "ImagerLinux", dependencies: ["ImagerKit", "CLinuxDisk"]),
]
let commandNeeds: [Target.Dependency] = ["ImagerKit", "ImagerLinux"]
#else
let system: [Target] = []
let commandNeeds: [Target.Dependency] = ["ImagerKit"]
#endif
let targets: [Target] = system + [
    .target(name: "ImagerKit"),
    // The command line: what EdgeFlash is on Windows and Linux so far.
    .executableTarget(name: "edgeflash", dependencies: commandNeeds, path: "Sources/CommandLine"),
    .testTarget(name: "ImagerKitTests", dependencies: ["ImagerKit"], resources: [.copy("Fixtures")]),
]
let products: [Product] = [.library(name: "ImagerKit", targets: ["ImagerKit"]),
                           .executable(name: "edgeflash", targets: ["edgeflash"])]
#endif

let package = Package(
    name: "EdgeFlash",
    platforms: [.macOS(.v13)],
    products: products,
    targets: targets
)
