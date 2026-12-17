import AppKit
import Presence

/// Read-only header inside the standard status menu. The native items
/// below it retain keyboard navigation. The header exposes its state to VoiceOver.
@MainActor
final class MenuArt: NSView {
  static let size = NSSize(width: 308, height: 286)
  var orb = Orb(state: .resting, time: 0, level: 0)
  override var isFlipped: Bool { false }

  override func draw(_ dirtyRect: NSRect) {
    guard let c = NSGraphicsContext.current?.cgContext else { return }
    Self.render(orb, in: c)
  }

  static func render(_ orb: Orb, in c: CGContext) {
    c.saveGState()
    let card = NSRect(origin: .zero, size: size).insetBy(dx: 4, dy: 4)
    c.addPath(CGPath(roundedRect: card, cornerWidth: 13, cornerHeight: 13, transform: nil))
    c.clip()
    c.setFillColor(CGColor(srgbRed: 1, green: 0.969, blue: 0.897, alpha: 1))
    c.fill(card)
    orb.landscape(c, center: .init(x: size.width / 2, y: 143), radius: 84)

    func label(
      _ text: String, y: Double, size: Double, weight: NSFont.Weight,
      alpha: Double, trailing: Bool = false
    ) {
      let system = NSFont.systemFont(ofSize: size, weight: weight)
      let font =
        system.fontDescriptor.withDesign(.rounded).flatMap { NSFont(descriptor: $0, size: size) }
        ?? system
      let attrs: [NSAttributedString.Key: Any] = [
        .font: font,
        .foregroundColor: NSColor(srgbRed: 0.263, green: 0.161, blue: 0.118, alpha: alpha),
      ]
      let x = trailing ? Self.size.width - 22 - text.size(withAttributes: attrs).width : 22
      text.draw(at: .init(x: x, y: y - ceil(-font.descender)), withAttributes: attrs)
    }
    let title: String
    switch orb.state {
    case .resting: title = "Resting"
    case .here: title = "Listening"
    case .thinking: title = "Thinking"
    case .speaking: title = "Speaking"
    }
    label("Mia", y: 249, size: 19, weight: .bold, alpha: 0.96)
    label(
      orb.unavailable ? "Unavailable" : title, y: 249, size: 13, weight: .regular, alpha: 0.73,
      trailing: true)
    if !orb.unavailable {
      let action =
        orb.state == .here
        ? "Release to finish" : (orb.state == .resting ? "Hold to talk" : "Hold to interrupt")
      label(action, y: 24, size: 13, weight: .regular, alpha: 0.76)
      label("⌃ ⇧ Space", y: 24, size: 13, weight: .medium, alpha: 0.95, trailing: true)
    }
    c.restoreGState()
  }
}

@MainActor
extension Orb {
  static func proof(_ url: URL) throws {
    let sheet = NSImage(size: .init(width: 360, height: 144))
    sheet.lockFocus()
    for row in 0...1 {
      (row == 0 ? NSColor(white: 0.94, alpha: 1) : NSColor(white: 0.07, alpha: 1)).setFill()
      NSRect(x: 0, y: row * 72, width: 360, height: 72).fill()
      for (index, state) in Light.allCases.enumerated() {
        Orb(state: state, time: 0.8, level: 0.65).image(proofOnDark: row == 1)
          .draw(in: .init(x: index * 90 + 34, y: row * 72 + 25, width: 22, height: 22))
      }
    }
    sheet.unlockFocus()
    try save(sheet, to: url)
  }

  // Reproducible motion study. Levels are synthetic, no audio devices opened.
  static func study(_ folder: URL, frames: Int) throws {
    for frame in 0..<frames {
      try autoreleasepool {
        let sheet = NSImage(size: MenuArt.size)
        sheet.lockFocus()
        NSColor(srgbRed: 0.97, green: 0.935, blue: 0.87, alpha: 1).setFill()
        NSRect(origin: .zero, size: sheet.size).fill()
        let c = NSGraphicsContext.current!.cgContext
        let seconds = (10 * Double(frame) / Double(frames) + 1).truncatingRemainder(dividingBy: 10)
        let index = Int(seconds / 2.5)
        let state = Light.allCases[index]
        let origin = Light.allCases[(index + 3) % 4]
        let age = seconds - Double(index) * 2.5
        let phase = (seconds + max(0, seconds - 2.5)) * (4 * .pi / 17.5)
        let voice =
          (0.53 + 0.37 * cos(13 * seconds) + 0.085 * sin(7 * seconds))
          * (0.75 + 0.25 * cos(3 * seconds))
        let level = (state == .speaking || state == .here) ? voice : 0
        let orb = Orb(
          state: state, time: phase, level: level,
          swell: 1.8 * exp(-age * 7) * sin(age * 14), origin: origin, age: age)
        MenuArt.render(orb, in: c)
        sheet.unlockFocus()
        try save(sheet, to: folder.appendingPathComponent(String(format: "frame%04d.png", frame)))
      }
    }
  }

  static func save(_ sheet: NSImage, to url: URL) throws {
    guard let tiff = sheet.tiffRepresentation,
      let png = NSBitmapImageRep(data: tiff)?.representation(using: .png, properties: [:])
    else { throw CocoaError(.fileWriteUnknown) }
    try png.write(to: url)
  }
}
