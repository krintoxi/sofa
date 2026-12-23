#if os(Linux)
import CLinuxDisk
import Foundation
import Glibc
import ImagerKit

/// The real system: the kernel's files for the disks, and its own calls to unmount, open and eject one.
public struct RealLinuxDisks: LinuxDiskSystem {
    public init() {}

    public static var isAdministrator: Bool { geteuid() == 0 }

    public func disks() -> [LinuxDisk] { LinuxDisks.all() }

    public func unmount(_ mountPoint: String) throws {
        let code = clinuxdisk_unmount(mountPoint)
        // EINVAL: nothing is mounted there any more.
        if code != 0 && code != EINVAL {
            throw code == EPERM ? LinuxDiskError.notAdministrator : LinuxDiskError.unmountFailed(mountPoint, code)
        }
    }

    public func open(_ disk: LinuxDisk) throws -> OpenLinuxDisk {
        var fd: Int32 = -1
        switch clinuxdisk_open(disk.devicePath, &fd) {
        case 0: break
        case EBUSY: throw LinuxDiskError.inUse
        case EACCES, EPERM: throw LinuxDiskError.notAdministrator
        case ENOENT, ENXIO, ENOMEDIUM: throw LinuxDiskError.gone(disk.devicePath)
        case let code: throw LinuxDiskError.openFailed(code)
        }
        return try RealOpenDisk(fd: fd)
    }
}

final class RealOpenDisk: OpenLinuxDisk {
    let device: BlockDevice
    let sizeBytes: Int64
    let blockSize: Int
    let number: String
    let sequence: UInt64?
    private var fd: Int32

    init(fd: Int32) throws {
        var bytes: UInt64 = 0, seq: UInt64 = 0
        var sector: UInt32 = 0, major: UInt32 = 0, minor: UInt32 = 0
        let code = clinuxdisk_facts(fd, &bytes, &sector, &major, &minor, &seq)
        if code != 0 {
            Glibc.close(fd)
            throw LinuxDiskError.openFailed(code)
        }
        self.fd = fd
        device = FileDescriptorDevice(fd: fd)
        sizeBytes = Int64(clamping: bytes)
        blockSize = Int(sector)
        number = "\(major):\(minor)"
        sequence = seq == 0 ? nil : seq
    }

    func eject() -> Bool { clinuxdisk_eject(fd) == 0 }

    func close() {
        if fd >= 0 { Glibc.close(fd) }
        fd = -1
    }

    deinit { close() }
}
#endif
