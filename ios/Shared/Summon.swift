import AppIntents
import Foundation

enum Shared {
  static let defaults = UserDefaults(suiteName: "group.org.amirite.mia")!
}

// Only a deliberate widget or Shortcut invocation can arm an immediate call.
// An arbitrary URL opened by another app must never start the microphone.
struct Talk: AppIntent {
  static var title: LocalizedStringResource = "Call Mia"
  static var openAppWhenRun: Bool = true
  static var authenticationPolicy: IntentAuthenticationPolicy = .requiresAuthentication
  static func isFresh(_ time: Double, at now: Double) -> Bool {
    time > 0 && (0...6).contains(now - time)
  }

  func perform() async throws -> some IntentResult {
    Shared.defaults.set(Date().timeIntervalSince1970, forKey: "requested")
    NotificationCenter.default.post(name: .init("CallRequested"), object: nil)
    return .result()
  }
}
