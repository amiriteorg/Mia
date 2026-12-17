import AppKit
import Presence

/// Read-only header inside the standard status menu. The native items
/// below it retain keyboard navigation and the full accessibility label.
@MainActor
final class MenuArt: NSView {
  static let size = NSSize(width: 286, height: 260)
  var orb = Orb(state: .resting, time: 0, level: 0)
  override var isFlipped: Bool { false }

  override func draw(_ dirtyRect: NSRect) {
    guard let c = NSGraphicsContext.current?.cgContext else { return }
    Self.render(orb, in: c)
  }

  static func render(_ orb: Orb, in c: CGContext) {
    c.saveGState()
    let card = NSRect(origin: .zero, size: size).insetBy(dx: 4, dy: 4)
    c.addPath(CGPath(roundedRect: card, cornerWidth: 16, cornerHeight: 16, transform: nil))
    c.clip()
    c.setFillColor(CGColor(srgbRed: 0.034, green: 0.027, blue: 0.071, alpha: 1))
    c.fill(card)
    orb.landscape(c, center: .init(x: size.width / 2, y: 156), radius: 68)
    let title: String
    if orb.unavailable {
      title = "Unavailable"
    } else {
      switch orb.state {
      case .resting: title = "Mia"
      case .here: title = "Listening"
      case .thinking: title = "Thinking"
      case .speaking: title = "Speaking"
      }
    }
    let font = NSFont.systemFont(ofSize: 30, weight: .medium)
    let serif = font.fontDescriptor.withDesign(.serif).flatMap { NSFont(descriptor: $0, size: 30) }
    let style = NSMutableParagraphStyle()
    style.alignment = .center
    title.draw(
      in: NSRect(x: 0, y: 31, width: size.width, height: 38),
      withAttributes: [
        .font: serif ?? font, .foregroundColor: NSColor.white, .paragraphStyle: style,
      ])
    let hint =
      orb.unavailable
      ? "Check the status below"
      : (orb.state == .here
        ? "Release to finish"
        : (orb.state == .resting ? "Hold ⌃ ⇧ Space to talk" : "Hold ⌃ ⇧ Space to interrupt"))
    hint.draw(
      in: NSRect(x: 0, y: 13, width: size.width, height: 19),
      withAttributes: [
        .font: NSFont.systemFont(ofSize: 13, weight: .medium),
        .foregroundColor: NSColor.white.withAlphaComponent(0.78), .paragraphStyle: style,
      ])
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
        Orb(state: state, time: 0.8, level: 0.65).image(dark: row == 1)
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
        let w = MenuArt.size.width
        let h = MenuArt.size.height
        let sheet = NSImage(size: .init(width: w * 2, height: h * 2))
        sheet.lockFocus()
        NSColor(white: 0.04, alpha: 1).setFill()
        NSRect(origin: .zero, size: sheet.size).fill()
        let c = NSGraphicsContext.current!.cgContext
        let time = 2 * Double.pi * Double(frame) / Double(frames)
        for (i, state) in Light.allCases.enumerated() {
          let voice =
            (0.53 + 0.38 * cos(13 * time) + 0.085 * sin(7 * time)) * (0.75 + 0.25 * cos(3 * time))
          let level = (state == .speaking || state == .here) ? voice : 0
          let orb = Orb(state: state, time: time * (state == .resting ? 1 : 2), level: level)
          c.saveGState()
          c.translateBy(x: Double(i % 2) * w, y: i < 2 ? h : 0)
          MenuArt.render(orb, in: c)
          c.restoreGState()
        }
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
