#!/usr/bin/env python3
"""
Audio capture and transcription for Flow.

Records from the default audio input (mic or virtual device), transcribes with Whisper,
and stores transcripts in the same ChromaDB collection as screen OCR, with
source_type/data_type "audio" so search can filter by screen vs audio.

Runnable from terminal: python run_audio.py (or via memex start when audio is enabled).
"""

import asyncio
import logging
import tempfile
import wave
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


def now() -> datetime:
    """Current timezone-aware datetime."""
    return datetime.now().astimezone()


class AudioRunner:
    """Capture audio in chunks, transcribe, store in ChromaDB."""

    def __init__(
        self,
        chunk_seconds: int = 30,
        sample_rate: int = 16000,
        channels: int = 1,
        chroma_host: str = "localhost",
        chroma_port: int = 8000,
        whisper_model: str = "base",
    ):
        self.chunk_seconds = chunk_seconds
        self.sample_rate = sample_rate
        self.channels = channels
        self.chroma_host = chroma_host
        self.chroma_port = chroma_port
        self.whisper_model = whisper_model
        self.is_running = False
        self._whisper_model = None

    def _ensure_whisper(self):
        """Lazy-load Whisper model."""
        if self._whisper_model is not None:
            return self._whisper_model
        try:
            import whisper
            self._whisper_model = whisper.load_model(self.whisper_model)
            logger.info(f"Loaded Whisper model: {self.whisper_model}")
            return self._whisper_model
        except Exception as e:
            logger.error(f"Whisper not available: {e}")
            raise

    def _record_chunk(self) -> Optional[Path]:
        """Record one chunk of audio to a temp WAV file. Returns path or None."""
        try:
            import sounddevice as sd
        except ImportError:
            logger.error("sounddevice not installed; pip install sounddevice")
            return None

        try:
            frames = int(self.chunk_seconds * self.sample_rate)
            logger.info(f"Recording {self.chunk_seconds}s at {self.sample_rate} Hz...")
            recording = sd.rec(
                frames,
                samplerate=self.sample_rate,
                channels=self.channels,
                dtype="int16",
            )
            sd.wait()
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                path = Path(f.name)
            with wave.open(str(path), "wb") as wf:
                wf.setnchannels(self.channels)
                wf.setsampwidth(2)
                wf.setframerate(self.sample_rate)
                wf.writeframes(recording.tobytes())
            return path
        except Exception as e:
            logger.error(f"Recording failed: {e}")
            return None

    def _transcribe(self, wav_path: Path) -> str:
        """Transcribe WAV file with Whisper. Returns text or empty string."""
        try:
            model = self._ensure_whisper()
            result = model.transcribe(str(wav_path), fp16=False, language=None)
            return (result.get("text") or "").strip()
        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            return ""

    def _store_in_chroma(self, text: str, timestamp_iso: str, timestamp_unix: float) -> bool:
        """Store transcript in ChromaDB (same collection as screen OCR)."""
        if not text.strip():
            return False
        try:
            import chromadb
            from chromadb.errors import ChromaError
            import requests.exceptions

            client = chromadb.HttpClient(host=self.chroma_host, port=self.chroma_port)
            collection = client.get_or_create_collection(
                name="screen_ocr_history",
                metadata={"description": "Screenshot OCR and audio transcripts"},
            )
            doc_id = f"audio_{timestamp_iso.replace(':', '-').replace('.', '-')}"
            content = f"Audio: {text}"
            metadata = {
                "timestamp": timestamp_unix,
                "timestamp_iso": timestamp_iso,
                "screen_name": "audio",
                "text_length": len(text),
                "word_count": len(text.split()),
                "source": "flow-audio",
                "extracted_text": text,
                "data_type": "audio",
                "source_type": "audio",
                "task_category": "audio_transcript",
            }
            collection.add(documents=[content], metadatas=[metadata], ids=[doc_id])
            logger.info(f"Stored audio transcript in ChromaDB: {len(text)} chars")
            return True
        except requests.exceptions.ConnectionError as e:
            logger.warning(f"ChromaDB not available: {e}")
            return False
        except ChromaError as e:
            logger.warning(f"ChromaDB error: {e}")
            return False
        except Exception as e:
            logger.warning(f"Store failed: {e}")
            return False

    def process_one_chunk(self) -> bool:
        """Record one chunk, transcribe, store. Returns True if something was stored."""
        wav_path = self._record_chunk()
        if not wav_path:
            return False
        try:
            text = self._transcribe(wav_path)
            ts = now()
            ts_iso = ts.isoformat()
            ts_unix = ts.timestamp()
            stored = self._store_in_chroma(text, ts_iso, ts_unix)
            return stored
        finally:
            try:
                wav_path.unlink(missing_ok=True)
            except Exception:
                pass

    async def start(self):
        """Run capture loop until stopped."""
        logger.info("Starting audio capture (default input)...")
        self.is_running = True
        while self.is_running:
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, self.process_one_chunk)
            if self.is_running:
                await asyncio.sleep(self.chunk_seconds)

    def stop(self):
        """Stop the capture loop."""
        self.is_running = False


async def main():
    """Entry point for run_audio.py."""
    import signal

    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    file_handler = logging.FileHandler(log_dir / "audio-capture.log")
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(formatter)
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(file_handler)
    root.addHandler(console_handler)

    runner = AudioRunner(chunk_seconds=30, whisper_model="base")
    shutdown = asyncio.Event()

    def on_signal(*_):
        logger.info("Shutting down audio capture")
        runner.stop()
        shutdown.set()

    signal.signal(signal.SIGINT, on_signal)
    signal.signal(signal.SIGTERM, on_signal)

    try:
        task = asyncio.create_task(runner.start())
        await shutdown.wait()
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
    except KeyboardInterrupt:
        runner.stop()
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(asyncio.run(main()))
