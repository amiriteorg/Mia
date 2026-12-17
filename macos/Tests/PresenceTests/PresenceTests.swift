import AVFoundation
import XCTest

@testable import Presence

final class PresenceTests: XCTestCase {
  func testPrivateSurfaceRoutes() {
    for host in ["https://mini.example.ts.net:8443", "http://127.0.0.1:8899"] {
      XCTAssertTrue(Gateway.accepts(URL(string: host)!))
    }
    for host in [
      "http://mini.example.ts.net:8443", "https://mini.example.ts.net:8443/path",
      "https://mini.example.ts.net.attacker.com:8443", "https://user@mini.example.ts.net:8443",
    ] {
      XCTAssertFalse(Gateway.accepts(URL(string: host)!))
    }
  }

  func testReleaseOnlySubmitsTheOwningHold() {
    var hold = Hold()
    for source: Hold.Source in [.shortcut, .menu] {
      let other: Hold.Source = source == .menu ? .shortcut : .menu
      XCTAssertFalse(hold.end(source))
      XCTAssertTrue(hold.begin(source))
      XCTAssertFalse(hold.begin(other))
      XCTAssertFalse(hold.begin(source))
      XCTAssertFalse(hold.end(other))
      XCTAssertEqual(hold.owner, source)
      XCTAssertTrue(hold.end(source))
      XCTAssertNil(hold.owner)
    }
  }

  func testDragAwayAndLateReleaseCannotSubmit() {
    var hold = Hold()
    XCTAssertTrue(hold.begin(.menu))
    hold.cancel()
    XCTAssertFalse(hold.end(.menu))
    XCTAssertTrue(hold.begin(.shortcut))
    XCTAssertFalse(hold.end(.menu))
    XCTAssertEqual(hold.owner, .shortcut)
    hold.cancel()
    XCTAssertFalse(hold.end(.shortcut))
  }

  private func event(_ json: String) throws -> Event {
    try JSONDecoder().decode(Event.self, from: Data(json.utf8))
  }

  func testPlaybackLevelsFollowSampleTimeAcrossPackets() {
    var levels = VoiceLevels()
    // 600 frames per bin at 24 kHz. Split a loud syllable across packets.
    let first = [Float](repeating: 0, count: 600) + [Float](repeating: 0.25, count: 300)
    let second = [Float](repeating: 0.25, count: 300) + [Float](repeating: 0.02, count: 125)
    first.withUnsafeBufferPointer { levels.append($0, rate: 24_000) }
    second.withUnsafeBufferPointer { levels.append($0, rate: 24_000) }
    XCTAssertEqual(levels.value(at: -1), 0)
    XCTAssertEqual(levels.value(at: 599), 0)
    XCTAssertEqual(levels.value(at: 600), 1)
    XCTAssertEqual(levels.value(at: 1199), 1)
    XCTAssertGreaterThan(levels.value(at: 1200), 0)
    XCTAssertLessThan(levels.value(at: 1324), 1)
    XCTAssertEqual(levels.value(at: 1325), 0)
  }

  func testMicEnergyIgnoresSilenceAndHandlesSignedPCM() {
    XCTAssertEqual(VoiceLevels.input(Data()), 0)
    XCTAssertEqual(VoiceLevels.input(Data(repeating: 0, count: 1024)), 0)
    XCTAssertEqual(VoiceLevels.input(Data([0, 128, 255, 127])), 1)
    let quiet = VoiceLevels.input(Data([0, 4, 0, 252]))
    XCTAssertGreaterThan(quiet, 0)
    XCTAssertLessThan(quiet, 1)
  }

  func testFailClosed() throws {
    XCTAssertFalse(try event(#"{"type":"configured","conversation_id":"a"}"#).confirms("a"))
    let ack = try event(#"{"type":"configured","conversation_id":"a","local_only":true}"#)
    XCTAssertFalse(ack.confirms("b"))
    XCTAssertTrue(ack.confirms("a"))
  }

  func testPlaybackOutlastsServerAndRejectsLateAudio() throws {
    var reply = Reply()
    try reply.receive(event(#"{"type":"turn_start","turn_id":7}"#))
    try reply.receive(event(#"{"type":"audio_meta","turn_id":7,"sample_rate":24000,"channels":1}"#))
    XCTAssertNil(try reply.accept(Data([6, 0, 0, 0, 0, 0])))
    XCTAssertEqual(try reply.accept(Data([7, 0, 0, 0, 0, 0])), 24000)
    try reply.receive(event(#"{"type":"turn_done","turn_id":7}"#))
    XCTAssertFalse(reply.drained)
    XCTAssertNil(try reply.accept(Data([7, 0, 0, 0, 0, 0])))
    reply.queued -= 1
    XCTAssertTrue(reply.drained)
  }

  func testInvalidAudioAndFailure() throws {
    var reply = Reply()
    try reply.receive(event(#"{"type":"turn_start","turn_id":1}"#))
    XCTAssertThrowsError(try reply.accept(Data([1, 0, 0, 0, 1])))
    XCTAssertThrowsError(try reply.accept(Data([1, 0, 0, 0, 1, 1])))
    XCTAssertThrowsError(try reply.receive(event(#"{"type":"transcript","text":""}"#)))
    XCTAssertThrowsError(try reply.receive(event(#"{"type":"cancelled"}"#)))
    XCTAssertThrowsError(try reply.receive(event(#"{"type":"error"}"#)))
    XCTAssertThrowsError(try reply.receive(event(#"{"type":"turn_done","turn_id":1}"#)))
  }

  func testDeviceConversion() throws {
    for channels: UInt32 in [1, 2, 8] {
      let layout = try XCTUnwrap(
        AVAudioChannelLayout(layoutTag: kAudioChannelLayoutTag_DiscreteInOrder | channels))
      let format = AVAudioFormat(standardFormatWithSampleRate: 48000, channelLayout: layout)
      let converter = try Downsampler(format: format)
      let buffer = try XCTUnwrap(AVAudioPCMBuffer(pcmFormat: format, frameCapacity: 4800))
      buffer.frameLength = 4800
      for channel in 0..<Int(channels) {
        for i in 0..<4800 {
          buffer.floatChannelData![channel][i] = Float(sin(Double(i) * 0.1)) * 0.5
        }
      }
      _ = try converter.convert(buffer)
      let pcm = try converter.convert(buffer)
      XCTAssertEqual(pcm.count, 3200)
      XCTAssertTrue(pcm.contains { $0 != 0 })
    }
  }

  @MainActor
  func testStopIsIdempotent() {
    let turn = Turn(gateway: Gateway())
    var calls = 0
    turn.onFinish = { _ in calls += 1 }
    turn.stop()
    turn.release()
    turn.stop()
    XCTAssertEqual(calls, 1)
    XCTAssertFalse(turn.holding)
  }
}
