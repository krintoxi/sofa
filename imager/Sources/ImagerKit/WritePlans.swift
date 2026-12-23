import Foundation

/// What goes on the disk for each kind of file on this computer: the same plans in the Mac app and on the command line.
/// Each is made once the disk has been looked at again, from the file as it is then.
extension WritePlan {
    /// A Windows stick from the owner's ISO, laid out for a disk of this size: every file read from the ISO as it's
    /// written, the stick read back against what was written.
    public static func windows(iso url: URL, options: WindowsOptions, diskBytes: Int64, sectorBytes: Int) throws -> WritePlan {
        let iso = try FileRandomAccess(url: url)
        let (stick, built) = try WindowsStick.build(iso: iso, diskBytes: diskBytes, sectorBytes: sectorBytes, options: options)
        let layout = stick.layout
        return WritePlan(name: built.title, size: layout.length, sha256: nil, packed: false, downloads: false) {
            LayoutSource(layout)
        }
    }

    /// An image of the owner's own, written whole (or unpacked, for `.xz`), read back against what was read.
    public static func image(_ url: URL, kind: ImageKind, bytes: Int64) throws -> WritePlan {
        // The last gate: a test build is never written, however it was chosen.
        try TestBuild.refuse(url.lastPathComponent)
        var packed = false
        if case .packedImage = kind { packed = true }
        return file(url, name: url.lastPathComponent, bytes: bytes, packed: packed)
    }

    /// An EdgeVenture OS image, read again here: what's written is what was shown (ours, for the chip shown, no test build).
    public static func edgeVentureOS(_ url: URL, image: EdgeVentureOSImage) throws -> WritePlan {
        let now = try EdgeVentureOS.read(try FileRandomAccess(url: url), name: url.lastPathComponent)
        guard now == image else { throw EdgeVentureOSError.changed }
        return file(url, name: image.title, bytes: image.bytes, packed: image.packed)
    }

    private static func file(_ url: URL, name: String, bytes: Int64, packed: Bool) -> WritePlan {
        WritePlan(name: name, size: bytes, sha256: nil, packed: packed, downloads: false) {
            packed ? try FileSource(url: url) as PackedSource : RandomAccessSource(try FileRandomAccess(url: url))
        }
    }

    /// A card from a list or a system from its project's site, downloaded as it's written.
    public static func fetched(_ card: Card, userAgent: String = EdgeFlashInfo.userAgent) throws -> WritePlan {
        try TestBuild.refuse(card.url.lastPathComponent)
        return .card(card) {
            if card.url.isFileURL { return try FileSource(url: card.url) as PackedSource }
            return HTTPSource(url: card.url, expectedSize: card.downloadSize, userAgent: userAgent)
        }
    }
}
