import SwiftUI
import WidgetKit

struct Thought: TimelineEntry {
  var date = Date()
  var line = "Call Mia"
}

struct Schedule: TimelineProvider {
  func placeholder(in context: Context) -> Thought { Thought() }
  func getSnapshot(in context: Context, completion: @escaping (Thought) -> Void) {
    completion(Thought())
  }
  func getTimeline(in context: Context, completion: @escaping (Timeline<Thought>) -> Void) {
    let store = Shared.defaults
    let now = Date()
    let day = Calendar.current.startOfDay(for: now)
    let noon = Calendar.current.date(bySettingHour: 12, minute: 0, second: 0, of: day)!
    let next = now < noon ? noon : Calendar.current.date(byAdding: .day, value: 1, to: day)!
    let slot = (now < noon ? day : noon).timeIntervalSince1970
    if store.double(forKey: "slot") < slot {
      let recent = now.timeIntervalSince1970 - store.double(forKey: "sampled") < 12 * 3600
      store.set(recent ? store.string(forKey: "thought") : nil, forKey: "line")
      store.set(slot, forKey: "slot")
    }
    completion(
      Timeline(
        entries: [Thought(line: store.string(forKey: "line") ?? "Call Mia")],
        policy: .after(next)))
  }
}

@main struct LockLight: Widget {
  var body: some WidgetConfiguration {
    StaticConfiguration(kind: "MiaLight", provider: Schedule()) { entry in
      LightView(entry: entry).containerBackground(.clear, for: .widget)
    }
    .configurationDisplayName("Mia")
    .description("Tap the light to call. Thoughts are snapshots.")
    .supportedFamilies([.accessoryCircular, .accessoryRectangular])
  }
}

struct LightView: View {
  let entry: Thought
  @Environment(\.widgetFamily) var family
  var body: some View {
    Button(intent: Talk()) {
      HStack {
        Circle().fill(
          .radialGradient(
            colors: [.white, .white.opacity(0.1)], center: .center,
            startRadius: 2, endRadius: 16)
        ).frame(width: 32, height: 32)
        if family == .accessoryRectangular {
          Text(entry.line).font(.system(.caption, design: .serif)).lineLimit(2).privacySensitive()
        }
      }
    }.buttonStyle(.plain).accessibilityLabel("Call Mia")
  }
}
