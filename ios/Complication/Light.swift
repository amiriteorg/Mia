import SwiftUI
import WidgetKit

struct Snapshot: TimelineEntry {
  var date = Date()
  var available = false
}

struct Schedule: TimelineProvider {
  func placeholder(in context: Context) -> Snapshot { Snapshot() }
  func getSnapshot(in context: Context, completion: @escaping (Snapshot) -> Void) {
    completion(Snapshot())
  }
  func getTimeline(in context: Context, completion: @escaping (Timeline<Snapshot>) -> Void) {
    let store = Shared.defaults
    let age = Date().timeIntervalSince1970 - store.double(forKey: "updated")
    let available = (0..<300).contains(age) && store.bool(forKey: "available")
    var entries = [Snapshot(available: available)]
    if available { entries.append(Snapshot(date: Date().addingTimeInterval(300 - age))) }
    completion(Timeline(entries: entries, policy: .after(Date().addingTimeInterval(900))))
  }
}

@main struct Complication: Widget {
  var body: some WidgetConfiguration {
    StaticConfiguration(kind: "WristLight", provider: Schedule()) { entry in
      Button(intent: Talk()) {
        Circle().fill(
          .radialGradient(
            colors: [.white, .orange.opacity(0.55), .clear], center: .center,
            startRadius: 1, endRadius: 19)
        ).opacity(entry.available ? 1 : 0.46)
      }.buttonStyle(.plain).accessibilityLabel("Talk to Mia").containerBackground(
        .clear, for: .widget)
    }.configurationDisplayName("Mia").supportedFamilies([.accessoryCircular])
  }
}
