import AVFoundation
import Presence
import SwiftUI

@MainActor final class Wrist: ObservableObject {
  @Published var label = "Asleep"
  @Published var light: Light = .resting
  @Published var online = false
  @Published var address = Shared.defaults.string(forKey: "host") ?? ""
  private var turn: Turn?
  private var request: Task<Void, Never>?
  private var meter: Task<Void, Never>?

  private var gateway: Gateway? {
    guard let url = URL(string: address), url.scheme == "https", Gateway.accepts(url) else {
      return nil
    }
    return Gateway(base: url)
  }

  func focus() async {
    guard let gateway else {
      label = "Pair with the mini"
      return
    }
    if turn != nil || request != nil { return }
    let reachable = await gateway.ready()
    guard !Task.isCancelled, turn == nil, request == nil else { return }
    online = reachable && !gateway.quiet
    label = reachable ? (online ? "Tap to talk" : "Tap to wake") : "Mini unavailable"
    Shared.defaults.set(online, forKey: "available")
    Shared.defaults.set(Date().timeIntervalSince1970, forKey: "updated")
  }

  func consume() {
    let time = Shared.defaults.double(forKey: "requested")
    Shared.defaults.removeObject(forKey: "requested")
    if Talk.isFresh(time, at: Date().timeIntervalSince1970), turn == nil { tap() }
  }

  func tap() {
    if let turn, turn.holding {
      turn.release()
      return
    }
    cancel()
    guard let gateway else {
      label = "Check address"
      return
    }
    Shared.defaults.set(address, forKey: "host")
    label = "Connecting"
    request = Task { [weak self] in
      guard let self else { return }
      guard await gateway.ready(), !Task.isCancelled else {
        if !Task.isCancelled {
          label = "Mini unavailable"
          online = false
          request = nil
        }
        return
      }
      guard await AVAudioApplication.requestRecordPermission(), !Task.isCancelled else {
        if !Task.isCancelled {
          label = "Microphone unavailable"
          request = nil
        }
        return
      }
      do {
        let session = AVAudioSession.sharedInstance()
        try session.setCategory(.playAndRecord, mode: .voiceChat)
        try session.setActive(true)
      } catch {
        label = "Audio unavailable"
        request = nil
        return
      }
      let next = Turn(gateway: gateway)
      next.onState = { [weak self] value, _ in
        self?.light = value
        self?.label = value == .here ? "Listening" : value == .thinking ? "Thinking" : "Speaking"
      }
      next.onFinish = { [weak self] message in
        self?.cancel()
        self?.label = message ?? "Tap to talk"
      }
      turn = next
      request = nil
      next.press()
      if next.holding {
        meter = Task { [weak self, weak next] in
          var silent = 0
          var speech = 0
          for _ in 0..<240 {
            try? await Task.sleep(for: .milliseconds(50))
            guard !Task.isCancelled, let next, next.holding else { return }
            if next.level > 0.21 {
              speech += 1
              silent = 0
            } else {
              silent += 1
            }
            if speech >= 3 && silent >= 11 {
              next.release()
              return
            }
          }
          if speech >= 3 { next?.release() } else { self?.cancel() }
        }
      }
    }
  }

  func cancel() {
    request?.cancel()
    request = nil
    meter?.cancel()
    turn?.onFinish = { _ in }
    turn?.stop()
    turn = nil
    light = .resting
    label = online ? "Tap to talk" : "Asleep"
    try? AVAudioSession.sharedInstance().setActive(false)
  }
}

@main struct WristApp: App {
  @StateObject private var wrist = Wrist()
  @Environment(\.scenePhase) private var phase
  var body: some Scene {
    WindowGroup {
      VStack {
        Button(action: wrist.tap) {
          Circle().fill(
            .radialGradient(
              colors: [.white, Color(red: 0.91, green: 0.78, blue: 0.72), .clear],
              center: .center, startRadius: 1, endRadius: 48)
          ).frame(width: 96, height: 96)
            .opacity(wrist.online || wrist.light != .resting ? 1 : 0.4)
        }.buttonStyle(.plain).accessibilityLabel(wrist.label)
        Text(wrist.label).font(.system(.caption, design: .serif))
        if wrist.light != .resting {
          Button("Stop", action: wrist.cancel)
        } else {
          TextField("Mini address", text: $wrist.address).onSubmit { Task { await wrist.focus() } }
        }
      }
      .task(id: phase) {
        guard phase == .active else {
          wrist.cancel()
          return
        }
        wrist.consume()
        await wrist.focus()
      }
      .onReceive(NotificationCenter.default.publisher(for: .init("CallRequested"))) { _ in
        if phase == .active { wrist.consume() }
      }
    }
  }
}
