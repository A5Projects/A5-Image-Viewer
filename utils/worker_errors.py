"""Keep occasional background failures diagnosable in the windowed executable."""

from datetime import datetime
import os
from pathlib import Path
import tempfile
from threading import Lock
import traceback

from utils.app_info import RELEASE_TAG
from utils.file_ops import default_disk_cache_dir


_lock = Lock()
_reported = set()
_log_path = None


def report_worker_error(stage, path=None):
    """Record the first traceback for each failed operation in this instance."""
    global _log_path
    try:
        with _lock:
            if stage in _reported:
                return
            target = f"  {path!r}" if path is not None else ""
            message = (f"{datetime.now().astimezone().isoformat()}  {RELEASE_TAG}  {stage}{target}\n"
                       + traceback.format_exc() + "\n")
            if _log_path is None:
                folder = Path(default_disk_cache_dir()) / "logs"
                folder.mkdir(parents=True, exist_ok=True)
                # Separate files keep simultaneous instances from mixing tracebacks.
                with tempfile.NamedTemporaryFile(mode="w", dir=folder, delete=False,
                                                 prefix=f"workers-{os.getpid()}-", suffix=".log",
                                                 encoding="utf-8") as log:
                    log.write(message)
                    _log_path = Path(log.name)
            else:
                with _log_path.open("a", encoding="utf-8") as log:
                    log.write(message)
            _reported.add(stage)
    except Exception:
        # Reporting an error must never propagate another exception back into Qt.
        pass
