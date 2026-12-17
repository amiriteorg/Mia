import AppKit
import Presence

@main struct Bench {
  @MainActor static func main() {
    let image = NSImage(size: MenuArt.size)
    image.lockFocus()
    let ctx = NSGraphicsContext.current!.cgContext
    var costs = [Double]()
    for i in 0..<132 {
      autoreleasepool {
        let orb = Orb(state: Light.allCases[i / 33], time: Double(i) / 20, level: 0.6)
        let start = ProcessInfo.processInfo.systemUptime
        MenuArt.render(orb, in: ctx)
        ctx.flush()
        if i % 33 > 2 { costs.append(1000 * (ProcessInfo.processInfo.systemUptime - start)) }
      }
    }
    image.unlockFocus()
    costs.sort()
    print("frames", costs.count, "median", costs[60], "p95", costs[113], "max", costs.last!)
  }
}
