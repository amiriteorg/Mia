import Presence
import XCTest

@testable import Mia

final class CallTests: XCTestCase {
  func testEndpointValidation() {
    XCTAssertTrue(Gateway.accepts(URL(string: "https://mini.example.ts.net:8443")!))
    for url in [
      "https://mini.example.ts.net.evil.example:8443", "http://mini.example.ts.net:8443",
      "https://mini.example.ts.net:8443/path", "https://user@mini.example.ts.net:8443",
    ] {
      XCTAssertFalse(Gateway.accepts(URL(string: url)!))
    }
  }

  func testStaleOrReplayedRequestCannotStartAudio() {
    XCTAssertTrue(Talk.isFresh(100, at: 101))
    XCTAssertFalse(Talk.isFresh(100, at: 108))
    XCTAssertFalse(Talk.isFresh(0, at: 0))
    XCTAssertFalse(Talk.isFresh(105, at: 100))
  }
}
