"""Audio capture service - start/stop run_audio.py when audio is enabled."""

import os
import signal
import subprocess
from pathlib import Path
from typing import Optional

from cli.config import get_settings


class AudioService:
    """Start/stop the audio capture process (run_audio.py)."""

    def __init__(self):
        self.settings = get_settings()
        self.refinery_path = self.settings.refinery_path
        self.run_script = self.refinery_path / "run_audio.py"
        self.venv_python = self.refinery_path / ".venv" / "bin" / "python"
        self.pid_dir = self.settings.config_dir / "var"
        self.pid_file = self.pid_dir / "audio.pid"
        self.enabled_file = self.settings.config_dir / "audio.enabled"

    def is_enabled(self) -> bool:
        """True if audio capture is enabled (audio.enabled exists)."""
        return self.enabled_file.exists()

    def is_running(self) -> tuple[bool, Optional[int]]:
        """Returns (running, pid)."""
        if not self.pid_file.exists():
            return False, None
        try:
            pid = int(self.pid_file.read_text().strip())
            if pid and os.kill(pid, 0) is None:
                return True, pid
        except (ValueError, OSError):
            pass
        return False, None

    def start(self) -> tuple[bool, str]:
        """Start the audio capture process. Returns (success, message)."""
        if not self.is_enabled():
            return False, "Audio not enabled"
        running, pid = self.is_running()
        if running:
            return False, f"Already running (pid {pid})"
        if not self.run_script.exists():
            return False, "run_audio.py not found"
        python = str(self.venv_python) if self.venv_python.exists() else "python3"
        try:
            self.pid_dir.mkdir(parents=True, exist_ok=True)
            log_path = self.settings.config_dir / "logs" / "audio.log"
            log_path.parent.mkdir(parents=True, exist_ok=True)
            with open(log_path, "a") as log_file:
                proc = subprocess.Popen(
                    [python, str(self.run_script)],
                    cwd=str(self.refinery_path),
                    stdout=log_file,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
            self.pid_file.write_text(str(proc.pid))
            return True, f"Started (pid {proc.pid})"
        except Exception as e:
            return False, str(e)

    def stop(self) -> tuple[bool, str]:
        """Stop the audio capture process. Returns (success, message)."""
        running, pid = self.is_running()
        if not running:
            return False, "Not running"
        try:
            os.kill(pid, signal.SIGTERM)
            if self.pid_file.exists():
                self.pid_file.unlink(missing_ok=True)
            return True, f"Stopped (pid {pid})"
        except (ProcessLookupError, PermissionError):
            if self.pid_file.exists():
                self.pid_file.unlink(missing_ok=True)
            return False, "Process not found"
        except Exception as e:
            return False, str(e)
