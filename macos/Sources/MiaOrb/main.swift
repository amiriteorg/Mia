import AVFoundation
import AppKit
import Carbon.HIToolbox
import Presence
import os

@MainActor
final class Agent: NSObject, NSApplicationDelegate, NSMenuDelegate {
  private let item = NSStatusBar.system.statusItem(withLength: 28)
  private let status = NSMenuItem()
  private let gateway = Gateway()
  private var light = Light.resting
  private var unavailable = false
  private var turn: Turn?
  private var key: EventHotKeyRef?
  private var hold = Hold()
  private let stopItem = NSMenuItem()
  private let newItem = NSMenuItem()
  private let retryItem = NSMenuItem()
  private var held: Bool { hold.owner != nil }
  private var timer: Timer?
  private let art = MenuArt(frame: NSRect(origin: .zero, size: MenuArt.size))
  private var menuOpen = false
  private var lastIconTime = 0.0
  private var wasStill = false
  private var timerRate = 0.0
  private var previousTime = ProcessInfo.processInfo.systemUptime
  private var previousLight: Orb.Sunlight?
  private var changedAt = 0.0
  private var phase = 0.0
  private var strength = 0.0
  private var disconnected = true
  private var night = false
  private let card = NSMenuItem()
  private let playItem = NSMenuItem()
  private var notePlayer: AVAudioPlayer?
  private var noteTask: Task<Void, Never>?
  private var replyNote: String?
  private var noteExpiry = 0.0
  private let timing = Logger(subsystem: "org.amirite.mia.orb", category: "latency")
  private var health: Task<Void, Never>?
  private let shortcut = "Hold ⌃⇧Space to talk"

  func applicationDidFinishLaunching(_ notification: Notification) {
    let menu = NSMenu()
    menu.delegate = self
    let header = NSMenuItem()
    art.setAccessibilityElement(true)
    art.setAccessibilityRole(.image)
    art.setAccessibilityHelp("Hold Control Shift Space to speak. Release to send.")
    art.onPress = { [weak self] in
      guard let self, self.menuOpen else { return false }
      self.begin(.menu)
      return self.hold.owner == .menu && self.turn?.holding == true
    }
    art.onRelease = { [weak self] submit in
      guard let self, self.hold.owner == .menu else { return }
      if submit { self.end(.menu) } else { self.cancel() }
    }
    header.view = art
    menu.addItem(header)
    menu.addItem(status)
    menu.addItem(card)
    playItem.title = "Play voice note"
    playItem.action = #selector(playNote)
    playItem.target = self
    menu.addItem(playItem)
    status.setAccessibilityHelp(shortcut)
    menu.addItem(.separator())
    for (entry, title, action, key) in [
      (stopItem, "Stop", #selector(cancel), "."),
      (NSMenuItem(), "Her space", #selector(openRoom), "o"),
      (newItem, "New conversation", #selector(newConversation), "n"),
      (retryItem, "Check connection", #selector(recheck), "r"),
    ] {
      entry.title = title
      entry.action = action
      entry.keyEquivalent = key
      entry.target = self
      menu.addItem(entry)
    }
    menu.addItem(
      withTitle: "Quit Mia", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
    item.menu = menu
    let center = NSWorkspace.shared.notificationCenter
    for name in [
      NSWorkspace.willSleepNotification, NSWorkspace.sessionDidResignActiveNotification,
      NSWorkspace.screensDidSleepNotification,
    ] {
      center.addObserver(self, selector: #selector(cancel), name: name, object: nil)
    }
    guard registerShortcut() else {
      if CommandLine.arguments.contains("--check-shortcut") { exit(1) }
      show(.resting, "Shortcut unavailable · quit and retry", error: true)
      return
    }
    show(.resting, "Connecting to the mini", error: true)
    if CommandLine.arguments.contains("--check-shortcut") {
      print(
        "registered=true accessory=\(NSApp.activationPolicy() == .accessory) active=\(NSApp.isActive)"
      )
      exit(NSApp.isActive ? 1 : 0)
    }
    health = Task {
      while !Task.isCancelled {
        let ready = await gateway.ready()
        if turn == nil && !held && noteTask == nil {
          let changed = ready == disconnected || night != gateway.quiet
          disconnected = !ready
          night = gateway.quiet
          if changed || !ready {
            show(
              .resting, ready ? (night ? "Sleeping" : "Resting") : "Mini unreachable", error: !ready
            )
          } else {
            updateCard()
          }
        }
        try? await Task.sleep(for: .seconds(ready ? 8 : 3))
      }
    }
  }

  private func updateCard() {
    let hidden = light != .resting || disconnected || night || unavailable
    card.title = gateway.card ?? ""
    card.isHidden = hidden || gateway.card == nil
    playItem.isHidden = hidden || gateway.noteID == nil
  }

  @objc private func openRoom() {
    NSWorkspace.shared.open(URL(string: "http://127.0.0.1:8899/")!)
  }

  @objc private func playNote() {
    guard !held, turn == nil, noteTask == nil, !night, let id = gateway.noteID else { return }
    noteTask = Task {
      defer {
        notePlayer = nil
        noteTask = nil
      }
      do {
        let data = try await gateway.note(id)
        try Task.checkCancellation()
        let player = try AVAudioPlayer(data: data)
        player.isMeteringEnabled = true
        guard player.play() else { throw CocoaError(.fileReadCorruptFile) }
        notePlayer = player
        replyNote = id
        show(.speaking, "Playing a voice note")
        Task { try? await gateway.feedback(id, action: "played") }
        while player.isPlaying { try await Task.sleep(for: .milliseconds(40)) }
        try Task.checkCancellation()
        noteExpiry = ProcessInfo.processInfo.systemUptime + 120
        show(.resting, "Hold to reply to this note", detail: true)
      } catch {
        if !Task.isCancelled { show(.resting, "Could not play note", detail: true) }
      }
    }
  }

  private func stopNote() {
    noteTask?.cancel()
    if let player = notePlayer {
      player.stop()
      noteExpiry = ProcessInfo.processInfo.systemUptime + 120
      show(.resting, "Resting")
    }
  }

  @objc private func newConversation() {
    guard !held, turn == nil else { return }
    replyNote = nil
    gateway.startFresh()
    show(.resting, "Next turn starts a new conversation", detail: true)
  }

  @objc private func recheck() {
    if AVCaptureDevice.authorizationStatus(for: .audio) == .denied,
      let link = URL(
        string: "x-apple.systempreferences:com.apple.preference.security?Privacy_Microphone")
    {
      NSWorkspace.shared.open(link)
      return
    }
    Task {
      let ready = await gateway.ready()
      guard !held, turn == nil else { return }
      disconnected = !ready
      night = gateway.quiet
      show(.resting, ready ? "Resting" : "Local server unavailable", error: !ready)
    }
  }

  func menuWillOpen(_ menu: NSMenu) {
    menuOpen = true
    draw(force: true)
  }

  func menuDidClose(_ menu: NSMenu) {
    menuOpen = false
    art.finishPointer(submit: false)
    draw(force: true)
  }

  // At rest the compact image only needs a slow tide. A quiet timer
  // checks for display preference changes when animation is disabled.
  private func schedule(still: Bool) {
    let moving = light != .resting || ProcessInfo.processInfo.systemUptime - changedAt < 0.6
    let fps = still ? 1.0 : (menuOpen ? (moving ? 60.0 : 30.0) : (light != .resting ? 30.0 : 10.0))
    guard timerRate != fps else { return }
    timerRate = fps
    timer?.invalidate()
    let clock = Timer(timeInterval: 1 / fps, repeats: true) { [weak self] _ in
      MainActor.assumeIsolated { self?.draw() }
    }
    clock.tolerance = 0.1 / fps
    timer = clock
    RunLoop.main.add(clock, forMode: .common)
  }

  private func registerShortcut() -> Bool {
    var specs = [kEventHotKeyPressed, kEventHotKeyReleased].map {
      EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32($0))
    }
    let target = GetApplicationEventTarget()
    let result = InstallEventHandler(
      target,
      { _, event, context in
        guard let context, let event else { return OSStatus(eventNotHandledErr) }
        var id = EventHotKeyID()
        guard
          GetEventParameter(
            event, EventParamName(kEventParamDirectObject),
            EventParamType(typeEventHotKeyID), nil,
            MemoryLayout<EventHotKeyID>.size, nil, &id) == noErr,
          id.signature == 0x4D69_614F, id.id == 1
        else { return OSStatus(eventNotHandledErr) }
        let down = GetEventKind(event) == kEventHotKeyPressed
        MainActor.assumeIsolated {
          let agent = Unmanaged<Agent>.fromOpaque(context).takeUnretainedValue()
          if down { agent.begin(.shortcut) } else { agent.end(.shortcut) }
        }
        return noErr
      }, 2, &specs, Unmanaged.passUnretained(self).toOpaque(), nil)
    guard result == noErr else { return false }
    let id = EventHotKeyID(signature: 0x4D69_614F, id: 1)
    return RegisterEventHotKey(
      UInt32(kVK_Space), UInt32(controlKey | shiftKey),
      id, target, 0, &key) == noErr
  }

  private func begin(_ source: Hold.Source) {
    let began = ProcessInfo.processInfo.systemUptime
    guard !held, !disconnected else { return }
    stopNote()
    turn?.stop()
    guard hold.begin(source) else { return }
    defer { if turn?.holding != true { hold.cancel() } }
    guard item.isVisible else {
      show(.resting, "Show Mia in the menu bar before talking", error: true)
      return
    }
    switch AVCaptureDevice.authorizationStatus(for: .audio) {
    case .notDetermined:
      show(.resting, "Allow microphone access, then hold again", detail: true)
      AVCaptureDevice.requestAccess(for: .audio) { granted in
        Task { @MainActor in
          if self.turn == nil {
            self.show(
              .resting, granted ? self.shortcut : "Microphone access denied", error: !granted)
          }
        }
      }
    case .authorized:
      let current = Turn(gateway: gateway)
      turn = current
      current.onState = { [weak self] in self?.show($0, $1, detail: $1.contains("fallback")) }
      current.onFinish = { [weak self] reason in
        guard let self else { return }
        let quiet = self.turn?.noSpeech == true
        self.turn = nil
        self.hold.cancel()
        self.art.finishPointer(submit: false)
        self.show(.resting, reason ?? "Resting", error: reason != nil && !quiet, detail: quiet)
      }
      current.press(replyingTo: began < noteExpiry ? replyNote : nil)
      if current.holding {
        replyNote = nil
        let ms = Int((ProcessInfo.processInfo.systemUptime - began) * 1000)
        timing.info("Press to mic start ms \(ms, privacy: .public)")
      }
    default:
      show(.resting, "Allow Mia in Privacy & Security → Microphone", error: true)
    }
  }

  private func end(_ source: Hold.Source) {
    guard hold.end(source) else { return }
    let released = ProcessInfo.processInfo.systemUptime
    if let turn {
      var measured = false
      turn.onPCM = { [weak self] _, _ in
        if !measured {
          measured = true
          let ms = Int((ProcessInfo.processInfo.systemUptime - released) * 1000)
          self?.timing.info("Release to first scheduled audio ms \(ms, privacy: .public)")
        }
      }
    }
    turn?.release()
  }

  @objc private func cancel() {
    stopNote()
    hold.cancel()
    art.finishPointer(submit: false)
    turn?.stop()
  }

  func applicationWillTerminate(_ notification: Notification) {
    cancel()
    health?.cancel()
    timer?.invalidate()
    if let key { UnregisterEventHotKey(key) }
  }

  private func show(_ state: Light, _ label: String, error: Bool = false, detail: Bool = false) {
    if light != state {
      previousLight = art.orb.sunlight
      changedAt = ProcessInfo.processInfo.systemUptime
      strength = 0
    }
    light = state
    unavailable = error
    updateCard()
    stopItem.isHidden = state == .resting
    stopItem.title = state == .here ? "Cancel recording" : "Stop reply"
    newItem.isHidden = state != .resting || error
    retryItem.isHidden = !error || key == nil
    retryItem.title =
      AVCaptureDevice.authorizationStatus(for: .audio) == .denied
      ? "Microphone settings…" : "Check connection"
    status.title = label
    status.isHidden = !error && !detail
    art.setAccessibilityLabel("Mia, \(label). \(shortcut)")
    item.button?.toolTip = "Mia · \(label) · \(shortcut)"
    item.button?.setAccessibilityLabel("Mia, \(label). \(shortcut)")
    draw(force: true)
  }

  private func draw(force: Bool = false) {
    guard let button = item.button else { return }
    let sleeping = light == .resting && (night || disconnected)
    let still = sleeping || unavailable || NSWorkspace.shared.accessibilityDisplayShouldReduceMotion
    schedule(still: still)
    let now = ProcessInfo.processInfo.systemUptime
    let dt = min(now - previousTime, 0.12)
    previousTime = now
    var level = still ? 0 : (turn?.level ?? 0)
    if !still, let player = notePlayer, player.isPlaying {
      player.updateMeters()
      level = pow(10, Double(player.averagePower(forChannel: 0)) / 40)
    }
    strength += (level - strength) * (1 - exp(-dt / (level > strength ? 0.036 : 0.15)))
    phase += dt * (light == .resting ? 0.82 : 1.64)
    let age = now - changedAt
    let swell = still ? 0.0 : 1.8 * exp(-age * 7) * sin(age * 14)
    let orb = Orb(
      state: light, time: still ? 0 : phase, level: still ? 0 : strength,
      swell: swell, unavailable: unavailable, sleeping: sleeping,
      origin: still ? nil : previousLight, age: age)
    // A compact item does not need to be rebuilt at display cadence.
    if force || (!still && now - lastIconTime >= (light == .resting ? 0.095 : 0.03))
      || still != wasStill
    {
      button.image = orb.image()
      lastIconTime = now
      wasStill = still
    }
    art.pointerHold = hold.owner == .menu
    art.orb = orb
    if menuOpen { art.needsDisplay = true }
    if force { button.displayIfNeeded() }
  }
}

let app = NSApplication.shared
app.setActivationPolicy(.accessory)
if CommandLine.arguments.count >= 4 && CommandLine.arguments[1] == "--probe" {
  try probe(arguments: CommandLine.arguments)
} else if CommandLine.arguments.count == 4 && CommandLine.arguments[1] == "--study" {
  try Orb.study(
    URL(fileURLWithPath: CommandLine.arguments[2]), frames: Int(CommandLine.arguments[3]) ?? 1)
} else if CommandLine.arguments.count == 3 && CommandLine.arguments[1] == "--iconset" {
  try Orb.iconset(URL(fileURLWithPath: CommandLine.arguments[2]))
} else if CommandLine.arguments.count == 3 && CommandLine.arguments[1] == "--proof" {
  try Orb.proof(URL(fileURLWithPath: CommandLine.arguments[2]))
} else {
  let agent = Agent()
  app.delegate = agent
  withExtendedLifetime(agent) { app.run() }
}
