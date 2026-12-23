import AppKit
import CoreText
import ImagerKit
import SwiftUI

/// Sofa's colours and type for SwiftUI (the numbers are `SofaTheme`'s), and the app's own controls drawn in them.
extension Color {
    init(sofa hex: Int) {
        let c = SofaTheme.rgb(hex)
        self.init(.sRGB, red: c.red, green: c.green, blue: c.blue, opacity: 1)
    }

    static let ink = Color(sofa: SofaTheme.ink)
    static let slate = Color(sofa: SofaTheme.slate)
    static let slate2 = Color(sofa: SofaTheme.slate2)
    static let slate3 = Color(sofa: SofaTheme.slate3)
    static let paper = Color(sofa: SofaTheme.paper)
    static let soft = Color(sofa: SofaTheme.soft)
    static let mist = Color(sofa: SofaTheme.mist)
    static let amber = Color(sofa: SofaTheme.amber)
    static let amberHi = Color(sofa: SofaTheme.amberHi)
    static let amberInk = Color(sofa: SofaTheme.amberInk)
    static let sofaGreen = Color(sofa: SofaTheme.green)
    static let alert = Color(sofa: SofaTheme.alert)
    static let line = Color.paper.opacity(SofaTheme.lineOpacity)
    /// Round something to press or type in: `line` is for panels, and too faint to find a control by (1.7:1 on the room,
    /// where 3:1 is wanted). This is 3.3:1 or more on every colour the app puts it on.
    static let controlLine = Color.mist.opacity(SofaTheme.controlLineOpacity)
}

/// What Tab is on: a ring round it, a little way off, in the shape of the thing itself.
private struct FocusRing<S: InsettableShape>: ViewModifier {
    let shape: S
    let on: Bool

    func body(content: Content) -> some View {
        content.overlay(shape.inset(by: -4).strokeBorder(on ? Color.paper : .clear, lineWidth: 2).allowsHitTesting(false))
    }
}

extension View {
    func focusRing<S: InsettableShape>(_ shape: S, on: Bool) -> some View { modifier(FocusRing(shape: shape, on: on)) }
}

/// Buttons drawn whole by their label (a disk's row, a tick box, "Not shown"): the ring for the keyboard, and nothing else.
struct BareButtonStyle: ButtonStyle {
    var corner: CGFloat = 8

    func makeBody(configuration: Configuration) -> some View { Bare(corner: corner, configuration: configuration) }

    private struct Bare: View {
        let corner: CGFloat
        let configuration: Configuration
        @Environment(\.isFocused) private var focused

        var body: some View {
            configuration.label
                .opacity(configuration.isPressed ? 0.8 : 1)
                .focusRing(RoundedRectangle(cornerRadius: corner, style: .continuous), on: focused)
        }
    }
}

/// One of a row of choices. `strong`: filled with amber when chosen (what to write); otherwise a step below it, only
/// outlined in amber (what to write it for, or on).
struct ChoiceStyle: ButtonStyle {
    let on: Bool
    var strong = false

    func makeBody(configuration: Configuration) -> some View { Choice(on: on, strong: strong, configuration: configuration) }

    private struct Choice: View {
        let on: Bool
        let strong: Bool
        let configuration: Configuration
        @State private var hover = false
        @Environment(\.isFocused) private var focused
        @Environment(\.isEnabled) private var enabled

        var body: some View {
            configuration.label
                .font(SofaFonts.text(13, .semibold))
                .padding(.horizontal, strong ? 10 : 12)
                .padding(.vertical, strong ? 8 : 6)
                .foregroundStyle(on ? (strong ? Color.amberInk : Color.amber) : (hover && enabled ? Color.paper : Color.soft))
                .background(Capsule(style: .circular).fill(fill))
                .overlay(Capsule(style: .circular).strokeBorder(on ? (strong ? Color.clear : Color.amber) : Color.controlLine))
                .contentShape(Capsule(style: .circular))
                .onHover { hover = $0 }
                .focusRing(Capsule(style: .circular), on: focused)
        }

        private var fill: Color {
            if on { return strong ? .amber : .slate3 }
            return hover && enabled ? .slate3 : .slate2
        }
    }
}

/// A menu that looks like the rest: the pill is drawn here, and the menu itself lies over it unseen, so none of its stock
/// frame shows. The ring and the pointer's glow are the pill's; what it says and what's chosen are told to VoiceOver.
struct MenuPill<Label: View, Items: View>: View {
    let name: String
    let value: String
    @ViewBuilder let label: Label
    @ViewBuilder let items: Items
    @State private var hover = false
    @FocusState private var focused: Bool

    var body: some View {
        HStack(spacing: 10) {
            label
            Image(systemName: "chevron.up.chevron.down").font(.system(size: 11, weight: .bold)).foregroundStyle(Color.mist)
        }
        .padding(.leading, 16)
        .padding(.trailing, 14)
        .padding(.vertical, 9)
        .background(Capsule(style: .circular).fill(hover ? Color.slate3 : Color.slate2))
        .overlay(Capsule(style: .circular).strokeBorder(Color.controlLine))
        .accessibilityHidden(true)
        .overlay {
            Menu { items } label: { Color.clear }
                .menuStyle(.borderlessButton)
                .menuIndicator(.hidden)
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .opacity(0.02)
                .focused($focused)
                .accessibilityLabel(name)
                .accessibilityValue(value)
        }
        .onHover { hover = $0 }
        .focusRing(Capsule(style: .circular), on: focused)
        .fixedSize()
    }
}

/// Sofa's two typefaces, loaded from the app (or, in a build run straight from the source, from Sofa's own folder).
/// Without them the system's rounded face stands in.
enum SofaFonts {
    enum Weight: String { case regular = "", medium = "Medium", semibold = "SemiBold", bold = "Bold", extraBold = "ExtraBold" }

    /// PostScript names of each family's named weights, found when the files are registered.
    private static let names: [String: [String]] = {
        var found: [String: [String]] = [:]
        var folders: [URL] = []
        if let r = Bundle.main.resourceURL { folders.append(r.appendingPathComponent("Fonts")) }
        folders.append(URL(fileURLWithPath: #filePath).deletingLastPathComponent()
            .appendingPathComponent("../../../client/vendor/fonts").standardizedFileURL)
        for file in SofaTheme.fontFiles {
            guard let url = folders.map({ $0.appendingPathComponent(file) })
                .first(where: { FileManager.default.fileExists(atPath: $0.path) }) else { continue }
            CTFontManagerRegisterFontsForURL(url as CFURL, .process, nil)
            let all = (CTFontManagerCreateFontDescriptorsFromURL(url as CFURL) as? [CTFontDescriptor] ?? [])
                .compactMap { CTFontDescriptorCopyAttribute($0, kCTFontNameAttribute) as? String }
            found[file.hasPrefix("bricolage") ? SofaTheme.displayFamily : SofaTheme.textFamily] = all
        }
        return found
    }()

    private static func name(_ family: String, _ weight: Weight) -> String? {
        guard let all = names[family], !all.isEmpty else { return nil }
        if weight == .regular { return all.first { !$0.contains("_") } ?? all[0] }
        return all.first { $0.hasSuffix("_" + weight.rawValue) } ?? all.first { !$0.contains("_") }
    }

    static var loaded: Bool { names.count == SofaTheme.fontFiles.count }

    /// Headings and the name: Bricolage Grotesque.
    static func display(_ size: CGFloat, _ weight: Weight = .bold) -> Font {
        if let n = name(SofaTheme.displayFamily, weight) { return .custom(n, fixedSize: size) }
        return .system(size: size, weight: .bold, design: .rounded)
    }

    /// Everything else: Instrument Sans.
    static func text(_ size: CGFloat, _ weight: Weight = .regular) -> Font {
        if let n = name(SofaTheme.textFamily, weight) { return .custom(n, fixedSize: size) }
        return .system(size: size, weight: weight == .regular ? .regular : .semibold)
    }
}

/// Sofa's buttons: pills. Amber for the one thing to do, quiet for the rest, coral for erasing.
struct SofaButtonStyle: ButtonStyle {
    enum Kind { case primary, quiet, danger }
    var kind: Kind = .quiet
    @Environment(\.isEnabled) private var enabled

    func makeBody(configuration: Configuration) -> some View { Pill(kind: kind, enabled: enabled, configuration: configuration) }

    private struct Pill: View {
        let kind: Kind
        let enabled: Bool
        let configuration: Configuration
        @State private var hover = false
        @Environment(\.isFocused) private var focused
        @Environment(\.accessibilityReduceMotion) private var still

        var body: some View {
            configuration.label
                .font(SofaFonts.text(14, .semibold))
                .foregroundStyle(kind == .primary ? Color.amberInk : (kind == .danger ? Color.ink : Color.paper))
                .padding(.horizontal, 22)
                .padding(.vertical, 10)
                .background(Capsule(style: .circular).fill(fill))
                .overlay(Capsule(style: .circular).strokeBorder(kind == .quiet ? Color.controlLine : .clear))
                .brightness(kind == .danger && hover && enabled ? 0.06 : 0)
                .opacity(enabled ? 1 : 0.38)
                .scaleEffect(configuration.isPressed && !still ? 0.97 : 1)
                .animation(still ? nil : .easeOut(duration: 0.15), value: configuration.isPressed)
                .onHover { hover = $0 }
                .contentShape(Capsule(style: .circular))
                .focusRing(Capsule(style: .circular), on: focused)
        }

        private var fill: Color {
            switch kind {
            case .primary: return hover && enabled ? .amberHi : .amber
            case .danger: return .alert
            case .quiet: return Color.paper.opacity(hover && enabled ? 0.2 : 0.12)
            }
        }
    }
}

/// A panel: slate, a hairline, rounded as Sofa's cards are.
struct Panel<Content: View>: View {
    var ring: Color? = nil
    @ViewBuilder let content: Content

    var body: some View {
        content
            .background(RoundedRectangle(cornerRadius: 14, style: .continuous).fill(Color.slate))
            .overlay(RoundedRectangle(cornerRadius: 14, style: .continuous).strokeBorder(ring ?? .line, lineWidth: ring == nil ? 1 : 2))
    }
}

/// Sofa's progress bar: thin, amber on a pale track. `nil` slides back and forth, or stands still and pale over the
/// whole track where the Mac is set to reduce motion. VoiceOver reads it as a percentage, or "in progress".
struct SofaProgress: View {
    let fraction: Double?
    @State private var slide = false
    @Environment(\.accessibilityReduceMotion) private var still

    var body: some View {
        GeometryReader { g in
            ZStack(alignment: .leading) {
                Capsule(style: .circular).fill(Color.paper.opacity(0.16))
                if let f = fraction {
                    Capsule(style: .circular).fill(Color.amber).frame(width: max(8, g.size.width * min(1, max(0, f))))
                        .animation(still ? nil : .easeOut(duration: 0.25), value: f)
                } else if still {
                    Capsule(style: .circular).fill(Color.amber.opacity(0.5))
                } else {
                    Capsule(style: .circular).fill(Color.amber).frame(width: g.size.width * 0.3)
                        .offset(x: slide ? g.size.width * 0.7 : 0)
                        .onAppear { withAnimation(.easeInOut(duration: 1.1).repeatForever()) { slide = true } }
                }
            }
        }
        .frame(height: 8)
        .accessibilityElement()
        .accessibilityLabel("Progress")
        .accessibilityValue(Self.spoken(fraction))
        .accessibilityAddTraits(.updatesFrequently)
    }

    static func spoken(_ f: Double?) -> String { f.map { "\(Int(min(1, max(0, $0)) * 100))%" } ?? "in progress" }
}

/// A tick box in amber.
struct SofaCheck: View {
    @Binding var isOn: Bool
    let label: String

    var body: some View {
        Button { isOn.toggle() } label: {
            HStack(spacing: 10) {
                RoundedRectangle(cornerRadius: 6, style: .continuous)
                    .fill(isOn ? Color.amber : Color.slate2)
                    .overlay(RoundedRectangle(cornerRadius: 6, style: .continuous).strokeBorder(isOn ? .clear : Color.mist))
                    .overlay(Image(systemName: "checkmark").font(.system(size: 11, weight: .heavy))
                        .foregroundStyle(Color.amberInk).opacity(isOn ? 1 : 0))
                    .frame(width: 20, height: 20)
                Text(label).font(SofaFonts.text(14, .medium)).foregroundStyle(Color.paper)
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(BareButtonStyle())
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(label)
        .accessibilityValue(isOn ? "ticked" : "not ticked")
        .accessibilityAddTraits(.isButton)
        .accessibilityAction { isOn.toggle() }
    }
}

/// Sofa's pill: a dot and a word.
struct SofaPill: View {
    let text: String
    var color: Color = .sofaGreen

    var body: some View {
        HStack(spacing: 8) {
            Circle().fill(color).frame(width: 8, height: 8)
            Text(text).font(SofaFonts.text(13, .semibold)).foregroundStyle(color)
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 6)
        .background(Capsule(style: .circular).fill(color.opacity(0.14)))
    }
}

/// The room: ink, with the amber of the sofa glowing in one corner, as Sofa's pages glow with what's playing.
struct SofaBackdrop: View {
    var body: some View {
        ZStack {
            Color.ink
            RadialGradient(colors: [Color.amber.opacity(0.16), .clear], center: .topLeading, startRadius: 0, endRadius: 420)
            RadialGradient(colors: [Color.slate3.opacity(0.55), .clear], center: .bottomTrailing, startRadius: 0, endRadius: 520)
        }
        .ignoresSafeArea()
    }
}
