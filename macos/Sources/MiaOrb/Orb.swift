import AppKit
import Presence

struct Orb {
  var state: Light
  var time: Double
  var level: Double
  var swell = 0.0
  var unavailable = false
  var sleeping = false
  var origin: Sunlight?
  var age = 1.0

  private func ink(_ rgb: Int, _ alpha: Double = 1) -> CGColor {
    CGColor(
      srgbRed: Double(rgb >> 16) / 255, green: Double((rgb >> 8) & 255) / 255,
      blue: Double(rgb & 255) / 255, alpha: alpha)
  }

  private func oval(_ x: Double, _ y: Double, _ rx: Double, _ ry: Double) -> CGRect {
    CGRect(x: x - rx, y: y - ry, width: 2 * rx, height: 2 * ry)
  }

  // The compact status changes immediately, independently of the light's motion.
  func symbol(_ c: CGContext) {
    c.setLineCap(.round)
    c.setLineWidth(1.8)
    if sleeping {
      c.setAlpha(unavailable ? 0.44 : 0.67)
      c.fillEllipse(in: oval(0, -0.5, 3.5, 3.5))
      c.move(to: .init(x: -6, y: -6))
      c.addLine(to: .init(x: 6, y: -6))
      c.strokePath()
      return
    }
    if unavailable {
      c.strokeEllipse(in: oval(0, 0, 7.7, 7.7))
      c.move(to: .init(x: -8, y: 8))
      c.addLine(to: .init(x: 8, y: -8))
      c.strokePath()
      return
    }
    switch state {
    case .resting:
      let lift = 0.55 * sin(time)
      c.fillEllipse(in: oval(0, 3.8 + lift, 5.6, 5.6))
      for (y, width) in [(-4.4, 8.6), (-7.9, 4.0 - lift)] {
        c.move(to: .init(x: -width, y: y))
        c.addLine(to: .init(x: width, y: y))
      }
      c.strokePath()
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

  private func gradient(_ colors: [CGColor]) -> CGGradient {
    CGGradient(
      colorsSpace: CGColorSpace(name: CGColorSpace.sRGB)!,
      colors: colors as CFArray, locations: nil)!
  }

  private func haze(
    _ c: CGContext, _ x: Double, _ y: Double, _ width: Double,
    _ height: Double, _ color: Int, _ strength: Double
  ) {
    c.saveGState()
    c.translateBy(x: x, y: y)
    c.scaleBy(x: width, y: height)
    let light = gradient([
      ink(color, strength), ink(color, strength * 0.56),
      ink(color, strength * 0.15), ink(color, 0),
    ])
    c.drawRadialGradient(
      light, startCenter: .zero, startRadius: 0, endCenter: .zero,
      endRadius: 1, options: [])
    c.restoreGState()
  }

  // Deterministic values keep the surface still between frames. Only
  // the crests move, so a change of voice level never reseeds the water.
  private static let samples: [Double] = {
    var seed: UInt64 = 317
    return (0..<4096).map { _ in
      seed = seed &* 6_364_136_223_846_793_005 &+ 1_442_695_040_888_963_407
      return Double(seed >> 40) / 16777216.0
    }
  }()

  @MainActor private static let grain: CGImage? = {
    guard
      let context = CGContext(
        data: nil, width: 640, height: 600, bitsPerComponent: 8,
        bytesPerRow: 640, space: CGColorSpaceCreateDeviceGray(), bitmapInfo: 0),
      let data = context.data?.assumingMemoryBound(to: UInt8.self)
    else { return nil }
    var seed: UInt64 = 317
    for i in 0..<(640 * 600) {
      seed = seed &* 6_364_136_223_846_793_005 &+ 1_442_695_040_888_963_407
      data[i] = UInt8(seed >> 56)
    }
    return context.makeImage()
  }()

  @MainActor private func scenery(_ c: CGContext) {
    let sky = gradient([ink(0x1C1526), ink(0x49283F), ink(0xAB5269), ink(0xF68D8C), ink(0xFFD1A3)])
    c.drawLinearGradient(
      sky, start: .init(x: 0, y: 166), end: .zero, options: [.drawsBeforeStartLocation])
    haze(c, -131, 74, 220, 158, 0xC54E69, 0.65)
    haze(c, 136, 68, 226, 161, 0x514169, 0.82)
    haze(c, 4, 0, 192, 105, 0xFFA38C, 0.69)
    let bed = gradient([ink(0xC58089), ink(0x744259), ink(0x382337), ink(0x1E1522), ink(0x17101E)])
    c.drawLinearGradient(
      bed, start: .zero, end: .init(x: 0, y: -106), options: [.drawsAfterEndLocation])
    c.saveGState()
    c.clip(to: .init(x: -160, y: -124, width: 320, height: 124))
    haze(c, 112, -8, 160, 91, 0x45365F, 0.88)
    haze(c, -132, -6, 190, 60, 0xA54459, 0.8)
    haze(c, 0, -1, 125, 39, 0xFF9D82, 0.95)
    let r = Self.samples
    for i in 0..<900 {
      let j = 4 * i
      let z = r[j] * r[j]
      let y = -0.5 - 83 * z
      let x = 312 * (r[j + 1] - 0.5)
      let h = (0.25 + 1.15 * z) * (0.5 + r[j + 2])
      let w = 3 + (4 + 30 * z) * r[j + 3]
      let shift = sin(r[j + 2] * 6.28)
      c.setFillColor(ink(i.isMultiple(of: 2) ? 0x170F20 : 0xF5A58D, (1 - z) * 0.14))
      c.fillEllipse(in: oval(x + shift * (1 + 5 * z), y, w, h))
    }
    c.restoreGState()
    if let texture = Self.grain {
      c.saveGState()
      c.setAlpha(0.048)
      c.draw(texture, in: .init(x: -160, y: -120, width: 320, height: 300))
      c.restoreGState()
    }
  }

  // Draw the sky, distant wavelets and fixed grain once at Retina scale.
  // Only the light and its reflections change while the menu is open.
  @MainActor private static let backdrop: CGImage? = {
    guard
      let c = CGContext(
        data: nil, width: 640, height: 600, bitsPerComponent: 8,
        bytesPerRow: 0, space: CGColorSpace(name: CGColorSpace.sRGB)!,
        bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)
    else { return nil }
    c.scaleBy(x: 2, y: 2)
    c.translateBy(x: 160, y: 120)
    Orb(state: .resting, time: 0, level: 0).scenery(c)
    return c.makeImage()
  }()

  private func water(_ c: CGContext, brightness: Double, voice: Double) {
    c.saveGState()
    c.clip(to: .init(x: -160, y: -124, width: 320, height: 124))
    haze(c, 0, 1, 29 + voice * 27, 85, 0xFF9B80, 0.88)
    haze(c, 0, 0, 20 + voice * 17, 56, 0xFFE6AF, brightness * 0.79)
    let r = Self.samples
    // Perspective spreads the highlights and slows them at the horizon.
    c.setBlendMode(.screen)
    let shimmer = ink(0xFFE0BC, 0.87)
    c.setFillColor(shimmer)
    for i in 0..<214 {
      let j = 4 * i
      let z = r[j] * r[j]
      let phase = time * 1.28 + r[j + 3] * 2 * .pi - z * 6
      let wave = sin(phase)
      let distance = 79 * z
      let pulse = voice * (0.72 + 0.28 * cos(14 * z - 4 * time))
      let spread = 12 + z * 18 + pulse * (12 + 44 * z)
      let x = spread * (2 * r[j + 1] - 1 + (0.13 + 0.12 * voice) * wave)
      let y = -0.5 - distance + z * cos(phase)
      let w = 2 + r[j + 2] * (7 + z * 23) + voice * 7
      let h = 0.28 + z * (0.42 + 0.6 * r[j + 2])
      let fade = (1 - z) * (1 - z) * (0.46 + 0.34 * wave)
      c.setAlpha(fade * brightness)
      c.fillEllipse(in: oval(x, y, w, h))
    }
    c.restoreGState()
  }

  // Capture the rendered light when another transition interrupts this one.
  // The text and menu-bar symbol still reflect the new state immediately.
  struct Sunlight {
    let elevation: Double
    let radius: Double
    let brightness: Double
    let voice: Double
  }

  var sunlight: Sunlight {
    let listen = state == .here ? 1.0 : 0
    let think = state == .thinking ? 1.0 : 0
    let talk = state == .speaking ? 1.0 : 0
    let voice = level * talk
    let breath = sin(time)
    let target = Sunlight(
      elevation: 44 + 2.4 * breath + listen * (17 + level * 4) - think * 34 + talk * 5,
      radius: 30 + 0.75 * breath + 0.6 * swell + listen * (1 + level * 3) + 2 * voice,
      brightness: 0.82 + 0.13 * listen - 0.46 * think + 0.16 * voice,
      voice: voice)
    guard let origin, age < 0.52 else { return target }
    let t = max(0, age / 0.52)
    let blend = t * t * (3 - 2 * t)
    func mix(_ a: Double, _ b: Double) -> Double { a + (b - a) * blend }
    return Sunlight(
      elevation: mix(origin.elevation, target.elevation),
      radius: mix(origin.radius, target.radius),
      brightness: mix(origin.brightness, target.brightness),
      voice: origin.voice + (target.voice - origin.voice) * min(1, age / 0.10))
  }

  @MainActor func landscape(_ c: CGContext, in bounds: CGRect) {
    c.saveGState()
    defer { c.restoreGState() }
    c.translateBy(x: bounds.midX, y: bounds.minY + 112)
    if sleeping {
      c.setFillColor(ink(0x100E12))
      c.fill(.init(x: -160, y: -120, width: 320, height: 300))
      haze(c, 0, 13, 129, 54, 0xC25E3C, unavailable ? 0.18 : 0.33)
      haze(c, 0, 13, 47, 24, 0xED9356, 0.35)
      c.setFillColor(ink(0xE8C8B8, unavailable ? 0.44 : 0.78))
      c.fillEllipse(in: oval(0, 14, 7, 7))
      return
    }
    let light = sunlight
    let elevation = light.elevation
    let radius = light.radius
    let brightness = light.brightness
    let voice = light.voice
    if let backdrop = Self.backdrop {
      c.draw(backdrop, in: .init(x: -160, y: -120, width: 320, height: 300))
    } else {
      scenery(c)
    }
    c.saveGState()
    c.clip(to: .init(x: -160, y: 0, width: 320, height: 180))
    haze(c, 0, elevation, 156, 132, 0xFF8161, 0.37 + voice * 0.26)
    c.saveGState()
    c.setBlendMode(.screen)
    haze(c, 0, elevation, 110, 102, 0xFF9471, brightness * 0.92)
    haze(c, 0, elevation, radius * 1.52, radius * 1.52, 0xFFF1D6, 0.69)
    c.restoreGState()
    if !unavailable {
      c.saveGState()
      c.addEllipse(in: oval(0, elevation, radius, radius))
      c.clip()
      c.drawLinearGradient(
        gradient([ink(0xFFFEF0), ink(0xFFF9E2), ink(0xFFDFBD)]),
        start: .init(x: 0, y: elevation + radius), end: .init(x: 0, y: elevation - radius),
        options: [])
      c.restoreGState()
    }
    haze(c, 0, 2, 183, 25, 0xFFBD9E, 0.88)
    haze(c, -54, 8, 183, 10, 0xFFE2C9, 0.29)
    c.restoreGState()
    water(c, brightness: unavailable ? 0 : brightness, voice: voice)
    if unavailable {
      c.setFillColor(ink(0x17141C, 0.78))
      c.fill(.init(x: -160, y: -120, width: 320, height: 300))
      c.translateBy(x: 0, y: 28)
      c.scaleBy(x: 2.1, y: 2.1)
      c.setStrokeColor(ink(0xFFF6E5, 0.8))
      symbol(c)
    }
  }
}
