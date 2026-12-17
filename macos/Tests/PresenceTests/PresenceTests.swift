import AVFoundation
import XCTest

@testable import Presence

final class PresenceTests: XCTestCase {
  private func event(_ json: String) throws -> Event {
    try JSONDecoder().decode(Event.self, from: Data(json.utf8))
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
