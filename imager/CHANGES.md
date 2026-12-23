# EdgeFlash: what's new

The Mac app in this folder. Each build on `main` replaces the zip on the
[`sofa-box-imager` release](https://github.com/krintoxi/sofa/releases/tag/sofa-box-imager). Its version is `VERSION`
here. Until 0.3.0 its changes were written up with Sofa Box OS's, in `deploy/sofa-box/CHANGES.md`.

## 0.8.1

**The Mac app's window: nothing off the edge, and everything can be seen.** The look is the same.

- **More disks than the window holds now scroll.** The Windows 11 screen with both switches ticked already filled it: a
  second stick, or opening "Not shown", pushed the heading off the top. The button that writes stays where it is.
- **A DVD burner that can't be used says why in words that can be read.** They were faded almost into the background.
- **Controls have an outline you can find them by**, and light up under the pointer. The outlines of the choices, menus,
  quiet buttons and the name field were 1.7:1 against the background at best; they're over 3:1 now. A test works the
  contrast of every colour out, words (4.5:1) and controls.
- **VoiceOver** reads the progress as a percentage, says when a write ends and how, says which version or system a menu
  has chosen, and reads tick boxes as ticked or not.
- **The keyboard's place has a ring round it**, on every button, choice, menu and disk (with Keyboard navigation on in
  System Settings). Not yet seen working: the tests can't press Tab in a window that isn't in front.
- **Reduce Motion** is followed: the waiting bar stands still, and nothing slides or shrinks.
- **The window left open holds on to nothing**: 2,400 looks at the disks and as many at the DVD burners (two hours of
  On a DVD) added no memory. The check is `WindowTests/testLeftOpen`, run when asked.

## 0.8.0

**EdgeFlash writes disks on Linux, and the Mac app leaves nothing behind.**

- **`edgeflash --disks` on Linux** lists the USB sticks and SD cards it would write, and says why not for every other
  disk: inside the computer, a hard drive on USB, over 520 GB, read-only, in use by the system, and so on. What the
  kernel doesn't say about a disk counts against it.
- **`sudo edgeflash --write WHAT --to /dev/sdX`** writes a file from the computer, Sofa Box OS from our list, or a system
  from the Linux list, with the Mac app's own engine: the first megabyte last, every byte read back from the disk itself,
  left blank when it fails or is stopped. It shows the disk and asks for its name to be typed first, checks again that
  it's still the same disk, unmounts it (never by force), opens it so that nothing else can use it meanwhile, and ejects
  it. Windows ISOs become sticks there too, with the app's two Windows 11 switches as options. Ctrl-C stops it and leaves
  the disk blank. README, "On Windows and Linux", has the rules and the exit codes.
- **The Mac app no longer keeps finished downloads in memory.** Each one stayed until the app was closed. It was little:
  measured over hundreds of downloads, about 19 KB each before and 6 KB now. Writing holds under 20 MB whatever the
  image's size, and thirty writes in a row added nothing.
- **DVDs no longer fill the disk.** A stopped or failed DVD download left its part (up to 1.5 GB) in
  `~/Library/Caches/SofaBoxImager`, and a burned disc's file stayed there for good. Now a part goes at once, and a disc's
  file is kept a week, for burning another. Old ones are cleared when the app opens.
- **A long-run check**, for a Mac and for Linux: `SOFA_IMAGER_LONG_RUN=30 swift test --filter LongRunTests` writes 256 MB
  thirty times and downloads 300 files, and fails if memory grows.
- **Tried in a virtual PC** (Ubuntu 24.04 on Arm, QEMU, 2026-12-23), with the program GitHub built: an image written to a
  USB stick and to an SD card in a slot, both read back right by other tools; Debian 13.8.0 downloaded and written; every
  refusal, with the stick's contents untouched; a stick mounted where a desktop puts it, unmounted and written; nobody
  could mount it meanwhile; Ctrl-C left it blank; no file or process stayed behind; 27 MB of memory at most.
  `scripts/try-linux-write.sh` does it again (30 checks), and refuses to run anywhere but in a QEMU machine. It found one
  fault, fixed here: Linux locks a stick in while it's open, so it wasn't ejected.
- **What hasn't run**: a real stick or card on Linux. On Windows `edgeflash` still only reads. The Linux and Windows
  programs aren't published yet.

## 0.7.0

**A read-back that says where it went wrong, and EdgeFlash's first program for Windows and Linux.**

- **When a card or stick reads back wrong, EdgeFlash says where, and what that looks like.** Before, it said only
  that the bytes differed. Now each megabyte gets a quick mark as it goes to the disk (the first megabyte, written
  last, and the zero-padded last one included), and the read-back compares them, megabyte by megabyte, and reads on
  to the end after the first difference. The message then says which of these it is:
  - **here and there** ("in 3 of its 5,000 megabytes, the first at 1.29 GB and the last at 4.2 GB"): a failing card,
    or a reader or USB port losing bytes. Try another port or reader first, then another card;
  - **from a point on** ("from 3.9 GB on"): a card that holds less than it claims, as fake cards do, or one that has
    failed there;
  - **a card that wraps around**: a megabyte came back as one written further on, so the card really holds about
    that distance ("it holds about 32 GB, not the 64 GB it claims");
  - **almost everywhere**: nothing written came back as it was.
  If the card then stops answering, that's said too, after where it differed, instead of only the read error. The
  whole SHA-256 still decides; the marks only say where. The card is still left blank when it fails. This came from a
  real stick that read back wrong once and dropped off the USB port during the read-back the next time: the message
  couldn't tell a dying stick from a bad port.
- **`edgeflash`, a program for Windows and Linux.** The reports that were inside the Mac app (`--ours`, `--versions`,
  `--inspect FILE`, `--systems`) are now part of the shared core, and a small program built from it runs them on
  Windows (Intel and Arm) and Linux (Intel and Arm). It reads only: it opens no disk and writes nothing; listing and
  writing disks there come next (`--disks` and `--write` say so). The Mac app prints exactly what it printed, from
  the same code.
- **Built and tried on GitHub's machines, kept there only.** Each change builds `edgeflash` for the four systems, and
  runs it where nothing of Swift is installed: on Linux in Ubuntu's own image (Swift's libraries are inside the
  program; it needs the system's curl, the `libcurl4t64` package on Ubuntu and Debian), on Windows from its own folder with the Swift runtime's DLLs beside it and Swift taken off the search
  path. There it reads our real list from GitHub. The builds are kept with each run (`edgeflash-linux-x86_64`,
  `-linux-arm64`, `-windows-x86_64`, `-windows-arm64`); they aren't published anywhere yet, and aren't signed.
- **What hasn't run**: a real Windows or Linux PC (only GitHub's machines and containers), any disk on Windows or
  Linux, and the new read-back on a real failing or fake card (it's tested with made-up ones: a flipped bit in the
  first, a middle and the padded last megabyte, a card that drops what goes past its real end, one that wraps
  around, one where nothing comes back, and a stick that goes away mid-read).

## 0.6.0

**Sofa Box Imager is EdgeFlash now.** It writes Sofa Box cards, EdgeVenture OS and your own images, and Linux and
Windows sticks too, so it has a name of its own. Nothing it does changed.

- **The new name everywhere you see one:** `EdgeFlash.app`, the window, the menus and the About box, the line in macOS's
  password prompt ("EdgeFlash needs your password to write the card."), the program inside (`EdgeFlash --ours`,
  `--versions`, `--disks`, `--systems`, `--inspect FILE`), the zip (`EdgeFlash-0.6.0-mac-unsigned.zip`) and the guide.
  The window's heading says what it writes: Sofa Box cards, EdgeVenture OS and your own images. Help has an
  **EdgeFlash Guide** beside the Sofa Box Guide.
- **Its own icon:** a lightning bolt drawn on a pixel grid, phosphor green with a hot pink shadow on ink, instead of
  Sofa's icon. `scripts/make-icon.swift` draws it; the build makes every size from it.
- **What kept the old name, so installed copies and links keep working:** the bundle id
  (`uk.edgeventure.sofa-box-imager`: an installed copy is the same app to macOS, and EdgeFlash replaces it), the release
  tag `sofa-box-imager` (edgeventure.uk and shared links find the newest zip there), the download cache folder
  (`~/Library/Caches/SofaBoxImager`) and the `SOFA_BOX_IMAGER_LIST` / `SOFA_IMAGER_*` variables. The app stores no
  settings and installs no helper, so nothing else carries over. README, "The name", has the whole list.
- Downloads now say `EdgeFlash/0.6.0` as their user agent.

## 0.5.0

**Every system we make is in the Imager now: EdgeVenture OS joins Sofa Box OS.** The window has a fifth choice,
**EdgeVenture OS**, beside Sofa Box OS, Linux, Windows and Your own image.

- **EdgeVenture OS, from its image file.** Its installed image is a whole disk for a PC (x86-64) or an Arm computer
  that starts by UEFI (not a Raspberry Pi): an `.img`, or the same packed (`.img.xz`). Choose the file and the Imager
  reads its partition table first: it must be ours (a GPT with our `esp` and `root` partitions), the chip is told from
  the root partition's type, and a file whose name says one chip while the disk inside is for the other is refused.
  Then it's written to a stick or a drive byte for byte and read back, like everything else. The system grows to fill
  the stick at its first start. There is no download of it yet, so nothing is fetched: the file comes from this Mac.
- **From a list later.** EdgeVenture OS's images can sit in a list of their own, in the same format as Sofa Box OS's,
  under tags of their own (`edgeventure-os-x86_64`, `edgeventure-os-arm64`). No such list is published, and the app has
  no address for one: it reads one only when given (`--edgeventure-os-list FILE-or-URL`, or the
  `EDGEVENTURE_OS_IMAGER_LIST` environment variable), and then offers its entries above the file button, downloaded
  and checked against the list's SHA-256. `tools/sofa-box-imager-list.py edgeventure-os` makes such a list from packed
  images on this computer. Sofa Box OS's own list is unchanged and never carries it.
- **A test build is never written.** A file whose name ends in `-TEST.img` or `-TEST.img.xz` (any case) is a build for
  our own test machines, with a way in that a real one must never have. The Imager refuses it everywhere: as an
  EdgeVenture OS image, as Your own image, as an entry in any list (left out), again as the write starts (before
  anything on the disk is unmounted), and `--inspect` says so and fails. The list tool refuses to list one, and its
  `check` refuses any list that names one. The rule goes by the name: a test build that was renamed isn't recognised.
- **`--ours`** prints each system of ours with its own name, one line about it, and what it's written to: Sofa Box OS
  for a Raspberry Pi, for a PC and on a DVD, and EdgeVenture OS for a PC and for an Arm computer. It reads nothing from
  the network. `--for edgeventure-os` opens the window on the new choice, and `--inspect FILE` says when a file is an
  EdgeVenture OS image, its version and its chip.
- The window's smallest width is 680 points (it was 640), so the five choices fit on one line.
- **What was tried**: a real x86-64 image (3.08 GB) written by the app's own job to a plain file attached as a disk
  1 GB bigger, through the raw device, read back, and compared byte for byte with the image by a reader apart from the
  writer. **What wasn't**: a real stick, a real PC or Arm computer starting from one, a real Arm64 image (no clean one
  exists yet; the Arm64 path is tested with made-up disks), and a real packed image.

## 0.4.3

**The shared core builds and passes its tests on Windows**, on GitHub's Windows machines (Intel and Arm). The Mac app
does what 0.4.0 did, and there is still nothing to download for Windows or Linux.

- **The core's file reading and writing has a Windows way.** Windows has no `pread`, `pwrite` or `fsync`. All of it is
  in one file now (`FileIO`): on the Mac and Linux the same calls as before, on Windows `ReadFile` and `WriteFile`
  with the place given in an `OVERLAPPED`, and `FlushFileBuffers`. There a file is opened as bytes (not text), its
  length is counted in 64 bits (`fstat`'s is 32), and other programs may read, write or delete it meanwhile.
- **Three new tests, on every system**: a write and a read past 4 GB land where they were asked to and not 4 GB lower,
  a read at a file's end gets nothing without an error, line ends and a Ctrl-Z go in and come out as they are, and a
  file that isn't there doesn't open.
- **GitHub runs the core's tests on Windows** beside the Macs and Linux: Windows Server 2025 on Intel and Windows 11 on
  Arm, with Swift 6.4.2 from swift.org's own installer, whose SHA-256 and signature the job checks first. The same 128
  tests as on Linux, with the same three left out (the fresh-disk check, which needs macOS, and the two run only when
  asked); any other skip fails the job. The boot code is assembled again there with the Swift toolchain's clang.
- The test files are marked as bytes for git (`.gitattributes`), so a Windows checkout doesn't change their line ends.
- **What hasn't run**: plain files stand in for disks in these tests. On Windows the core has never written a disk,
  nothing has run on a real Windows PC, and there is no program yet: `--inspect`, `--systems` and `--disks` are still
  part of the Mac app. Listing disks and writing one on Windows come after a command line built from the core.

## 0.4.2

**Every core test now runs on Linux too**, not only on the Mac. The Mac app does what 0.4.0 did.

- **The test disks macOS's own tools make are committed** (`Tests/ImagerKitTests/Fixtures/disks`): Windows-like ISOs
  (11, 10, 7 with its `efisys.bin`, ARM64, 11 with its own `autounattend.xml`), an ISO without Windows parts and a
  plain ISO 9660 from `hdiutil makehybrid`, and `efisys.bin` from `newfs_msdos`. Each is kept as a skeleton, the disk
  exactly as the tool wrote it with the files the tests make themselves zeroed (about 8 KB packed for a 3.3 MB ISO),
  plus where each file's bytes go back; put back, its SHA-256 must be the one macOS's disk had. `scripts/disk-fixtures.sh`
  makes them again on a Mac, and on the Mac a test makes them afresh to check they still read the same.
- **The stick is read back by a FAT32 reader written for the tests**, apart from the code that makes it. On the Mac
  every read must match macOS's own FAT driver file for file; on Linux it's the reader. `fsck_msdos` stays the Mac's.
- So the 15 tests that skipped on Linux in 0.4.1 run there: the UDF reader, finding and telling Windows ISOs apart,
  the FAT32 stick as a whole (its files, BOOTMGR's run, the same ISO making the same stick), Windows 7's loader, the
  switches' file and what kind of ISO a file is. They found one more difference between the systems: macOS lists
  "ñandú.inf" with a combining tilde and Linux keeps the name as it was made, so the tests look files up by Swift
  string, which matches either way.
- GitHub's Linux job now allows only the fresh-disk check (it needs macOS) and the tests run when asked to skip.

## 0.4.1

**The shared core builds and passes its tests on Linux**, the first step to Windows and Linux versions (README, "On
Windows and Linux"). The Mac app does what 0.4.0 did.

- **Our own xz unpacker** (`XZUnpacker`: the xz container and LZMA2) **and SHA-256** (`SHA256Hasher`), for Windows and
  Linux, where Apple's Compression and CryptoKit don't exist. The Mac keeps Apple's for now. Both are tested on files
  packed by `xz` 5.8.4 with every check type (CRC32, CRC64, SHA-256, none), odd literal and position settings, a 4 KiB
  dictionary, ten blocks, `-9e`, and chunks stored rather than packed; a filter before LZMA2 (x86) is named and
  refused, and damage one bit at a time across four files never gives other bytes without an error. On two real
  images, both unpackers and both SHA-256s agree with each other and with the image's list: the Sofa Box OS 1.1.87
  card (5.2 GB unpacked), which ours unpacks as fast as Apple's (102 MB/s against 105 on an Apple silicon Mac), and
  Raspberry Pi OS Lite of 2026-10-06 (3.1 GB, packed by Raspberry Pi with a 64 MiB dictionary; 92 against 134). Our SHA-256 does 170 to 300 MB/s against CryptoKit's 1,600 to 2,300
  (it uses the chip's SHA-256 instructions; ours doesn't yet).
- **Our own reader for the editions list in a Windows image** (`LiteXML`), used on the Mac too: it reads a Windows
  11-shaped list exactly as Foundation's `XMLParser` does, so no XML library is needed elsewhere.
- **The same answers everywhere.** Foundation's `$` in a regular expression also matches before a final newline on
  Linux, not on the Mac: the disk rule's name check ("disk" and digits) is now checked byte by byte, and the list's
  dates, the Linux list's file names and a download's `Content-Range` must match as a whole. A Linux test run caught it.
- `Package.swift` builds only the core and its tests off the Mac; GitHub runs them on Linux (Intel and Arm) beside the
  Macs. The 15 tests that need macOS's own `hdiutil` or `newfs_msdos` for their test disks skip there, and any other
  skip fails the job. So on Linux the UDF reader, finding Windows in an ISO and the FAT32 stick as a whole haven't run
  yet; committing test disks made by those tools comes next.
- `scripts/xz-fixtures.py` remakes the new xz test files.

## 0.4.0

**A universal imager: other Linux systems, Windows installers and your own images, as well as Sofa Box OS.** The
switch at the top of the window has four choices now: Sofa Box OS (as before: For a Raspberry Pi, For a PC, On a DVD),
**Linux**, **Windows** and **Your own image**. Whatever is written goes through the same writer as a Sofa Box card:
the same disk rule, the first megabyte held back and written last, every byte read back and checked, then ejected.

- **Linux.** A short list we keep: Ubuntu Desktop (the newest LTS), Debian (the stable installer), Fedora Workstation,
  Linux Mint Cinnamon, and Raspberry Pi OS with and without its desktop. Nothing in the list names a version: each
  entry finds its project's newest release on the project's own site when it's chosen, and the file is checked against
  that project's own SHA-256 list, fetched fresh over HTTPS (Ubuntu's and Debian's SHA256SUMS, Mint's sha256sum.txt,
  Fedora's releases.json, Raspberry Pi's own list). An ISO is written to the stick whole, as its project publishes it;
  Raspberry Pi OS is unpacked as it's written, to an SD card.
- **Windows 7, 8.1, 10 and 11**, from an ISO you bring. Sofa Box Imager never downloads Windows; for 10 and 11 it links
  to Microsoft's own download pages. It reads the ISO itself (its UDF file system, and the Windows image's own list of
  editions) and makes a FAT32 stick that starts PCs with UEFI, Secure Boot on or off, and older ones with BIOS:
  - `install.wim` over FAT32's 4 GB limit is split into `install.swm`, `install2.swm`… the way Microsoft documents for
    FAT32 (`DISM /Split-Image`): every piece of it copied byte for byte, nothing unpacked. Windows Setup reads the parts
    by itself.
  - BIOS PCs start from our own boot code: an MBR and a FAT32 boot sector, written here in assembly
    (`imager/boot/*.S`), that load Windows' BOOTMGR the way Windows' own boot sector does. No boot code is taken from
    Windows or from another tool.
  - Windows 7's UEFI loader is only inside its ISO's UEFI boot image; it's copied out of it. Windows 7 still wants a PC
    with legacy boot (CSM) on and Secure Boot off, and the window says so.
  - **Windows 11 switches, each off unless ticked:** skip Setup's TPM 2.0, Secure Boot, processor and 4 GB RAM checks
    (Microsoft's LabConfig keys), and a local account instead of a Microsoft account (it has no password at first:
    Windows signs it in once by itself, then asks for a new password at the next sign-in). Ticked, they're written as an `autounattend.xml` at the stick's root; nothing else about Setup changes,
    and nothing in it chooses or erases a disk.
- **Windows on a DVD**: "On a DVD" burns the Windows ISO itself to a blank DVD, as it is (Windows 7 and 8.1 fit a
  4.7 GB DVD, Windows 10 needs a double-layer one, Windows 11 fits none), with macOS's `hdiutil burn` and the disc read
  back against the ISO, as Sofa Box OS's DVD is. Your own ISOs can be burned the same way.
- **Your own image.** An `.iso` that's also a disk (every Linux ISO now), an `.img`, or a packed `.img.xz`, written
  whole and read back against what was read. A Windows ISO is sent to Windows; an ISO that only starts from a DVD is
  refused, with why.
- `SofaBoxImager --inspect FILE` says what the Imager makes of a file (and, for a Windows ISO, the stick it would make);
  `--systems` lists the Linux list's newest releases as found on their sites now. Both only read.
- The disk rule is unchanged: one pure function, `DiskPolicy.refusals`, and only a removable, physical, whole disk is
  ever offered. Its words no longer assume Sofa Box OS.

**Proven, and how.** Every kind of media was written by the app's own `WriteJob` through a raw device to a disk image
and started in QEMU on this Mac (UEFI with OVMF and Microsoft's Secure Boot keys, and BIOS with SeaBIOS): Windows 11
(build 26300) and Windows 10 (22H2) from Microsoft's ISOs to Windows Setup both ways, Secure Boot read back as on from
inside Windows PE, the editions listed from the split parts, and the Windows 11 switch passing Setup's check in a PC
with no TPM. Then a whole Windows 11 install from the switches stick (UEFI, Secure Boot on, no TPM, no network):
Windows copied from the split parts, started from its own drive, the local account made with no Microsoft account and
no network, and its new password asked for at the second sign-in. Debian 13.7 (downloaded by the app from Debian) and Fedora 45 to their boot menus both ways; Raspberry Pi
OS Lite written and read back as Raspberry Pi's SHA-256 (a Pi can't be started in QEMU here). The imager README has
the details. **On real hardware**, once: the owner wrote Windows 11 to a 62 GB USB stick on an Intel Mac (macOS 13.7.8)
and installed it on a laptop from that stick ("it worked, tested on real hardware", 2026-11-15). No real SD card, Linux
stick or DVD yet.
