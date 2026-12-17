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

  // Only the artwork interpolates. The menu title and compact symbol
  // always use the current state, including on the very first frame.
  private func strand(_ depth: Double, segments: Int, animate: Bool = false) -> CGPath {
    let path = CGMutablePath()
    var points = contour(state, depth, segments)
    if animate, let origin, origin != state, age < 0.44 {
      let start = contour(origin, depth, segments)
      let x = max(0, age / 0.44)
      let mix = x * x * (3 - 2 * x)
      for i in points.indices {
        points[i].x = start[i].x + mix * (points[i].x - start[i].x)
        points[i].y = start[i].y + mix * (points[i].y - start[i].y)
      }
    }
    path.addLines(between: points)
    return path
  }

  // Close folds collect more light. Each strand is sampled in the same
  // order so a closed loop can unroll into an open wave without a seam.
  private func contour(_ state: Light, _ depth: Double, _ segments: Int) -> [CGPoint] {
    var points = [CGPoint]()
    points.reserveCapacity(segments + 1)
    let t = time
    let d = depth
    let twist = sin(t) * 0.37
    let tilt = (state == .thinking ? 0.36 : 0.55) + twist * 0.42
    let ca = cos(tilt)
    let sa = sin(tilt)
    for i in 0...segments {
      let u = Double(i) / Double(segments)
      let a = 2 * Double.pi * u
      var x: Double
      var y: Double
      switch state {
      case .resting:
        let b = a + d * 0.42
        let r = 0.73 + 0.08 * sin(3 * b + t) + 0.036 * cos(2 * a - t)
        x = (r + 0.24 * d) * cos(b)
        y = (r - 0.24 * d) * sin(b) + 0.14 * sin(2 * b + d + twist)
      case .here:
        let wave = 0.045 * sin(3 * a + t + d) + 0.03 * cos(2 * a - t)
        let r = 0.69 + 0.14 * d + 0.11 * level + wave * (1 + level)
        x = r * cos(a) + 0.09 * d * sin(t)
        y = r * sin(a) + 0.085 * d * cos(t)
      case .thinking:
        let b = a + d * 0.31
        x = (0.92 + 0.11 * d) * cos(b)
        y = 0.45 * sin(2 * b + twist) + (0.28 * d + 0.13 * cos(t)) * sin(b)
      case .speaking:
        x = 2.64 * (u - 0.5)
        let envelope = pow(max(0, sin(.pi * u)), 1.65)
        let amplitude = 0.36 + level * 0.39
        y =
          envelope
          * (amplitude * sin(4 * .pi * u - 2 * t + d * 1.48)
            + 0.17 * cos(6 * .pi * u + t + d) + 0.15 * d)
        points.append(CGPoint(x: x, y: y))
        continue
      }
      let point = CGPoint(x: ca * x - sa * y, y: sa * x + ca * y)
      points.append(point)
    }
    return points
  }

  private func symbol(_ c: CGContext) {
    c.setLineCap(.round)
    c.setLineJoin(.round)
    if unavailable {
      c.setLineWidth(0.17)
      c.strokeEllipse(in: CGRect(x: -0.78, y: -0.78, width: 1.56, height: 1.56))
      c.move(to: .init(x: -0.86, y: 0.86))
      c.addLine(to: .init(x: 0.86, y: -0.86))
      c.strokePath()
      return
    }
    switch state {
    case .resting:
      c.setLineWidth(0.185)
      for depth in [-0.76, 0.76] {
        c.addPath(strand(depth, segments: 44))
        c.strokePath()
      }
    case .here:
      let r = 0.73 + level * 0.22
      c.fillEllipse(in: .init(x: -r, y: -r, width: 2 * r, height: 2 * r))
    case .thinking:
      c.setLineWidth(0.23)
      c.addPath(strand(0, segments: 52))
      c.strokePath()
    case .speaking:
      c.setLineWidth(0.25)
      c.scaleBy(x: 0.73, y: 1.1)
      c.move(to: .init(x: -1.32, y: 0))
      for i in 1...40 {
        let u = Double(i) / 40
        let y = sin(4 * .pi * u) * sin(.pi * u) * (0.49 + 0.48 * level)
        c.addLine(to: .init(x: 2.64 * (u - 0.5), y: y))
      }
      c.strokePath()
    }
  }

  func image(proofOnDark: Bool? = nil) -> NSImage {
    let image = NSImage(size: .init(width: 22, height: 22), flipped: false) { _ in
      guard let c = NSGraphicsContext.current?.cgContext else { return false }
      c.saveGState()
      c.translateBy(x: 11, y: 11)
      c.scaleBy(x: 9.2, y: 9.2)
      let ink: CGColor = proofOnDark == true ? NSColor.white.cgColor : NSColor.black.cgColor
      c.setStrokeColor(ink)
      c.setFillColor(ink)
      symbol(c)
      c.restoreGState()
      return true
    }
    image.isTemplate = proofOnDark == nil
    return image
  }

  func landscape(_ c: CGContext, center: CGPoint, radius: Double) {
    c.saveGState()
    defer { c.restoreGState() }
    c.translateBy(x: center.x, y: center.y)
    let scale = radius * (1 + 0.025 * sin(time) + 0.036 * swell)
    c.scaleBy(x: scale, y: scale)
    if unavailable {
      c.scaleBy(x: 0.62, y: 0.62)
      c.setStrokeColor(CGColor(gray: 0.55, alpha: 1))
      symbol(c)
      return
    }
    c.setLineJoin(.round)
    c.setLineCap(.round)
    c.setBlendMode(.screen)
    let count = 46
    for i in 0...count {
      let f = Double(i) / Double(count)
      let d = f * 2 - 1
      let shine = pow(f, 3)
      let path = strand(d, segments: 144, animate: true)
      c.setStrokeColor(
        CGColor(
          srgbRed: 1, green: 0.225 + 0.68 * shine,
          blue: 0.055 + 0.71 * shine, alpha: 0.70 + 0.24 * shine))
      c.setLineWidth((0.52 + 0.24 * shine) / radius)
      c.addPath(path)
      c.strokePath()
    }
  }
}
