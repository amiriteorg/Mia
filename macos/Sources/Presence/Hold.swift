import Foundation

/// A hold belongs to the input that began it. A release from a different
/// device must never submit a recording, or extend an expired one.
public struct Hold {
  public enum Source { case shortcut, menu }
  public private(set) var owner: Source?
  public static let limit = 40
  public init() {}

  public mutating func begin(_ source: Source) -> Bool {
    guard owner == nil else { return false }
    owner = source
    return true
  }

  public mutating func end(_ source: Source) -> Bool {
    guard owner == source else { return false }
    owner = nil
    return true
  }

  public mutating func cancel() { owner = nil }
}
