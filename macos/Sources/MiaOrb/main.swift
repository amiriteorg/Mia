import AVFoundation
import AppKit
import Carbon.HIToolbox
import Presence

@MainActor
final class Agent: NSObject, NSApplicationDelegate {
  private let item = NSStatusBar.system.statusItem(withLength: 28)
  private let status = NSMenuItem()
  private let gateway = Gateway()
  private var light = Light.resting
  private var unavailable = false
  private var turn: Turn?
  private var key: EventHotKeyRef?
  private var held = false
  private var timer: Timer?
  private var lastAppearance: Bool?
  private var disconnected = false
  private var health: Task<Void, Never>?
  private let shortcut = "Hold ⌃⇧Space to talk"

  func applicationDidFinishLaunching(_ notification: Notification) {
    let menu = NSMenu()
    menu.addItem(status)
    menu.addItem(withTitle: shortcut, action: nil, keyEquivalent: "")
    menu.addItem(.separator())
    menu.addItem(withTitle: "Stop", action: #selector(cancel), keyEquivalent: ".").target = self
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
    show(.resting, "Resting")
    if CommandLine.arguments.contains("--check-shortcut") {
      print(
        "registered=true accessory=\(NSApp.activationPolicy() == .accessory) active=\(NSApp.isActive)"
      )
      exit(NSApp.isActive ? 1 : 0)
    }
    health = Task {
      while !Task.isCancelled {
        let ready = await gateway.ready()
        if turn == nil && !held && ready == disconnected {
          disconnected = !ready
          show(.resting, ready ? "Resting" : "Local server unavailable", error: !ready)
        }
        try? await Task.sleep(for: .seconds(15))
      }
    }
    timer = Timer(timeInterval: 1 / 12, repeats: true) { [weak self] _ in
      MainActor.assumeIsolated { self?.draw() }
    }
    RunLoop.main.add(timer!, forMode: .common)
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
          if down { agent.begin() } else { agent.end() }
        }
        return noErr
      }, 2, &specs, Unmanaged.passUnretained(self).toOpaque(), nil)
    guard result == noErr else { return false }
    let id = EventHotKeyID(signature: 0x4D69_614F, id: 1)
    return RegisterEventHotKey(
      UInt32(kVK_Space), UInt32(controlKey | shiftKey),
      id, target, 0, &key) == noErr
  }

  private func begin() {
    guard !held else { return }
    held = true
    turn?.stop()
    guard item.isVisible else {
      show(.resting, "Show Mia in the menu bar before talking", error: true)
      return
    }
    switch AVCaptureDevice.authorizationStatus(for: .audio) {
    case .notDetermined:
      show(.resting, "Allow microphone access, then hold again")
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
      current.onState = { [weak self] in self?.show($0, $1) }
      current.onFinish = { [weak self] reason in
        self?.turn = nil
        self?.show(.resting, reason ?? "Resting", error: reason != nil)
      }
      current.press()
    default:
      show(.resting, "Allow Mia in Privacy & Security → Microphone", error: true)
    }
  }

  private func end() {
    held = false
    turn?.release()
  }

  @objc private func cancel() {
    held = false
    turn?.stop()
  }

  func applicationWillTerminate(_ notification: Notification) {
    cancel()
    health?.cancel()
    timer?.invalidate()
    if let key { UnregisterEventHotKey(key) }
  }

  private func show(_ state: Light, _ label: String, error: Bool = false) {
    light = state
    unavailable = error
    status.title = label
    item.button?.toolTip = "Mia · \(label) · \(shortcut)"
    item.button?.setAccessibilityLabel("Mia, \(label). \(shortcut)")
    draw(force: true)
  }

  private func draw(force: Bool = false) {
    guard let button = item.button else { return }
    let still = unavailable || NSWorkspace.shared.accessibilityDisplayShouldReduceMotion
    let dark = button.effectiveAppearance.bestMatch(from: [.darkAqua, .aqua]) == .darkAqua
    if still && !force && lastAppearance == dark { return }
    lastAppearance = dark
    let phase = still ? 0 : ProcessInfo.processInfo.systemUptime * (light == .resting ? 0.86 : 3)
    button.image = Orb.image(light, phase: phase, dark: dark, unavailable: unavailable)
    if force { button.displayIfNeeded() }
  }
}

let app = NSApplication.shared
app.setActivationPolicy(.accessory)
if CommandLine.arguments.count >= 4 && CommandLine.arguments[1] == "--probe" {
  try probe(arguments: CommandLine.arguments)
} else if CommandLine.arguments.count == 3 && CommandLine.arguments[1] == "--proof" {
  try Orb.proof(URL(fileURLWithPath: CommandLine.arguments[2]))
} else {
  let agent = Agent()
  app.delegate = agent
  withExtendedLifetime(agent) { app.run() }
}
