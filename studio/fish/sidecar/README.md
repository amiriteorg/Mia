# fish-sidecar

JSON-lines daemon around `deeflect/fish-realtime-mlx`'s `FishRealtimeSession`.
It loads `deeflect/realtime1-mini-thinker-mlx-direct25bit` once (35B-A3B,
audio encoder quantized to 4-bit on load), warms the audio/prefill/decode
graphs, keeps the Gated DeltaNet + KV state warm, and answers requests:

```json
{"id":"1","action":"chat","system":"You are Mia...","text":"","audio":"<base64 16k int16 mono pcm>","think":false,"max_tokens":120,"temperature":0.6}
```
Output lines: `{"id":"1","type":"delta","text":"..."}` … `{"id":"1","type":"done","text":"...","stats":{...}}`.
`{"action":"reset"}` clears the conversation cache. Model-load logs go to stderr,
stdout carries protocol JSON only.

## Build

```sh
git clone --depth 1 https://github.com/deeflect/fish-realtime-mlx.git
cd fish-realtime-mlx
# add the fish-sidecar executable product/target from Package.swift.patched,
# copy main.swift into Sources/fish-sidecar/main.swift, then:
xcodebuild build -scheme fish-sidecar -destination 'platform=macOS' \
  -configuration Release -derivedDataPath .build/xcode
```

Mia expects (override with `MIA_FISH_SIDECAR`, `MIA_FISH_MODEL`, `MIA_FISH_LOG`):

- binary: `/Volumes/Anaut/mia/fish/fish-realtime-mlx/.build/xcode/Build/Products/Release/fish-sidecar`
- model: `/Volumes/Anaut/mia/fish/direct25bit` (13.99 GB)
