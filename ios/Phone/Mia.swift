import Presence
import SwiftUI
import WidgetKit

final class Delegate: NSObject, UIApplicationDelegate {
  let call = Call()
  func application(
    _ application: UIApplication, didRegisterForRemoteNotificationsWithDeviceToken token: Data
  ) {
    call.token = token.map { String(format: "%02x", $0) }.joined()
    Shared.defaults.set(call.token, forKey: "token")
  }
  func application(
    _ application: UIApplication, didFailToRegisterForRemoteNotificationsWithError error: Error
  ) {
    call.label = "Push registration failed"
  }
}

@main struct Mia: App {
  @UIApplicationDelegateAdaptor(Delegate.self) var delegate
  var body: some Scene { WindowGroup { Room(call: delegate.call) } }
}

struct Room: View {
  @ObservedObject var call: Call
  @Environment(\.scenePhase) var phase
  @Environment(\.accessibilityReduceMotion) var reduce
  @State var settings = false
  let gold = Color(red: 0.91, green: 0.78, blue: 0.72)
  var body: some View {
    VStack(spacing: 22) {
      HStack {
        Text("Mia").font(.system(size: 36, design: .serif).italic())
        Spacer()
        if call.id == nil {
          Button("Connection", systemImage: "slider.horizontal.3") { settings = true }.labelStyle(
            .iconOnly)
        }
      }
      Spacer()
      Button(action: call.tap) {
        TimelineView(
          .animation(minimumInterval: 1 / 30, paused: reduce || (!call.online && call.id == nil))
        ) { t in
          let period =
            call.light == .thinking
            ? 2.4 : call.light == .speaking ? 1.5 : call.light == .here ? 4.0 : 7.5
          let wave = reduce ? 0 : sin(t.date.timeIntervalSinceReferenceDate * 6.28 / period)
          Circle().fill(
            .radialGradient(
              colors: [.white, gold, gold.opacity(0.26), .clear],
              center: UnitPoint(x: 0.46 + wave * 0.04, y: 0.48), startRadius: 2, endRadius: 136)
          )
          .frame(width: 260, height: 260)
          .overlay(
            Ellipse().stroke(gold.opacity(0.45)).frame(width: 207, height: 171)
              .rotationEffect(.degrees(-28 + wave * 7)).blur(radius: 3)
          )
          .scaleEffect((call.online || call.id != nil ? 1 : 0.56) + wave * 0.035)
          .opacity(call.online || call.id != nil ? 1 : 0.38)
        }
      }.buttonStyle(.plain).accessibilityLabel(
        call.id == nil ? "Call Mia" : call.light == .here ? "Finish speaking" : "Interrupt")
      Text(call.label).foregroundStyle(gold)
      if call.id != nil {
        Button("End call", action: call.hangUp).buttonStyle(.bordered)
      } else if let card = call.card {
        Text(card).font(.system(.title3, design: .serif))
        HStack(spacing: 28) {
          Button("Play note") { call.play() }
          Button("Reply by voice", action: call.reply)
        }
      }
      Spacer()
      if let url = URL(string: Shared.defaults.string(forKey: "host") ?? ""), call.id == nil {
        Link("Her space", destination: url)
      }
    }
    .padding(28).tint(gold).foregroundStyle(.white).preferredColorScheme(.dark)
    .background(Color(red: 0.047, green: 0.043, blue: 0.055).ignoresSafeArea())
    .onAppear {
      settings = call.host.isEmpty
      call.summon()
    }
    .onReceive(NotificationCenter.default.publisher(for: .init("CallRequested"))) { _ in
      if phase == .active { call.summon() }
    }
    .task(id: phase) {
      guard phase == .active else { return }
      while !Task.isCancelled {
        call.summon()
        await call.refresh()
        try? await Task.sleep(for: .seconds(8))
      }
    }
    .sheet(isPresented: $settings) {
      Form {
        Section("Mini address") {
          TextField("https://mini.example.ts.net:8443", text: $call.host)
            .autocorrectionDisabled().textInputAutocapitalization(.never).keyboardType(.URL)
          Button("Connect") {
            call.connect()
            settings = false
          }
        }
        Toggle("Show a thought on the lock screen", isOn: $call.showThought)
          .onChange(of: call.showThought) { _, value in
            Shared.defaults.set(value, forKey: "showThought")
            if !value {
              Shared.defaults.removeObject(forKey: "thought")
              Shared.defaults.removeObject(forKey: "line")
              WidgetCenter.shared.reloadAllTimelines()
            }
          }
        Button("Enable note notifications", action: call.notifications)
        if let token = call.token {
          DisclosureGroup("Private pairing token") {
            Text(token).textSelection(.enabled).privacySensitive()
          }
        }
      }
    }
  }
}
