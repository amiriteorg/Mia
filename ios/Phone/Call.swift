import AVFoundation
import CallKit
import Presence
import SwiftUI
import UserNotifications
import WidgetKit

@MainActor
final class Call: NSObject, ObservableObject, @preconcurrency CXProviderDelegate,
  UNUserNotificationCenterDelegate
{
  @Published var label = "Asleep"
  @Published var online = false
  @Published var light: Light = .resting
  @Published var id: UUID?
  @Published var card: String?
  @Published var host = Shared.defaults.string(forKey: "host") ?? ""
  @Published var showThought = Shared.defaults.bool(forKey: "showThought")
  @Published var token = Shared.defaults.string(forKey: "token")
  private var gateway: Gateway?
  private var turn: Turn?
  private var note: String?
  private var player: AVAudioPlayer?
  private var pending = false
  private var active = false
  private var monitor: Task<Void, Never>?
  private let controller = CXCallController()
  private let provider: CXProvider = {
    let c = CXProviderConfiguration()
    c.maximumCallsPerCallGroup = 1
    c.maximumCallGroups = 1
    c.includesCallsInRecents = false
    c.supportedHandleTypes = [.generic]
    return CXProvider(configuration: c)
  }()

  override init() {
    super.init()
    provider.setDelegate(self, queue: .main)
    let center = UNUserNotificationCenter.current()
    center.delegate = self
    let reply = UNNotificationAction(
      identifier: "reply", title: "Call Mia", options: [.foreground, .authenticationRequired])
    center.setNotificationCategories([
      UNNotificationCategory(
        identifier: "NOTE", actions: [reply],
        intentIdentifiers: [], options: [.customDismissAction])
    ])
    connect()
  }

  func connect() {
    guard id == nil, !pending else { return }
    guard let url = URL(string: host), Gateway.accepts(url), url.scheme == "https" else {
      label = "Enter the mini’s private HTTPS address"
      return
    }
    Shared.defaults.set(host, forKey: "host")
    gateway = Gateway(base: url)
    Task { await refresh() }
  }

  func refresh() async {
    guard id == nil, !pending, let gateway else { return }
    let reachable = await gateway.ready()
    guard id == nil, !pending, self.gateway === gateway else { return }
    online = reachable && !gateway.quiet
    label =
      reachable ? (gateway.quiet ? "Asleep · tap to wake" : "Tap to call") : "Mini unavailable"
    card = reachable ? gateway.card : nil
    Shared.defaults.set(showThought ? card : nil, forKey: "thought")
    Shared.defaults.set(Date().timeIntervalSince1970, forKey: "sampled")
  }

  func summon() {
    let time = Shared.defaults.double(forKey: "requested")
    guard time > 0 else { return }
    Shared.defaults.removeObject(forKey: "requested")
    if Talk.isFresh(time, at: Date().timeIntervalSince1970) { start() }
  }

  func start(reply: String? = nil) {
    guard !pending, id == nil, let gateway else { return }
    player?.stop()
    pending = true
    label = "Connecting"
    Task {
      defer { pending = false }
      guard await gateway.ready() else {
        label = "Mini unavailable"
        online = false
        return
      }
      guard await AVAudioApplication.requestRecordPermission() else {
        label = "Allow the microphone in Settings"
        return
      }
      let uuid = UUID()
      id = uuid
      note = reply
      let action = CXStartCallAction(call: uuid, handle: CXHandle(type: .generic, value: "Mia"))
      do { try await controller.request(CXTransaction(action: action)) } catch {
        reset("Call unavailable")
      }
    }
  }

  func provider(_ provider: CXProvider, perform action: CXStartCallAction) {
    guard action.callUUID == id else {
      action.fail()
      return
    }
    do {
      try AVAudioSession.sharedInstance().setCategory(
        .playAndRecord, mode: .voiceChat,
        options: [.allowBluetoothHFP, .defaultToSpeaker])
      provider.reportOutgoingCall(with: action.callUUID, startedConnectingAt: Date())
      action.fulfill()
    } catch {
      action.fail()
      reset("Audio unavailable")
    }
  }

  func provider(_ provider: CXProvider, didActivate audioSession: AVAudioSession) {
    guard let id else { return }
    active = true
    provider.reportOutgoingCall(with: id, connectedAt: Date())
    listen()
  }

  func listen() {
    guard active, let gateway, id != nil else { return }
    stopTurn()
    let current = Turn(gateway: gateway)
    turn = current
    current.onState = { [weak self] state, _ in
      self?.light = state
      self?.label =
        state == .here
        ? "Listening" : state == .speaking ? "Speaking · tap to interrupt" : "Thinking"
    }
    current.onFinish = { [weak self] message in
      guard let self else { return }
      if let message { self.end(message) } else { Task { @MainActor in self.listen() } }
    }
    current.press(replyingTo: note)
    note = nil
    guard current.holding else { return }
    monitor = Task { [weak self, weak current] in
      var quiet = 0
      var speech = 0
      for _ in 0..<260 {
        try? await Task.sleep(for: .milliseconds(50))
        guard !Task.isCancelled, let current, current.holding else { return }
        if current.level > 0.21 {
          speech += 1
          quiet = 0
        } else {
          quiet += 1
        }
        if speech >= 3 && quiet >= 11 {
          current.release()
          return
        }
      }
      if speech >= 3 { current?.release() } else { self?.end("Call ended · no speech") }
    }
  }

  func tap() {
    if id == nil { start() } else if turn?.holding == true { turn?.release() } else { listen() }
  }

  private func stopTurn() {
    monitor?.cancel()
    turn?.onFinish = { _ in }
    turn?.stop()
    turn = nil
  }

  func end(_ reason: String = "Call ended") {
    guard let id else { return }
    reset(reason)
    provider.reportCall(with: id, endedAt: Date(), reason: .remoteEnded)
  }

  func hangUp() {
    guard let id else { return }
    active = false
    stopTurn()
    Task {
      do { try await controller.request(CXTransaction(action: CXEndCallAction(call: id))) } catch {
        end()
      }
    }
  }

  private func reset(_ reason: String) {
    active = false
    stopTurn()
    id = nil
    light = .resting
    label = reason
    note = nil
  }

  func provider(_ provider: CXProvider, perform action: CXEndCallAction) {
    reset("Call ended")
    action.fulfill()
  }
  func providerDidReset(_ provider: CXProvider) { reset("Call reset") }
  func provider(_ provider: CXProvider, didDeactivate audioSession: AVAudioSession) { end() }

  func play(_ id: String? = nil) {
    guard let gateway, let key = id ?? gateway.noteID, self.id == nil else { return }
    Task {
      do {
        let data = try await gateway.note(key)
        guard self.id == nil, !pending else { return }
        let audio = AVAudioSession.sharedInstance()
        try audio.setCategory(.playback, mode: .spokenAudio)
        try audio.setActive(true)
        player = try AVAudioPlayer(data: data)
        if player?.play() == true { try await gateway.feedback(key, action: "played") }
      } catch { label = "Note unavailable" }
    }
  }

  func notifications() {
    Task {
      if (try? await UNUserNotificationCenter.current().requestAuthorization(options: [.alert]))
        == true
      {
        UIApplication.shared.registerForRemoteNotifications()
      } else {
        label = "Notifications unavailable"
      }
    }
  }

  func userNotificationCenter(
    _ center: UNUserNotificationCenter, didReceive response: UNNotificationResponse
  ) async {
    guard let key = response.notification.request.content.userInfo["note"] as? String,
      UUID(uuidString: key) != nil
    else { return }
    switch response.actionIdentifier {
    case UNNotificationDismissActionIdentifier:
      try? await gateway?.feedback(key, action: "dismissed")
    case "reply": start(reply: key)
    default: play(key)
    }
  }

  func reply() { start(reply: gateway?.noteID) }
}
