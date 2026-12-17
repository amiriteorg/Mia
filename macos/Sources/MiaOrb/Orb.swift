import AppKit
import Presence

struct Orb {
  var state: Light
  var time: Double
  var level: Double
  var swell = 0.0
  var unavailable = false
  var origin: Light?
  var age = 1.0

  private func ink(_ rgb: Int, _ alpha: Double = 1) -> CGColor {
    CGColor(
      srgbRed: Double(rgb >> 16) / 255, green: Double((rgb >> 8) & 255) / 255,
      blue: Double(rgb & 255) / 255, alpha: alpha)
  }

  private func oval(_ x: Double, _ y: Double, _ rx: Double, _ ry: Double) -> CGRect {
    CGRect(x: x - rx, y: y - ry, width: 2 * rx, height: 2 * ry)
  }

  private func arc(_ c: CGContext, _ x: Double, _ y: Double, _ span: Double, _ lift: Double) {
    c.move(to: .init(x: x - span, y: y))
    c.addQuadCurve(to: .init(x: x + span, y: y), control: .init(x: x, y: y + 2 * lift))
    c.strokePath()
  }

  // At status-item size cut the resting face out of one solid shape.
  // Active marks are immediate, independent of the larger character's pose.
  private func symbol(_ c: CGContext) {
    c.setLineCap(.round)
    c.setLineWidth(1.8)
    if unavailable {
      c.strokeEllipse(in: oval(0, 0, 7.7, 7.7))
      c.move(to: .init(x: -8, y: 8))
      c.addLine(to: .init(x: 8, y: -8))
      c.strokePath()
      return
    }
    switch state {
    case .resting:
      c.translateBy(x: 0, y: -2)
      c.scaleBy(x: 1, y: 1 + sin(time) * 0.033)
      c.fillEllipse(in: oval(0, 0, 9.5, 7.3))
      for sign in [-1.0, 1.0] {
        c.saveGState()
        c.translateBy(x: sign * 2.7, y: 8.65)
        c.rotate(by: sign * 0.56)
        c.fillEllipse(in: oval(0, 0, 3.4, 1.65))
        c.restoreGState()
      }
      c.setBlendMode(.clear)
      for sign in [-1.0, 1.0] { c.fillEllipse(in: oval(sign * 4.2, 0.7, 1.12, 1.47)) }
      c.setLineWidth(1.55)
      arc(c, 0, -0.9, 2.1, -1.65)
    case .here:
      c.addPath(
        CGPath(
          roundedRect: CGRect(x: -3.4, y: -2, width: 6.8, height: 11.6), cornerWidth: 3.4,
          cornerHeight: 3.4, transform: nil))
      c.fillPath()
      c.move(to: .init(x: -6.5, y: 1.4 + level * 1.6))
      c.addArc(
        center: .init(x: 0, y: 1.4), radius: 6.5, startAngle: .pi, endAngle: 0, clockwise: false)
      c.addLine(to: .init(x: 6.5, y: 1.4 + level * 1.6))
      c.move(to: .init(x: 0, y: -5))
      c.addLine(to: .init(x: 0, y: -9))
      c.strokePath()
    case .thinking:
      for i in -1...1 {
        let f = Double(i)
        let y = 1.9 * pow(max(0, sin(3 * time - f * 1.3)), 3)
        c.fillEllipse(in: oval(6.6 * f, y, 2.15, 2.15))
      }
    case .speaking:
      c.setLineWidth(2.35)
      for i in -2...2 {
        let h = [5.0, 3.0, 1.0][abs(i)] + level * (2.4 + 1.35 * cos(4 * time + Double(i)))
        let x = Double(i) * 4
        c.move(to: .init(x: x, y: -h))
        c.addLine(to: .init(x: x, y: h))
      }
      c.strokePath()
    }
  }

  func image(proofOnDark: Bool? = nil) -> NSImage {
    let image = NSImage(size: .init(width: 22, height: 22), flipped: false) { _ in
      guard let c = NSGraphicsContext.current?.cgContext else { return false }
      c.saveGState()
      c.translateBy(x: 11, y: 11)
      let tint = proofOnDark == true ? NSColor.white.cgColor : NSColor.black.cgColor
      c.setStrokeColor(tint)
      c.setFillColor(tint)
      symbol(c)
      c.restoreGState()
      return true
    }
    image.isTemplate = proofOnDark == nil
    return image
  }

  private func wash(_ c: CGContext, _ colors: [CGColor], at center: CGPoint, radius: Double) {
    let gradient = CGGradient(
      colorsSpace: CGColorSpace(name: CGColorSpace.sRGB)!,
      colors: colors as CFArray, locations: nil)!
    c.drawRadialGradient(
      gradient, startCenter: center, startRadius: 0,
      endCenter: center, endRadius: radius, options: [.drawsAfterEndLocation])
  }

  private func sprout(_ c: CGContext, angle: Double) {
    c.saveGState()
    c.translateBy(x: 0, y: 61)
    c.rotate(by: angle)
    for right in [true, false] {
      c.saveGState()
      if !right {
        c.scaleBy(x: -0.81, y: 0.81)
        c.rotate(by: -0.25)
      }
      c.move(to: .zero)
      c.addCurve(
        to: .init(x: 34, y: 30), control1: .init(x: -2, y: 19), control2: .init(x: 14, y: 35))
      c.addCurve(to: .zero, control1: .init(x: 36, y: 9), control2: .init(x: 20, y: -3))
      c.clip()
      wash(c, [ink(0xB6D964), ink(0x7DB854), ink(0x45854A)], at: .init(x: 29, y: 31), radius: 41)
      c.setStrokeColor(ink(0x386634, 0.25))
      c.setLineWidth(1.6)
      c.move(to: .zero)
      c.addQuadCurve(to: .init(x: 23, y: 22), control: .init(x: 11, y: 15))
      c.strokePath()
      c.restoreGState()
    }
    c.restoreGState()
  }

  private func apricot(_ c: CGContext) {
    c.saveGState()
    c.move(to: .init(x: 0, y: 63))
    c.addCurve(
      to: .init(x: 78, y: -9), control1: .init(x: 45, y: 63), control2: .init(x: 78, y: 31))
    c.addCurve(
      to: .init(x: 0, y: -64), control1: .init(x: 78, y: -49), control2: .init(x: 47, y: -64))
    c.addCurve(
      to: .init(x: -78, y: -9), control1: .init(x: -47, y: -64), control2: .init(x: -78, y: -49)
    )
    c.addCurve(
      to: .init(x: 0, y: 63), control1: .init(x: -78, y: 31), control2: .init(x: -45, y: 63))
    c.clip()
    wash(
      c, [ink(0xFFF2A5), ink(0xFFDA74), ink(0xFFAE50), ink(0xFA8048)], at: .init(x: -19, y: 35),
      radius: 119)
    wash(c, [ink(0xFF934D, 0.65), ink(0xFFB151, 0)], at: .init(x: 0, y: 64), radius: 17)
    c.restoreGState()
  }

  private func face(_ c: CGContext, listen: Double, think: Double, talk: Double) {
    c.saveGState()
    c.translateBy(x: 12 * think, y: 3 + 10 * think + 3 * listen)
    let cocoa = ink(0x512A1E)
    c.setStrokeColor(cocoa)
    c.setLineWidth(4.3)
    let blink = pow(max(0, cos(time - 3.9)), 160)
    let open = max(0, listen + think + talk * 0.85) * (1 - blink)
    for sign in [-1.0, 1.0] {
      c.saveGState()
      c.translateBy(x: sign * 38, y: -11)
      c.scaleBy(x: 1, y: 0.63)
      wash(c, [ink(0xFF6D63, 0.92), ink(0xFF7163, 0.65), ink(0xFF7968, 0)], at: .zero, radius: 16)
      c.restoreGState()
      let x = sign * 26
      if open > 0.35 {
        c.setFillColor(cocoa)
        c.fillEllipse(in: oval(x, 3, 5.2, 7 * open))
        c.setFillColor(ink(0xFFF5DD, open))
        c.fillEllipse(in: oval(x - 1.45, 3 + 2.5 * open, 1.38, 1.38 * open))
      } else {
        arc(c, x, 2, 6.4, 4.1 * (1 - open))
      }
    }
    let smile = 8.6 - 4.5 * think + 3 * talk
    let drop = 4.8 - 3.6 * think
    c.saveGState()
    c.translateBy(x: 0, y: -5)
    arc(c, 0, 0, smile, -drop)
    if talk > 0 {
      let depth = drop + talk * (6 + 12 * level)
      c.move(to: .init(x: -smile, y: 0))
      c.addQuadCurve(to: .init(x: smile, y: 0), control: .init(x: 0, y: -drop * 2))
      c.addCurve(
        to: .init(x: -smile, y: 0), control1: .init(x: smile, y: -depth * 4 / 3),
        control2: .init(x: -smile, y: -depth * 4 / 3))
      c.clip()
      c.setFillColor(cocoa)
      c.fill(CGRect(x: -16, y: -26, width: 32, height: 27))
      c.setFillColor(ink(0xFF8279))
      c.fillEllipse(in: oval(0, -depth, smile * 0.76, 6 * talk))
    }
    c.restoreGState()
    c.restoreGState()
  }

  func landscape(_ c: CGContext, center: CGPoint, radius: Double) {
    c.saveGState()
    defer { c.restoreGState() }
    c.translateBy(x: center.x, y: center.y - 12)
    c.setLineCap(.round)
    if unavailable {
      c.translateBy(x: 0, y: 12)
      c.scaleBy(x: 3, y: 3)
      c.setStrokeColor(ink(0x745546, 0.6))
      symbol(c)
      return
    }
    let u = origin == nil ? 1 : min(1, max(0, age / 0.38))
    let blend = u * u * (3 - 2 * u)
    func weight(_ target: Light) -> Double {
      (origin == target ? 1 - blend : 0) + (state == target ? blend : 0)
    }
    let listen = weight(.here)
    let think = weight(.thinking)
    let talk = weight(.speaking)
    let breath = sin(time)
    let lift = 2.3 * breath + listen * (3 + 3 * level) + 4 * level * talk
    c.saveGState()
    c.translateBy(x: 0, y: -69)
    c.scaleBy(x: 1, y: 0.14)
    wash(
      c, [ink(0xCE7536, 0.33), ink(0xDF904B, 0.22), ink(0xE89542, 0)], at: .zero, radius: 68 - lift)
    c.restoreGState()
    c.translateBy(x: 0, y: lift)
    c.rotate(by: -0.15 * listen + 0.11 * think + 0.02 * sin(time * 2))
    let stretch = 0.014 * breath + 0.022 * swell + 0.025 * level
    c.scaleBy(x: (1 - stretch * 0.52) * radius / 84, y: (1 + stretch) * radius / 84)
    sprout(c, angle: 0.09 * sin(time - 0.54) + 0.13 * swell - 0.13 * think)
    apricot(c)
    face(c, listen: listen, think: think, talk: talk)
    if think > 0 {
      for i in 0...2 {
        let f = Double(i)
        let rise = max(0, sin(3 * time - (f - 1) * 1.3))
        c.setFillColor(ink(0x996547, think * (0.65 + 0.35 * rise)))
        c.fillEllipse(in: oval(61 + f * 13, 52 + f * 3 + 3 * rise, 3.5, 3.5))
      }
    }
  }
}
