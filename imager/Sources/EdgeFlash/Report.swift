import Foundation
import ImagerKit
import ImagerMac

/// `--versions` and `--disks`: what the app would show, as text. Reads only; never opens or writes a disk.
enum Report {
    static func run(versions: Bool, disks: Bool) -> Int32 {
        var needs: Int64 = 1
        var status: Int32 = 0
        if ImagerModel.chosenMode() == .edgeventureOS {
            if versions { status = edgeVentureOSVersions() }
            if disks { printDisks(needs: 1) }
            return status
        }
        let url = ImagerModel.chosenListURL()
        let target = ImagerModel.chosenTarget()           // --for pc: the PC's versions, and what a stick must hold
        let result = Reports.sofaBoxList(url, for: target, userAgent: "EdgeFlash/\(ImagerModel.version)")
        if case .success(let list) = result { needs = (list.newest ?? list.all.first)?.extractSize ?? 1 }
        if versions || (try? result.get()) == nil {
            status = Reports.versions(result, from: url, target: target) { print($0) }
        }
        if disks, target.burns {
            print("DVD burners (a blank DVD must hold \(ByteSize.text(needs))):")
            let burners = BurnerList.snapshot()
            for b in burners {
                print("  \(b.refusal(needs: needs) == nil ? "OFFERED" : "refused")  \(b.name)  \(b.subtitle(needs: needs))  \(b.id)")
            }
            if burners.isEmpty { print("  No DVD burner: plug one in and put a blank DVD in.") }
        } else if disks {
            printDisks(needs: needs)
        }
        return status
    }

    /// `--versions --for edgeventure-os`: the entries of the list given, or that there is none yet. No disk is touched.
    static func edgeVentureOSVersions() -> Int32 {
        Reports.edgeVentureOSVersions(ImagerModel.chosenOSListURL(), userAgent: "EdgeFlash/\(ImagerModel.version)") { print($0) }
    }

    private static func printDisks(needs given: Int64) {
        var needs = given
        let target = ImagerModel.chosenTarget()
        // EdgeVenture OS, Linux, Windows or an image of your own: what's written decides the size, so every disk is
        // judged on the rest of the rule here, and the window checks the size once it's chosen.
        let mode = ImagerModel.chosenMode()
        if mode != .sofaBox { needs = 1 }
        let snap = DiskList.snapshot()
        let (offered, refused) = snap.sorted(needs: needs)
        print(mode != .sofaBox ? "Disks (for \(mode.choice); the size needed shows in the window once it's chosen):"
              : "Disks (a \(target.word) must hold \(ByteSize.text(needs))):")
        for d in offered {
            print("  OFFERED  /dev/\(d.bsdName)  \(d.displayName)  \(ByteSize.text(d.sizeBytes))  \(d.protocolName ?? "?")")
        }
        for (d, why) in refused {
            print("  refused  /dev/\(d.bsdName)  \(d.displayName)  \(ByteSize.text(d.sizeBytes))  \(d.protocolName ?? "?")")
            for w in why { print("             \(w.text)") }
        }
        if offered.isEmpty {
            print("  Nothing to write: put \(mode == .sofaBox && target == .raspberryPi ? "an SD card" : "a USB stick") in.")
        }
    }

    /// `--inspect FILE`: what EdgeFlash makes of an image file, and for a Windows ISO the stick it would make. Reads only.
    static func inspect(_ url: URL) -> Int32 { Reports.inspect(url) { print($0) } }

    /// `--systems`: the other systems' newest releases, as found on their own sites now.
    static func systems() -> Int32 {
        Reports.systems(with: URLSessionFetcher(userAgent: "EdgeFlash/\(ImagerModel.version)")) { print($0) }
    }
}
