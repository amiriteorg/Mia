import AppKit
import Presence

// Test-only entry point. Muted real output device, no microphone, no transcript logs.
@MainActor
func probe(arguments: [String]) throws {
  let turn = Turn(gateway: Gateway())
  let pcm = try Data(contentsOf: URL(fileURLWithPath: arguments[2]))
  let started = ContinuousClock.now
  var first: Duration?
  var bytes = 0
  var fallback = false
  var interrupted = false
  var states = [String]()
  turn.onState = { state, _ in
    if states.last != state.rawValue { states.append(state.rawValue) }
  }
  turn.onFallback = { fallback = true }
  turn.onPCM = { data, _ in
    if first == nil { first = started.duration(to: .now) }
    bytes += data.count
    if arguments.contains("--interrupt") {
      interrupted = true
      turn.stop()
    }
  }
  turn.onFinish = { error in
    if let error {
      print(error)
      exit(1)
    }
    print(
      "states=\((states + [Light.resting.rawValue]).joined(separator:","))",
      "first=\(first ?? .zero)", "elapsed=\(started.duration(to:.now))",
      "bytes=\(bytes)", "fallback=\(fallback)", "interrupted=\(interrupted)")
    exit(bytes > 0 && !fallback ? 0 : 1)
  }
  turn.probe(pcm, conversation: arguments[3], deep: arguments.contains("--deep"))
  NSApp.run()
}
