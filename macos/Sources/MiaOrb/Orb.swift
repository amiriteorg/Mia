import AppKit
import Presence

@MainActor
enum Orb {
  static func image(_ state: Light, phase: Double, dark: Bool, unavailable: Bool) -> NSImage {
    let size = NSSize(width: 22, height: 22)
    let ink =
      dark
      ? NSColor(srgbRed: 1, green: 0.86, blue: 0.75, alpha: 1)
      : NSColor(srgbRed: 0.26, green: 0.15, blue: 0.10, alpha: 1)
    let pearl = dark ? NSColor.white : .black
    let image = NSImage(size: size, flipped: false) { _ in
      let breath = sin(phase)
      let radius = (state == .resting ? 6.7 : 8.5) + 0.6 * breath
      let center = NSPoint(x: 11, y: 11)
      func dot(_ x: Double, _ y: Double, _ r: Double, _ color: NSColor) {
        color.setFill()
        NSBezierPath(ovalIn: NSRect(x: x - r, y: y - r, width: r * 2, height: r * 2)).fill()
      }
      if unavailable {
        dot(11, 11, 5, ink.withAlphaComponent(0.35))
        ink.setStroke()
        let slash = NSBezierPath()
        slash.move(to: NSPoint(x: 4, y: 4))
        slash.line(to: NSPoint(x: 18, y: 18))
        slash.lineWidth = 1.8
        slash.stroke()
        return true
      }
      let strength = state == .here ? 0.95 : 0.48
      NSGradient(colors: [
        pearl.withAlphaComponent(strength), ink.withAlphaComponent(0.38),
        ink.withAlphaComponent(0),
      ])?.draw(
        fromCenter: center, radius: 0, toCenter: center, radius: radius + 2, options: [])
      // Nested folds become a small light mesh at menu-bar scale.
      for layer in 0..<12 {
        let t = Double(layer) / 11
        let path = NSBezierPath()
        for step in 0...64 {
          let a = Double(step) * .pi / 32
          let fold = sin(3 * a + 3 * t + breath * 0.7)
          let spread = state == .speaking ? 0.14 : 0.032
          let r = radius * (1 - t * 0.34 + spread * fold)
          let x = r * cos(a)
          let y = r * sin(a) * (1 - 0.19 * t) + 0.8 * t * cos(2 * a + breath)
          let point = NSPoint(x: 11 + x, y: 11 + y)
          if step == 0 { path.move(to: point) } else { path.line(to: point) }
        }
        ink.withAlphaComponent(0.15 + 0.25 * t).setStroke()
        path.lineWidth = 0.7
        path.stroke()
      }
      switch state {
      case .thinking:
        for i in -1...1 { dot(11 + Double(i) * 4, 11, 1.35, pearl) }
      case .speaking:
        for i in -1...1 {
          let h = i == 0 ? 5.0 : 2.6 + breath
          pearl.setFill()
          NSBezierPath(
            roundedRect: NSRect(x: 10 + Double(i) * 3.5, y: 11 - h, width: 2, height: 2 * h),
            xRadius: 1, yRadius: 1
          ).fill()
        }
      case .here: dot(11, 11, 4.7, pearl)
      case .resting: dot(11, 11, 1.6, ink)
      }
      return true
    }
    return image
  }

  // Render only our imagery, never the owner's desktop or menu titles.
  static func proof(_ url: URL) throws {
    let sheet = NSImage(size: .init(width: 360, height: 144))
    sheet.lockFocus()
    for row in 0...1 {
      (row == 0 ? NSColor(white: 0.94, alpha: 1) : NSColor(white: 0.07, alpha: 1)).setFill()
      NSRect(x: 0, y: row * 72, width: 360, height: 72).fill()
      for (index, state) in Light.allCases.enumerated() {
        image(state, phase: 0, dark: row == 1, unavailable: false)
          .draw(in: .init(x: index * 90 + 34, y: row * 72 + 25, width: 22, height: 22))
      }
    }
    sheet.unlockFocus()
    guard let tiff = sheet.tiffRepresentation,
      let png = NSBitmapImageRep(data: tiff)?.representation(using: .png, properties: [:])
    else { throw CocoaError(.fileWriteUnknown) }
    try png.write(to: url)
  }
}
