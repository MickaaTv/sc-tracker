"""Launch the SC Tracker API (uvicorn) in a background daemon thread.

Usage
-----
# Non-blocking — fire and forget:
from api.server import start
start()

# Block until the server accepts connections (max 3 s):
start(wait=True)
"""
import socket
import threading
import time

HOST = "127.0.0.1"
PORT = 8765


def is_running() -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex((HOST, PORT)) == 0


def start(wait: bool = False) -> None:
    if is_running():
        return

    def _run():
        import uvicorn
        from api.main import app
        uvicorn.run(app, host=HOST, port=PORT, log_level="error")

    threading.Thread(target=_run, daemon=True, name="sc-api").start()

    if wait:
        for _ in range(30):
            if is_running():
                return
            time.sleep(0.1)
