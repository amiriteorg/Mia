import AppIntents

struct Shortcuts: AppShortcutsProvider {
  static var appShortcuts: [AppShortcut] {
    AppShortcut(
      intent: Talk(), phrases: ["Talk to \(.applicationName)", "Call \(.applicationName)"],
      shortTitle: "Talk to Mia", systemImageName: "waveform.circle")
  }
}
