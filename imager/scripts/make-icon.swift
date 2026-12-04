// Draws EdgeFlash's icon (Resources/AppIcon.png, 1024 x 1024) from the pixel map below: our own drawing, no tools from
// elsewhere. EdgeVenture's colours: ink, phosphor green for the bolt, hot pink for its hard shadow.
//
//   swift scripts/make-icon.swift Resources/AppIcon.png
import AppKit

let bolt = [
    ".......#####",
    "......#####.",
    ".....#####..",
    "....#####...",
    "...#####....",
    "..#####.....",
    ".##########.",
    ".##########.",
    "......####..",
    ".....####...",
    ".....###....",
    "....###.....",
    "....##......",
    "...##.......",
    "...#........",
]

let size = 1024
let ink = NSColor(srgbRed: 0x05 / 255.0, green: 0x07 / 255.0, blue: 0x06 / 255.0, alpha: 1)
let plate = NSColor(srgbRed: 0x0C / 255.0, green: 0x12 / 255.0, blue: 0x0F / 255.0, alpha: 1)
let green = NSColor(srgbRed: 0x39 / 255.0, green: 0xFF / 255.0, blue: 0x88 / 255.0, alpha: 1)
let pink = NSColor(srgbRed: 0xFF / 255.0, green: 0x2E / 255.0, blue: 0x88 / 255.0, alpha: 1)

let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: size, pixelsHigh: size, bitsPerSample: 8,
                           samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB,
                           bytesPerRow: 0, bitsPerPixel: 0)!
NSGraphicsContext.saveGraphicsState()
NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
let cg = NSGraphicsContext.current!.cgContext
cg.translateBy(x: 0, y: CGFloat(size)); cg.scaleBy(x: 1, y: -1)        // rows run down, like the map

// The plate: macOS's icon grid (824 on 1024, corners of 185), ink with a dim edge.
let box = CGRect(x: 100, y: 100, width: 824, height: 824)
let shape = CGPath(roundedRect: box, cornerWidth: 185, cornerHeight: 185, transform: nil)
cg.addPath(shape); cg.setFillColor(ink.cgColor); cg.fillPath()
cg.saveGState(); cg.addPath(shape); cg.clip()
// Scan lines, faint, every 8 px.
cg.setFillColor(plate.cgColor)
for y in stride(from: 100, to: 924, by: 8) { cg.fill(CGRect(x: 100, y: y, width: 824, height: 4)) }
cg.restoreGState()
cg.addPath(CGPath(roundedRect: box.insetBy(dx: 6, dy: 6), cornerWidth: 179, cornerHeight: 179, transform: nil))
cg.setStrokeColor(green.withAlphaComponent(0.28).cgColor); cg.setLineWidth(12); cg.strokePath()

// The bolt, on a pixel grid, centred; the pink shadow one cell down and right.
let cell: CGFloat = 42
let cols = bolt.map(\.count).max()!, rows = bolt.count
let ox = (CGFloat(size) - CGFloat(cols) * cell) / 2 - cell / 2
let oy = (CGFloat(size) - CGFloat(rows) * cell) / 2 - cell / 2
func draw(_ color: NSColor, dx: CGFloat, dy: CGFloat) {
    cg.setFillColor(color.cgColor)
    for (r, line) in bolt.enumerated() {
        for (c, ch) in line.enumerated() where ch == "#" {
            cg.fill(CGRect(x: ox + CGFloat(c) * cell + dx, y: oy + CGFloat(r) * cell + dy, width: cell, height: cell))
        }
    }
}
draw(pink, dx: cell, dy: cell)
draw(green, dx: 0, dy: 0)

NSGraphicsContext.restoreGraphicsState()

let out = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "AppIcon.png"
try! rep.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: out))
print("wrote \(out)")
