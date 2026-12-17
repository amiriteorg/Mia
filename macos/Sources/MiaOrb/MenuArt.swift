import AppKit
import Presence

/// The talk target exists only inside the native status menu. The
/// shortcut is independent, so closing the menu never ends a key hold.
@MainActor
final class MenuArt: NSView {
  static let size = NSSize(width: 308, height: 286)
  static let button = NSRect(x: 18, y: 17, width: 272, height: 43)
  var orb = Orb(state: .resting, time: 0, level: 0)
  var pointerHold = false
  var onPress: () -> Bool = { false }
  var onRelease: (Bool) -> Void = { _ in }
  private var pointerTimer: Timer?
  private var hover = false
  private var tracking: NSTrackingArea?
  override var isFlipped: Bool { false }

  override func updateTrackingAreas() {
    super.updateTrackingAreas()
    if let tracking { removeTrackingArea(tracking) }
    let area = NSTrackingArea(
      rect: Self.button, options: [.activeAlways, .mouseEnteredAndExited, .enabledDuringMouseDrag],
      owner: self)
    addTrackingArea(area)
    tracking = area
  }

  override func mouseEntered(with event: NSEvent) {
    hover = true
    needsDisplay = true
  }
  override func mouseExited(with event: NSEvent) {
    hover = false
    needsDisplay = true
    finishPointer(submit: false)
  }

  private func inside(_ p: NSPoint) -> Bool {
    Self.button.contains(convert(p, from: nil))
  }

  override func mouseDown(with event: NSEvent) {
    guard !orb.unavailable, pointerTimer == nil, inside(event.locationInWindow),
      NSEvent.pressedMouseButtons & 1 != 0, onPress()
    else { return }
    // Native menus track in a nested run loop. Fail closed if AppKit
    // consumes the release, or the pointer leaves the target.
    let timer = Timer(timeInterval: 1.0 / 60, repeats: true) { [weak self] _ in
      MainActor.assumeIsolated {
        guard let self else { return }
        guard let window = self.window, window.isVisible,
          self.inside(window.mouseLocationOutsideOfEventStream)
        else {
          self.finishPointer(submit: false)
          return
        }
        if NSEvent.pressedMouseButtons & 1 == 0 { self.finishPointer(submit: true) }
      }
    }
    pointerTimer = timer
    RunLoop.main.add(timer, forMode: .common)
  }

  override func mouseDragged(with event: NSEvent) {
    if !inside(event.locationInWindow) { finishPointer(submit: false) }
  }
  override func mouseUp(with event: NSEvent) {
    finishPointer(submit: inside(event.locationInWindow))
  }
  func finishPointer(submit: Bool) {
    guard let pointerTimer else { return }
    pointerTimer.invalidate()
    self.pointerTimer = nil
    onRelease(submit)
  }

  override func draw(_ dirtyRect: NSRect) {
    guard let c = NSGraphicsContext.current?.cgContext else { return }
    Self.render(orb, in: c, hover: hover, pointer: pointerHold)
  }

  static func render(_ orb: Orb, in c: CGContext, hover: Bool = false, pointer: Bool = false) {
    c.saveGState()
    defer { c.restoreGState() }
    let card = NSRect(origin: .zero, size: size).insetBy(dx: 4, dy: 4)
    c.addPath(CGPath(roundedRect: card, cornerWidth: 15, cornerHeight: 15, transform: nil))
    c.clip()
    orb.landscape(c, in: card)
    let pearl = NSColor(srgbRed: 1, green: 0.967, blue: 0.934, alpha: 1)
    func label(
      _ text: String, _ x: Double, _ y: Double, _ font: NSFont,
      _ color: NSColor, trailing: Bool = false
    ) {
      let attrs: [NSAttributedString.Key: Any] = [.font: font, .foregroundColor: color]
      let left = trailing ? x - text.size(withAttributes: attrs).width : x
      text.draw(at: .init(x: left, y: y - ceil(-font.descender)), withAttributes: attrs)
    }
    let title: String
    switch orb.state {
    case .resting: title = "Resting"
    case .here: title = "Listening"
    case .thinking: title = "Thinking"
    case .speaking: title = "Speaking"
    }
    let name =
      NSFont(name: "Baskerville-Italic", size: 35) ?? NSFont.systemFont(ofSize: 30, weight: .light)
    label("Mia", 21, 237, name, pearl)
    label(
      orb.sleeping
        ? (orb.unavailable ? "Offline" : "Sleeping") : (orb.unavailable ? "Unavailable" : title),
      285, 245, .systemFont(ofSize: 13),
      pearl.withAlphaComponent(0.90), trailing: true)
    guard !orb.unavailable else { return }
    let live = orb.state == .here
    let shape = CGPath(roundedRect: button, cornerWidth: 21.5, cornerHeight: 21.5, transform: nil)
    let color = live ? NSColor(srgbRed: 0.23, green: 0.10, blue: 0.15, alpha: 1) : pearl
    c.addPath(shape)
    c.setFillColor(pearl.withAlphaComponent(live ? 0.96 : (hover ? 0.20 : 0.095)).cgColor)
    c.fillPath()
    c.addPath(shape)
    c.setLineWidth(0.7)
    c.setStrokeColor(pearl.withAlphaComponent(hover ? 0.62 : 0.32).cgColor)
    c.strokePath()
    let action =
      live
      ? "Release to finish"
      : (orb.state == .resting
        ? (orb.sleeping ? "Hold to wake" : "Hold to talk") : "Hold to interrupt")
    label(action, 56, 34, .systemFont(ofSize: 13, weight: .medium), color)
    let timeLeft = max(0, Hold.limit - Int(orb.age))
    let hint =
      live
      ? (timeLeft <= 10 ? "\(timeLeft)s left" : (pointer ? "Drag out to cancel" : "⌃ ⇧ Space"))
      : "⌃ ⇧ Space"
    label(
      hint, 274, 34, .systemFont(ofSize: live ? 11 : 12, weight: .regular),
      color.withAlphaComponent(0.82), trailing: true)
    c.translateBy(x: 39, y: 38.5)
    c.setFillColor(color.cgColor)
    c.setStrokeColor(color.cgColor)
    if live || orb.state == .speaking {
      c.setLineCap(.round)
      c.setLineWidth(1.7)
      for i in -2...2 {
        let x = Double(i) * 3.2
        let h = 1.2 + (2.1 - abs(Double(i))) * (1.2 + 2.3 * orb.level)
        c.move(to: .init(x: x, y: -h))
        c.addLine(to: .init(x: x, y: h))
      }
      c.strokePath()
    } else {
      c.scaleBy(x: 0.83, y: 0.83)
      Orb(state: .here, time: 0, level: 0).symbol(c)
    }
  }
}

@MainActor
extension Orb {
  // Render the same horizon at native icon sizes without text or controls.
  static func iconset(_ directory: URL) throws {
    let light = Orb(state: .resting, time: 0, level: 0)
    for points in [16, 32, 128, 256, 512] {
      for scale in [1, 2] {
        let n = points * scale
        guard
          let c = CGContext(
            data: nil, width: n, height: n, bitsPerComponent: 8, bytesPerRow: 0,
            space: CGColorSpace(name: CGColorSpace.sRGB)!,
            bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)
        else { throw CocoaError(.fileWriteUnknown) }
        let factor = Double(n) / 320
        c.scaleBy(x: factor, y: factor)
        let bounds = CGRect(x: 30, y: 30, width: 260, height: 260)
        c.addPath(CGPath(roundedRect: bounds, cornerWidth: 58, cornerHeight: 58, transform: nil))
        c.clip()
        light.landscape(c, in: bounds)
        guard let image = c.makeImage(),
          let png = NSBitmapImageRep(cgImage: image).representation(using: .png, properties: [:])
        else { throw CocoaError(.fileWriteUnknown) }
        let suffix = scale == 1 ? "" : "@2x"
        try png.write(to: directory.appendingPathComponent("icon_\(points)x\(points)\(suffix).png"))
      }
    }
  }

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
    var previous: Orb?
    for frame in 0..<frames {
      try autoreleasepool {
        let sheet = NSImage(size: MenuArt.size)
        sheet.lockFocus()
        NSColor(white: 0.065, alpha: 1).setFill()
        NSRect(origin: .zero, size: sheet.size).fill()
        let c = NSGraphicsContext.current!.cgContext
        let seconds = (10 * Double(frame) / Double(frames) + 1).truncatingRemainder(dividingBy: 10)
        let index = Int(seconds / 2.5)
        let state = Light.allCases[index]
        let age = seconds - Double(index) * 2.5
        let phase = (seconds + max(0, seconds - 2.5)) * (4 * .pi / 17.5)
        let voice =
          (0.53 + 0.37 * cos(13 * seconds) + 0.085 * sin(7 * seconds))
          * (0.75 + 0.25 * cos(3 * seconds))
        let level = (state == .speaking || state == .here) ? voice : 0
        let origin = previous?.state == state ? previous?.origin : previous?.sunlight
        let orb = Orb(
          state: state, time: phase, level: level,
          swell: 1.8 * exp(-age * 7) * sin(age * 14), origin: origin, age: age)
        previous = orb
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
