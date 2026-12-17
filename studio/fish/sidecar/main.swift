import Darwin
import FishRealtimeMLX
import Foundation
import MLX

struct SidecarRequest: Decodable {
    let id: String?
    let action: String?
    let system: String?
    let text: String?
    let audio: String?
    let think: Bool?
    let max_tokens: Int?
    let temperature: Float?
}

func emit(_ obj: [String: Any]) {
    guard JSONSerialization.isValidJSONObject(obj),
          let data = try? JSONSerialization.data(withJSONObject: obj, options: []),
          let line = String(data: data, encoding: .utf8) else { return }
    FileHandle.standardOutput.write(Data((line + "\n").utf8))
}

func stripThinking(_ text: String) -> String {
    if let r = text.range(of: "</think>", options: .backwards) {
        return String(text[r.upperBound...]).trimmingCharacters(in: .whitespacesAndNewlines)
    }
    let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
    if trimmed.hasPrefix("<think>") { return "" }
    return trimmed
}

@main
struct FishSidecarCLI {
    static func main() async {
        var modelPath: String?
        let args = Array(CommandLine.arguments.dropFirst())
        var i = 0
        while i < args.count {
            if args[i] == "--model", i + 1 < args.count {
                modelPath = args[i + 1]
                i += 1
            }
            i += 1
        }
        guard let modelPath else {
            fputs("Usage: fish-sidecar --model <dir>\n", stderr)
            exit(2)
        }
        let modelURL = URL(fileURLWithPath: modelPath)

        // Redirect anything the loader prints to stdout into stderr so stdout
        // carries only JSON-lines protocol messages.
        fflush(stdout)
        let savedStdout = dup(STDOUT_FILENO)
        dup2(STDERR_FILENO, STDOUT_FILENO)

        do {
            let tokenizer = try await FishRealtimeSession.loadTokenizer(from: modelURL)
            let model = try FishOmniModel.load(from: modelURL, audioQuantBits: 4, verbose: true)
            let session = FishRealtimeSession(model: model, tokenizer: tokenizer)

            // Warm the audio encoder + prefill + decode graphs once so the first
            // real utterance doesn't pay Metal's ~15 s first-run compile cost.
            let warmCfg = FishGenerationConfig(
                maxTokens: 2, temperature: 0.0, enableThinking: false,
                systemPrompt: "You are Mia, a warm voice companion.")
            let warmPCM = [Float](repeating: 0.0001, count: 8000)
            _ = session.respond(pcm16k: warmPCM, userText: "", config: warmCfg)
            session.reset()
            fputs("[sidecar] warmup done\n", stderr)

            fflush(stdout)
            dup2(savedStdout, STDOUT_FILENO)
            close(savedStdout)
            emit(["type": "ready", "model": "fish-realtime1-mini-thinker"])

            while let line = readLine(strippingNewline: true) {
                if line.isEmpty { continue }
                guard let data = line.data(using: .utf8),
                      let req = try? JSONDecoder().decode(SidecarRequest.self, from: data) else {
                    continue
                }
                let rid = req.id ?? ""
                if req.action == "reset" {
                    session.reset()
                    emit(["id": rid, "type": "done", "text": "", "stats": [:] as [String: Any]])
                    continue
                }

                var pcm: [Float]? = nil
                if let b64 = req.audio, !b64.isEmpty, let raw = Data(base64Encoded: b64), raw.count >= 2 {
                    let n = raw.count / 2
                    var samples = [Float](repeating: 0, count: n)
                    raw.withUnsafeBytes { (ptr: UnsafeRawBufferPointer) in
                        let p = ptr.bindMemory(to: Int16.self)
                        for k in 0 ..< n {
                            samples[k] = Float(Int16(littleEndian: p[k])) / 32768.0
                        }
                    }
                    pcm = samples
                }

                let think = req.think ?? false
                let promptText = req.text ?? ""
                let config = FishGenerationConfig(
                    maxTokens: req.max_tokens ?? 160,
                    temperature: req.temperature ?? 0.6,
                    enableThinking: think,
                    systemPrompt: req.system ?? "You are Mia, a warm, playful voice companion. Reply naturally and concisely."
                )

                let t0 = CFAbsoluteTimeGetCurrent()
                if think {
                    let (rawText, st) = session.respond(pcm16k: pcm, userText: promptText, config: config)
                    let clean = stripThinking(rawText)
                    if !clean.isEmpty {
                        emit(["id": rid, "type": "delta", "text": clean])
                    }
                    let ms = (CFAbsoluteTimeGetCurrent() - t0) * 1000.0
                    emit([
                        "id": rid, "type": "done", "text": clean,
                        "stats": [
                            "wall_ms": ms, "ttft_ms": st.ttftMs, "tokens": st.decodeTokens,
                            "tok_s": st.decodeTokensPerSec, "peak_gb": st.peakMemoryGB,
                            "think": true,
                        ] as [String: Any],
                    ])
                } else {
                    var streamed = ""
                    let (rawText, st) = session.respond(
                        pcm16k: pcm, userText: promptText, config: config,
                        onToken: { piece in
                            streamed += piece
                            emit(["id": rid, "type": "delta", "text": piece])
                        })
                    let clean = stripThinking(rawText)
                    let ms = (CFAbsoluteTimeGetCurrent() - t0) * 1000.0
                    emit([
                        "id": rid, "type": "done", "text": clean,
                        "stats": [
                            "wall_ms": ms, "ttft_ms": st.ttftMs, "tokens": st.decodeTokens,
                            "tok_s": st.decodeTokensPerSec, "peak_gb": st.peakMemoryGB,
                            "think": false,
                        ] as [String: Any],
                    ])
                }
            }
        } catch {
            fflush(stdout)
            dup2(savedStdout, STDOUT_FILENO)
            emit(["type": "error", "error": "\(error)"])
            fputs("fish-sidecar fatal: \(error)\n", stderr)
            exit(1)
        }
    }
}
