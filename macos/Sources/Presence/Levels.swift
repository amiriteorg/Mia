import Foundation

// Retain a scalar per 25 ms of scheduled speech, never a second audio copy.
// Index by the player's sample clock, not the arrival time of a WS packet.
struct VoiceLevels {
  private var bins = [Double]()
  private var sum = 0.0
  private var count = 0
  private var width = 1

  static func amplitude(_ meanSquare: Double) -> Double {
    // Smoothly lift quiet phrases and ignore low-level background noise.
    min(1, max(0, (sqrt(meanSquare) - 0.002) * 6).squareRoot())
  }

  static func input(_ pcm: Data) -> Double {
    guard pcm.count >= 2 else { return 0 }
    let n = pcm.count / 2
    let energy = pcm.withUnsafeBytes { bytes in
      var sum = 0.0
      for i in 0..<n {
        let raw = bytes.loadUnaligned(fromByteOffset: i * 2, as: Int16.self)
        let sample = Double(Int16(littleEndian: raw)) / 32768
        sum += sample * sample
      }
      return sum
    }
    return amplitude(energy / Double(n))
  }

  mutating func append(_ samples: UnsafeBufferPointer<Float>, rate: Double) {
    width = max(1, Int(rate / 40))
    for sample in samples {
      sum += Double(sample * sample)
      count += 1
      if count == width {
        bins.append(Self.amplitude(sum / Double(count)))
        sum = 0
        count = 0
      }
    }
  }

  func value(at frame: Int64) -> Double {
    guard frame >= 0 else { return 0 }
    let index = Int(frame) / width
    if index < bins.count { return bins[index] }
    if index == bins.count && Int(frame) % width < count {
      return Self.amplitude(sum / Double(count))
    }
    return 0
  }
}
