import Foundation

public enum Light: String, CaseIterable {
  case resting, here, thinking, speaking
}

enum LiveError: Error, LocalizedError {
  case offline, incompatible, invalidAudio, failed, silence, timeout, overloaded
  var errorDescription: String? {
    switch self {
    case .offline: "Local server unavailable"
    case .incompatible: "Update Mia’s local server before talking"
    case .invalidAudio: "Audio device or format unavailable"
    case .failed: "Reply interrupted"
    case .silence: "No speech detected"
    case .timeout: "Turn timed out"
    case .overloaded: "Audio stream fell behind"
    }
  }
}

struct Event: Decodable {
  let type: String
  let conversation_id: String?
  let local_only: Bool?
  let turn_id: UInt32?
  let channels: Int?
  let sample_rate: Double?
  let text: String?
  let label: String?

  func confirms(_ id: String) -> Bool {
    type == "configured" && conversation_id == id && local_only == true
  }
}

// One socket per press. The server's turn IDs are only unique within a socket.
struct Reply {
  var turn: UInt32?
  var rate: Double?
  var queued = 0
  var done = false
  var receivedAudio = false
  var drained: Bool { done && queued == 0 }

  mutating func receive(_ event: Event) throws {
    if event.type == "error" || event.type == "cancelled" { throw LiveError.failed }
    if event.type == "transcript", event.text?.isEmpty == true { throw LiveError.silence }
    if event.type == "turn_start" { turn = event.turn_id }
    guard let turn, event.turn_id == turn else { return }
    if event.type == "audio_meta" {
      guard event.channels == 1, let hz = event.sample_rate, (8000...96000).contains(hz)
      else { throw LiveError.invalidAudio }
      rate = hz
    }
    if event.type == "turn_done" {
      guard receivedAudio else { throw LiveError.failed }
      done = true
    }
  }

  mutating func accept(_ data: Data) throws -> Double? {
    guard data.count > 4, data.count.isMultiple(of: 2) else { throw LiveError.invalidAudio }
    let id = data.withUnsafeBytes { UInt32(littleEndian: $0.loadUnaligned(as: UInt32.self)) }
    guard !done, id == turn else { return nil }
    guard let rate else { throw LiveError.invalidAudio }
    receivedAudio = true
    queued += 1
    return rate
  }
}

private final class Loopback: NSObject, URLSessionTaskDelegate {
  // Don't follow an HTTP redirect off the loopback endpoint.
  func urlSession(
    _ session: URLSession, task: URLSessionTask,
    willPerformHTTPRedirection response: HTTPURLResponse,
    newRequest request: URLRequest
  ) async -> URLRequest? { nil }
}

@MainActor
public final class Gateway {
  // Only a rate hint survives a turn, never the sound. The local
  // Mia reference voice outputs 22.05 kHz on the tested Mac.
  fileprivate var rateHint: Double = 22_050
  private let session: URLSession
  private let base: URL
  private var fresh = false
  public private(set) var quiet = false
  public private(set) var noteID: String?
  public private(set) var card: String?

  nonisolated public static func accepts(_ url: URL) -> Bool {
    guard let host = url.host, url.user == nil, url.password == nil, url.query == nil,
      url.fragment == nil, url.path.isEmpty || url.path == "/"
    else { return false }
    if host == "127.0.0.1" { return url.scheme == "http" && url.port == 8899 }
    return host.hasSuffix(".ts.net") && url.scheme == "https" && url.port == 8443
  }
  private let key = "MiaOrb.conversation"
  private struct Conversation: Decodable {
    let id: String
    let provider_id: String?
  }

  public init(base: URL = URL(string: "http://127.0.0.1:8899")!) {
    precondition(Self.accepts(base))
    self.base = base
    let config = URLSessionConfiguration.ephemeral
    config.connectionProxyDictionary = [:]
    config.timeoutIntervalForRequest = 10
    config.httpShouldSetCookies = false
    session = URLSession(configuration: config, delegate: Loopback(), delegateQueue: nil)
  }

  public func ready() async -> Bool {
    var endpoint = URLRequest(url: base.appendingPathComponent("api/health"))
    endpoint.timeoutInterval = 2
    endpoint.cachePolicy = .reloadIgnoringLocalCacheData
    guard let (data, response) = try? await session.data(for: endpoint),
      (response as? HTTPURLResponse)?.statusCode == 200,
      let health = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
      let models = health["models"] as? [String: Bool]
    else { return false }
    quiet = health["quiet"] as? Bool ?? false
    noteID = health["note_id"] as? String
    card = health["card"] as? String
    return models["tts"] == true && (models["asr_fast"] == true || models["asr"] == true)
  }

  public func note(_ id: String) async throws -> Data {
    guard UUID(uuidString: id) != nil else { throw LiveError.failed }
    let (data, response) = try await session.data(
      from: base.appendingPathComponent("api/notes/\(id)/audio"))
    guard (response as? HTTPURLResponse)?.statusCode == 200, data.count < 8_000_000 else {
      throw LiveError.failed
    }
    return data
  }

  public func feedback(_ id: String, action: String) async throws {
    guard UUID(uuidString: id) != nil else { throw LiveError.failed }
    var request = URLRequest(url: base.appendingPathComponent("api/notes/\(id)/feedback"))
    request.httpMethod = "POST"
    request.setValue("application/json", forHTTPHeaderField: "Content-Type")
    request.httpBody = try JSONSerialization.data(withJSONObject: ["action": action])
    let (_, response) = try await session.data(for: request)
    guard (response as? HTTPURLResponse)?.statusCode == 200 else { throw LiveError.failed }
  }

  /// Rotate the shared pointer at the next turn. The archive remains intact.
  public func startFresh() {
    fresh = true
    UserDefaults.standard.removeObject(forKey: key)
  }

  func conversation() async throws -> String {
    var request = URLRequest(url: base.appendingPathComponent("api/presence/conversation"))
    request.httpMethod = "POST"
    request.setValue("application/json", forHTTPHeaderField: "Content-Type")
    var body: [String: Any] = ["fresh": fresh]
    body["previous"] = UserDefaults.standard.string(forKey: key)
    request.httpBody = try JSONSerialization.data(withJSONObject: body)
    let (data, response) = try await session.data(for: request)
    guard (response as? HTTPURLResponse)?.statusCode == 200 else { throw LiveError.offline }
    let record = try JSONDecoder().decode(Conversation.self, from: data)
    guard record.provider_id == nil else { throw LiveError.incompatible }
    try Task.checkCancellation()
    fresh = false
    UserDefaults.standard.set(record.id, forKey: key)
    return record.id
  }

  func socket() -> URLSessionWebSocketTask {
    var url = URLComponents(url: base, resolvingAgainstBaseURL: false)!
    url.scheme = base.scheme == "https" ? "wss" : "ws"
    url.path = "/ws/live"
    return session.webSocketTask(with: url.url!)
  }
}

@MainActor
public final class Turn {
  private let speaker = Speaker()
  private let input = Microphone()
  private let gateway: Gateway
  private var socket: URLSessionWebSocketTask?
  private var task: Task<Void, Never>?
  private var watchdog: Task<Void, Never>?
  private var reply = Reply()
  private var finished = false
  public private(set) var holding = false
  public private(set) var noSpeech = false
  public var level: Double { holding ? input.level : speaker.level }
  public var onState: (Light, String) -> Void = { _, _ in }
  public var onFinish: (String?) -> Void = { _ in }
  public var onPCM: (Data, Double) -> Void = { _, _ in }
  public var onFallback: () -> Void = {}
  public private(set) var preparationMS: Double?
  public private(set) var firstBufferMS: Double?
  public private(set) var firstRate: Double?

  public init(gateway: Gateway) { self.gateway = gateway }

  private var noteID: String?
  public func press(replyingTo note: String? = nil) {
    noteID = note
    guard task == nil, !finished else { return }
    holding = true
    onState(.here, "Microphone on · release to stop")
    do {
      let frames = try input.start()
      deadline(seconds: Hold.limit)
      start(frames, fixture: nil, deep: false)
    } catch { stop(error.localizedDescription) }
  }

  public func release() {
    guard holding else { return }
    input.stop()
    holding = false
    onState(.thinking, "Waiting for Mia")
    deadline(seconds: 90)
  }

  // Recorded integration probe uses the same upload, decoding and playback.
  public func probe(_ pcm: Data, conversation: String, deep: Bool) {
    speaker.muted = true
    onState(.thinking, "Recorded probe")
    deadline(seconds: 90)
    start(
      AsyncThrowingStream { stream in
        stream.yield(pcm)
        stream.finish()
      }, fixture: conversation, deep: deep)
  }

  private func deadline(seconds: Int) {
    watchdog?.cancel()
    watchdog = Task { [weak self] in
      do { try await Task.sleep(for: .seconds(seconds)) } catch { return }
      self?.stop(LiveError.timeout.localizedDescription)
    }
  }

  public func stop(_ message: String? = nil) {
    guard !finished else { return }
    finished = true
    input.stop()
    holding = false
    speaker.stop()
    watchdog?.cancel()
    task?.cancel()
    socket?.cancel(with: .goingAway, reason: nil)
    onFinish(message)
  }

  private func start(_ frames: AsyncThrowingStream<Data, Error>, fixture: String?, deep: Bool) {
    task = Task { [self] in
      do {
        let id: String
        if let fixture { id = fixture } else { id = try await gateway.conversation() }
        try Task.checkCancellation()
        let ws = gateway.socket()
        socket = ws
        ws.resume()
        var config: [String: Any] = [
          "type": "config", "conversation_id": id, "brain": deep ? "fish_deep" : "fish",
          "local_only": true, "tools": false, "sample_rate": 16000,
          "language": "auto", "voice": "mia", "tone": "flirty",
        ]
        if let noteID { config["note_id"] = noteID }
        let payload = try JSONSerialization.data(withJSONObject: config)
        try await ws.send(.string(String(decoding: payload, as: UTF8.self)))
        guard case .string(let raw) = try await ws.receive(),
          try JSONDecoder().decode(Event.self, from: Data(raw.utf8)).confirms(id)
        else { throw LiveError.incompatible }
        try await ws.send(.string(#"{"type":"speech_start"}"#))
        for try await data in frames {
          try Task.checkCancellation()
          try await ws.send(.data(data))
        }
        try Task.checkCancellation()
        try await ws.send(.string(#"{"type":"speech_end"}"#))
        try Task.checkCancellation()
        // This is output only. Never open an input device speculatively.
        let prepareStart = ProcessInfo.processInfo.systemUptime
        if (try? speaker.prepare(rate: gateway.rateHint)) != nil {
          preparationMS = (ProcessInfo.processInfo.systemUptime - prepareStart) * 1000
        }
        var fallback = false
        while !reply.done {
          let packet = try await ws.receive()
          try Task.checkCancellation()
          switch packet {
          case .string(let raw):
            let event = try JSONDecoder().decode(Event.self, from: Data(raw.utf8))
            if event.type == "paused" {
              stop()
              return
            }
            try reply.receive(event)
            if event.type == "status", event.label?.contains("unavailable") == true {
              fallback = true
              onFallback()
            }
          case .data(let data):
            guard let rate = try reply.accept(data) else { continue }
            let first = firstRate == nil
            let scheduleStart = ProcessInfo.processInfo.systemUptime
            let pcm = Data(data.dropFirst(4))
            try speaker.play(pcm, rate: rate) { [weak self] in
              guard let self, !self.finished else { return }
              self.reply.queued -= 1
              if self.reply.drained {
                self.stop()
              } else if self.reply.queued == 0 {
                self.onState(.thinking, "Waiting for audio")
              }
            }
            if first {
              gateway.rateHint = rate
              firstRate = rate
              firstBufferMS = (ProcessInfo.processInfo.systemUptime - scheduleStart) * 1000
            }
            if reply.queued == 1 {
              onState(
                .speaking,
                fallback ? "Speaking via local fallback" : "Mia is speaking · hold to interrupt")
            }
            onPCM(pcm, rate)
          @unknown default: throw LiveError.failed
          }
        }
        if reply.drained { stop() }
      } catch {
        noSpeech = (error as? LiveError) == .silence
        stop((error as? LiveError)?.localizedDescription ?? LiveError.offline.localizedDescription)
      }
    }
  }
}
