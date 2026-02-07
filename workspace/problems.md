# Problems encountered (audio feature)

Brief log of issues and fixes during implementation.

---

- **Install test:** `pip` not in PATH in some environments; used `python3 -m pip` for audio deps (sounddevice, openai-whisper).
- **macOS:** No `timeout` command; used background process + sleep + kill for manual test. Audio runner starts and records successfully; transcription runs after each chunk (ChromaDB must be running to store results).
