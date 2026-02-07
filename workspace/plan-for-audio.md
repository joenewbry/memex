# Plan: Audio Support (No Physical Splitter)

Goal: capture **all system audio**, transcribe to text, store in the **same ChromaDB** as screen OCR, with a **source tag** (`source_type: "screen"` | `source_type: "audio"`) so search can filter by screen vs audio. Installation should be **simple** and **work out of the box** without requiring an audio splitter.

---

## Options

### Option 1: Core Audio Taps (macOS 14.2+)

- **What:** Use Apple’s **`AudioHardwareCreateProcessTap`** to capture system audio at the HAL level. No virtual device, no BlackHole, no physical splitter.
- **Pros:** Official API, no extra install for the user, no routing, works with any app’s audio.
- **Cons:** macOS 14.2+ only; requires C/Swift or PyObjC/ctypes; need a small native helper or Python bindings.
- **Implementation:** Small C or Swift binary (or PyObjC script) that creates a process tap, reads PCM buffers, writes to stdout or a named pipe; Python process reads audio and runs transcription (e.g. Whisper), then ingests into ChromaDB with `source_type: "audio"`.

**Rank: 1** — Best “out of the box” experience where supported; no splitter, no virtual device.

---

### Option 2: ScreenCaptureKit with system audio

- **What:** Use **ScreenCaptureKit** (or AVFoundation) to capture display + **system audio** in one stream. We already need Screen Recording for screenshots; we reuse it and take only the audio track (or minimal video) for transcription.
- **Pros:** One permission (Screen Recording), no new system install; works on macOS 12.3+.
- **Cons:** Tied to screen capture (API requires at least one screen or window output); slightly heavier than audio-only; may need PyObjC or a small ObjC/Swift helper.
- **Implementation:** Add an audio-capable capture path (PyObjC + ScreenCaptureKit or a small helper) that runs alongside or inside the existing capture; extract audio → transcribe → ChromaDB with `source_type: "audio"`.

**Rank: 2** — Good “no splitter” option; reuses existing permission; broader macOS version support.

---

### Option 3: Virtual device (e.g. BlackHole) as capture source

- **What:** User installs a virtual audio driver (e.g. BlackHole), sets system output (or multi-output) to include it, and we capture from that device as the “default” or selected input.
- **Pros:** Well-documented, works on older macOS; implementation is “capture from chosen input device” (PyAudio/sounddevice).
- **Cons:** Extra install and routing steps; you reported this approach didn’t work well; BlackHole has known issues on some macOS versions (e.g. macOS 15).

**Rank: 3** — Fallback only if Options 1 and 2 are not viable on the user’s machine.

---

## Ranking summary

| Rank | Option                     | Best for                          |
|------|----------------------------|-----------------------------------|
| 1    | Core Audio Taps            | macOS 14.2+, simplest UX, no splitter |
| 2    | ScreenCaptureKit + audio   | Broader macOS, reuse Screen Recording |
| 3    | BlackHole / virtual device | Fallback; avoid if possible       |

---

## Implementation plan (Option 1 first)

- [x] **1.1** Add `workspace/plan-for-audio.md` (this file) and `workspace/problems.md`; create branch `audio`.
- [x] **1.2** Implement audio capture: Core Audio Taps on macOS 14.2+ (small Swift/C helper or PyObjC), with fallback to “default input device” (mic) on older macOS or if Taps fail. *(First phase: default input device only; Taps helper can be added later.)*
- [x] **1.3** Add transcription pipeline (e.g. Whisper local or API); write segments to ChromaDB in **same collection** as screen OCR, with `source_type: "audio"` and existing metadata (timestamp, etc.).
- [x] **1.4** Update search/vector tools to support filter by `source_type` (e.g. `screen` only, `audio` only, or both).
- [x] **1.5** Install flow: prompt “Enable audio capture?”; if yes, install audio deps and (on Memex start) request/check **Microphone** (and optionally Screen Recording) permission; document any one-time system steps.
- [x] **1.6** Memex start: when audio enabled, start audio capture process (terminal-runnable); ensure ChromaDB and screen capture still start as today; fix build/run issues and log to `workspace/problems.md`.

---

## Data model (single vector DB)

- **Collection:** Keep single collection (e.g. `screen_ocr_history` or a shared name).
- **Metadata:** Every document has `source_type`: `"screen"` (OCR) or `"audio"` (transcript).
- **Search:** Same vector search; optional filter `where: { "source_type": "audio" }` or `"screen"` so the user can search “audio only” or “screen only” or both.

---

*Last updated: plan created; implementing Option 1.*
