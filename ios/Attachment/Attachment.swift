import Presence
import UserNotifications

final class Attachment: UNNotificationServiceExtension {
  private let lock = NSLock()
  private var finish: ((UNNotificationContent) -> Void)?
  private var original: UNNotificationContent?
  private var task: Task<Void, Never>?

  private func deliver(_ content: UNNotificationContent? = nil) {
    lock.lock()
    let callback = finish
    let output = content ?? original
    finish = nil
    lock.unlock()
    if let output { callback?(output) }
  }

  override func didReceive(
    _ request: UNNotificationRequest,
    withContentHandler handler: @escaping (UNNotificationContent) -> Void
  ) {
    finish = handler
    original = request.content
    guard let content = request.content.mutableCopy() as? UNMutableNotificationContent,
      let id = content.userInfo["note"] as? String, UUID(uuidString: id) != nil,
      let host = UserDefaults(suiteName: "group.org.amirite.mia")?.string(forKey: "host"),
      let url = URL(string: host), url.scheme == "https", Gateway.accepts(url)
    else {
      deliver()
      return
    }
    task = Task { @MainActor in
      do {
        let gateway = Gateway(base: url)
        guard await gateway.ready(), gateway.noteID == id else {
          deliver()
          return
        }
        let audio = try await gateway.note(id)
        try Task.checkCancellation()
        let path = FileManager.default.temporaryDirectory.appendingPathComponent(id + ".wav")
        try audio.write(to: path, options: [.atomic, .completeFileProtection])
        content.attachments = [try UNNotificationAttachment(identifier: id, url: path)]
        deliver(content)
      } catch { deliver() }
    }
  }

  override func serviceExtensionTimeWillExpire() {
    task?.cancel()
    deliver()
  }
}
