import Foundation

@main struct Schedule {
  @MainActor static func main() throws {
    let pcm = Data(repeating: 0, count: 11024)
    for upfront in [false, true] {
      var times = [Double]()
      for _ in 0..<7 {
        let speaker = Speaker()
        speaker.muted = true
        if upfront { try speaker.prepare(rate: 22050) }
        let start = ProcessInfo.processInfo.systemUptime
        try speaker.play(pcm, rate: 22050, drained: {})
        times.append((ProcessInfo.processInfo.systemUptime - start) * 1000)
        speaker.stop()
      }
      print(
        "preparation", upfront, "median ms", times.sorted()[3], "range", times.min()!, times.max()!)
    }
  }
}
