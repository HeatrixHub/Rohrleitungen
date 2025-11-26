# logic/debug.py

import os
import sys
import threading
import datetime
import traceback
import faulthandler

_log_lock = threading.Lock()
_log_path = os.path.join(os.getcwd(), "debug_log.txt")

def log(msg: str):
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
    line = f"[{ts}] {msg}\n"
    with _log_lock:
        with open(_log_path, "a", encoding="utf-8") as f:
            f.write(line)

def log_exc(prefix: str = "EXCEPTION"):
    with _log_lock:
        with open(_log_path, "a", encoding="utf-8") as f:
            ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
            f.write(f"[{ts}] {prefix}\n")
            f.write(traceback.format_exc())
            f.write("\n")

def setup_global_logging():
    # Globaler excepthook
    def _hook(exc_type, exc_value, exc_tb):
        with _log_lock:
            with open(_log_path, "a", encoding="utf-8") as f:
                f.write("=== Unhandled exception ===\n")
                traceback.print_exception(exc_type, exc_value, exc_tb, file=f)
                f.write("\n")
        # zusätzlich auf stderr
        sys.__excepthook__(exc_type, exc_value, exc_tb)

    sys.excepthook = _hook

    # Faulthandler für harte Crashes
    try:
        fh = open(_log_path, "a", encoding="utf-8")
        faulthandler.enable(file=fh, all_threads=True)
        log("Faulthandler enabled")
    except Exception:
        log_exc("Failed to enable faulthandler")