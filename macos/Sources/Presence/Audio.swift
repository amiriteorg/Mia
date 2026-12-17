import AVFoundation
import os

// The converter belongs exclusively to this tap's serial audio callback.
// Never move AVAudioPCMBuffer into an asynchronous task.
final class Downsampler {
  private let converter: AVAudioConverter
  private let target: AVAudioFormat
  private var fraction = 0.0

  init(format: AVAudioFormat) throws {
    guard format.channelCount > 0, format.sampleRate > 0,
      let target = AVAudioFormat(
        commonFormat: .pcmFormatInt16, sampleRate: 16_000,
        channels: 1, interleaved: false),
      let converter = AVAudioConverter(from: format, to: target)
    else { throw LiveError.invalidAudio }
    // Discrete multichannel inputs have no implicit mono mix on Core Audio.
    converter.channelMap = [0]
    self.converter = converter
    self.target = target
  }

  func convert(_ buffer: AVAudioPCMBuffer) throws -> Data {
    guard buffer.format == converter.inputFormat else { throw LiveError.invalidAudio }
    let count = fraction + Double(buffer.frameLength) * target.sampleRate / buffer.format.sampleRate
    fraction = count - floor(count)
    guard let output = AVAudioPCMBuffer(pcmFormat: target, frameCapacity: UInt32(count))
    else { throw LiveError.invalidAudio }
    var used = false
    var error: NSError?
    let status = converter.convert(to: output, error: &error) { _, flag in
      if used {
        flag.pointee = .noDataNow
        return nil
      }
      used = true
      flag.pointee = .haveData
      return buffer
    }
    guard status != .error, let samples = output.int16ChannelData else {
      throw LiveError.invalidAudio
    }
    return Data(bytes: samples[0], count: Int(output.frameLength) * 2)
  }
}

@MainActor
final class Microphone {
  typealias Frames = AsyncThrowingStream<Data, Error>
  private var engine: AVAudioEngine?
  private var stream: Frames.Continuation?
  // A single scalar lets the artwork follow input even before the
  // socket is configured. No buffer escapes the existing audio path.
  private let meter = OSAllocatedUnfairLock(initialState: 0.0)
  var level: Double { meter.withLock { $0 } }

  // Keep callbacks off the MainActor even when installed from a hotkey.
  nonisolated private static func tap(
    _ converter: Downsampler, _ stream: Frames.Continuation, _ meter: OSAllocatedUnfairLock<Double>
  )
    -> AVAudioNodeTapBlock
  {
    { buffer, _ in
      do {
        let data = try converter.convert(buffer)
        let strength = VoiceLevels.input(data)
        meter.withLock { $0 = strength }
        if !data.isEmpty, case .dropped = stream.yield(data) {
          stream.finish(throwing: LiveError.overloaded)
        }
      } catch { stream.finish(throwing: error) }
    }
  }

  func start() throws -> Frames {
    let engine = AVAudioEngine()
    let input = engine.inputNode
    let format = input.outputFormat(forBus: 0)
    let converter = try Downsampler(format: format)
    let (frames, stream) = Frames.makeStream(bufferingPolicy: .bufferingOldest(64))
    self.stream = stream
    self.engine = engine
    input.installTap(
      onBus: 0, bufferSize: 1024, format: format, block: Self.tap(converter, stream, meter))
    try engine.start()
    return frames
  }

  func stop() {
    guard let engine else { return }
    engine.inputNode.removeTap(onBus: 0)
    engine.stop()
    self.engine = nil
    stream?.finish()
    stream = nil
  }
}

@MainActor
final class Speaker {
  private let engine = AVAudioEngine()
  private let player = AVAudioPlayerNode()
  private var format: AVAudioFormat?
  var muted = false
  private var levels = VoiceLevels()
  var level: Double {
    guard format != nil, let time = player.lastRenderTime,
      let playback = player.playerTime(forNodeTime: time)
    else { return 0 }
    return levels.value(at: playback.sampleTime)
  }

  // Prepare output after speech_end, while the server is working.
  // Prepare the last observed rate. A different first audio_meta
  // must be allowed to replace that guess before any samples play.
  func prepare(rate: Double) throws {
    if format?.sampleRate == rate {
      if !engine.isRunning { try engine.start() }
      return
    }
    guard !player.isPlaying,
      let mono = AVAudioFormat(standardFormatWithSampleRate: rate, channels: 1)
    else { throw LiveError.invalidAudio }
    if format != nil {
      engine.stop()
      engine.disconnectNodeOutput(player)
    } else if player.engine == nil {
      engine.attach(player)
    }
    format = nil
    engine.connect(player, to: engine.mainMixerNode, format: mono)
    player.volume = muted ? 0 : 1
    try engine.start()
    format = mono
  }

  func play(_ pcm: Data, rate: Double, drained: @escaping @MainActor @Sendable () -> Void) throws {
    try prepare(rate: rate)
    let count = AVAudioFrameCount(pcm.count / 2)
    guard let format, format.sampleRate == rate,
      let buffer = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: count),
      let output = buffer.floatChannelData?[0]
    else { throw LiveError.invalidAudio }
    buffer.frameLength = count
    pcm.withUnsafeBytes { bytes in
      for i in 0..<Int(count) {
        let sample = bytes.loadUnaligned(fromByteOffset: i * 2, as: Int16.self)
        output[i] = Float(Int16(littleEndian: sample)) / 32768
      }
    }
    levels.append(UnsafeBufferPointer(start: output, count: Int(count)), rate: rate)
    player.scheduleBuffer(buffer, completionCallbackType: .dataPlayedBack) { _ in
      Task { @MainActor in drained() }
    }
    if !player.isPlaying { player.play() }
  }

  func stop() {
    if format != nil {
      player.stop()
      engine.stop()
    }
  }
}
