import AppKit
import Presence

/// Shared drawing coordinates run from -1 to 1 across the glass.
struct Orb {
  var state: Light
  var time: Double
  var level: Double
  var swell = 0.0
  var unavailable = false

  private var palette: [Int] {
    if unavailable { return [0x788297, 0x44495C, 0x505568, 0x9FA8BF] }
    switch state {
    case .resting: return [0x00F2FF, 0x0C38FF, 0x7900FF, 0xFF397E]
    case .here: return [0x42FF96, 0x00E8B1, 0x123CFF, 0x00F8FF]
    case .thinking: return [0x47A3FF, 0x3E00FF, 0xA500FF, 0xFF5FD6]
    case .speaking: return [0xFFA536, 0xFF1E47, 0xFC0083, 0x7821FF]
    }
  }

  private func color(_ rgb: Int, _ alpha: Double = 1) -> CGColor {
    CGColor(
      srgbRed: Double(rgb >> 16) / 255, green: Double((rgb >> 8) & 255) / 255,
      blue: Double(rgb & 255) / 255, alpha: alpha)
  }

  private func gradient(_ colors: [CGColor]) -> CGGradient {
    CGGradient(
      colorsSpace: CGColorSpace(name: CGColorSpace.sRGB)!, colors: colors as CFArray, locations: nil
    )!
  }

  private func glow(_ c: CGContext, at point: CGPoint, radius: Double, tint: Int, alpha: Double) {
    let light = gradient([color(tint, alpha), color(tint, alpha * 0.48), color(tint, 0)])
    c.drawRadialGradient(
      light, startCenter: point, startRadius: 0, endCenter: point,
      endRadius: radius, options: [])
  }

  private func disc(_ r: Double) -> CGRect {
    CGRect(x: -r, y: -r, width: r * 2, height: r * 2)
  }

  private func paint(_ c: CGContext, compact: Bool, dark: Bool) {
    let p = palette
    let beat = 0.5 + 0.5 * sin(time)
    let scale = 0.955 + 0.044 * beat + 0.05 * swell + 0.045 * level
    c.scaleBy(x: scale, y: scale)
    if !compact {
      glow(c, at: .zero, radius: 1.65, tint: p[1], alpha: 0.38)
      glow(c, at: CGPoint(x: -0.42, y: 0.21), radius: 1.05, tint: p[0], alpha: 0.27)
      glow(c, at: CGPoint(x: 0.48, y: -0.23), radius: 1.08, tint: p[3], alpha: 0.29)
    }
    c.saveGState()
    c.addEllipse(in: disc(1))
    c.clip()
    c.setFillColor(color(0x080520))
    c.fill(disc(1))
    let drift = time
    for i in 0..<4 {
      let a = 2.64 + Double(i) * .pi / 2 + sin(drift + Double(i)) * 0.48
      glow(
        c, at: CGPoint(x: cos(a) * 0.84, y: sin(a) * 0.84),
        radius: 1.02 + 0.1 * beat, tint: p[i], alpha: 1)
    }
    // A broad refracted edge catches light beneath the finer filaments.
    for i in 0..<3 {
      let a = Double(i) * 2.09
      let wave = 0.23 * cos(drift + a)
      c.saveGState()
      c.rotate(by: a + 0.3 * sin(drift + a))
      c.move(to: CGPoint(x: -1.1, y: -0.36))
      c.addCurve(
        to: CGPoint(x: 1.04, y: 0.04),
        control1: CGPoint(x: -0.36, y: 1.47 + wave),
        control2: CGPoint(x: 0.79 + wave, y: -0.64))
      c.addLine(to: CGPoint(x: 1.1, y: 1))
      c.addLine(to: CGPoint(x: -1.1, y: 1))
      c.closePath()
      c.clip()
      c.setBlendMode(.screen)
      glow(c, at: CGPoint(x: -0.15, y: 0.06), radius: 0.9, tint: p[i], alpha: 0.92)
      glow(c, at: CGPoint(x: 0.54, y: 0.03), radius: 0.48, tint: p[i + 1], alpha: 0.78)
      c.restoreGState()
    }
    c.setBlendMode(.screen)
    // Two crossing fans. Each filament shares its endpoints with its neighbours
    // but turns at a different depth, concentrating light along the folds.
    for band in 0...1 {
      let t = drift + Double(band) * 2.35
      let rise = sin(t) * 0.42 + level * 0.24
      c.saveGState()
      c.rotate(by: (band == 0 ? 0.26 : 3.96) + 0.34 * sin(t))
      let count = compact ? 10 : 84
      for i in 0...count {
        let u = Double(i) / Double(count)
        let f = u * u
        let path = CGMutablePath()
        path.move(to: CGPoint(x: -1.12, y: -0.42 + f * 0.77))
        path.addCurve(
          to: CGPoint(x: 1.13, y: 0.58 - f * 1.1),
          control1: CGPoint(x: -0.62 + 0.42 * f, y: 1.19 + rise - f * 1.94),
          control2: CGPoint(x: 0.47 + 0.25 * u, y: -1.36 + rise + f * 1.92))
        let hot = pow(1 - u, 6)
        let rgb = i == 0 ? 0xFFFFFF : (band == 0 ? p[0] : p[3])
        let density = compact ? 0.19 : (i % 6 == 0 ? 0.27 : 0.11)
        c.setStrokeColor(color(rgb, density + hot * 0.22))
        c.setLineWidth(compact ? 0.115 : (i == 0 ? 0.016 : 0.009))
        c.addPath(path)
        c.strokePath()
      }
      c.restoreGState()
    }
    let rim = gradient([
      color(0xFFFFFF, 0), color(p[2], 0.08), color(p[0], 0.22), color(0xFFFFFF, 0.82),
    ])
    c.drawRadialGradient(
      rim, startCenter: .zero, startRadius: 0.81, endCenter: .zero,
      endRadius: 1, options: [])
    if !compact {
      // Fine, asymmetric reflections in the curved surface.
      for i in 0...2 {
        let a = Double(i) * 2.1 + 0.6 + 0.4 * cos(drift)
        c.setStrokeColor(color(0xFFFFFF, 0.8))
        c.setLineWidth(0.013)
        c.addArc(center: .zero, radius: 0.956, startAngle: a, endAngle: a + 0.69, clockwise: false)
        c.strokePath()
        glow(
          c, at: CGPoint(x: cos(a) * 0.95, y: sin(a) * 0.95), radius: 0.19, tint: 0xFFFFFF,
          alpha: 0.68)
      }
    }
    c.restoreGState()
    if compact {
      c.setStrokeColor(color(0x110B33, dark ? 0.14 : 0.72))
      c.setLineWidth(0.075)
      c.strokeEllipse(in: disc(1))
    }
    if unavailable || state != .resting {
      glow(c, at: .zero, radius: 0.82, tint: 0x090521, alpha: 0.93)
    }
    c.setLineCap(.round)
    c.setStrokeColor(color(0xFFFFFF))
    c.setFillColor(color(0xFFFFFF))
    if unavailable {
      c.setLineWidth(0.22)
      c.move(to: CGPoint(x: -0.67, y: -0.67))
      c.addLine(to: CGPoint(x: 0.67, y: 0.67))
      c.strokePath()
      return
    }
    switch state {
    case .resting: break
    case .here:
      c.setLineWidth(compact ? 0.1 : 0.025)
      c.strokeEllipse(in: disc(0.53 + 0.16 * level + 0.04 * beat))
      if !compact {
        glow(c, at: .zero, radius: 0.56, tint: 0x02FFDC, alpha: 0.85)
      }
      c.fillEllipse(in: disc((compact ? 0.25 : 0.14) + level * 0.10))
    case .thinking:
      for i in 0...2 {
        let a = .pi / 2 + Double(i) * 2 * .pi / 3 - time * 1.5
        let r = 0.39 + 0.055 * sin(2 * time)
        let point = CGPoint(x: r * cos(a), y: r * sin(a))
        if !compact {
          glow(c, at: point, radius: 0.27, tint: p[3], alpha: 0.92)
          for j in 0..<26 {
            let taper = 1 - Double(j) / 26
            c.setStrokeColor(color(0xFFFFFF, 0.85 * taper))
            c.setLineWidth(0.057 * taper)
            let start = a + 0.061 * Double(j)
            c.addArc(
              center: .zero, radius: r, startAngle: start, endAngle: start + 0.062, clockwise: false
            )
            c.strokePath()
          }
        }
        c.fillEllipse(in: disc(compact ? 0.167 : 0.07).offsetBy(dx: point.x, dy: point.y))
      }
    case .speaking:
      c.setLineWidth(compact ? 0.19 : 0.061)
      let n = compact ? 2 : 5
      for i in -n...n {
        let f = Double(i) / Double(n)
        let h = (1 - 0.75 * abs(f)) * (0.225 + 0.48 * level * (0.72 + 0.28 * cos(4 * time + f * 9)))
        c.move(to: CGPoint(x: f * 0.58, y: -h))
        c.addLine(to: CGPoint(x: f * 0.58, y: h))
        c.strokePath()
      }
    }
  }

  func image(dark: Bool) -> NSImage {
    let image = NSImage(size: NSSize(width: 22, height: 22), flipped: false) { _ in
      guard let c = NSGraphicsContext.current?.cgContext else { return false }
      c.saveGState()
      c.translateBy(x: 11, y: 11)
      c.scaleBy(x: 9.55, y: 9.55)
      paint(c, compact: true, dark: dark)
      c.restoreGState()
      return true
    }
    image.isTemplate = false
    return image
  }

  func landscape(_ c: CGContext, center: CGPoint, radius: Double) {
    c.saveGState()
    c.translateBy(x: center.x, y: center.y)
    c.scaleBy(x: radius, y: radius)
    let p = palette
    glow(c, at: .zero, radius: 2.45, tint: p[2], alpha: 0.225)
    for i in 1...96 {
      let a = Double(i) * 2.39996
      let d = 1.1 + Double((i * 47) % 97) / 77
      let r = i % 11 == 0 ? 0.014 : 0.007
      c.setFillColor(color(0xEEEFFF, 0.18 + 0.08 * Double(i % 6)))
      c.fillEllipse(in: disc(r).offsetBy(dx: cos(a) * d * 1.1, dy: sin(a) * d))
    }
    paint(c, compact: false, dark: true)
    c.restoreGState()
  }
}
