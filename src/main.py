"""SC Tracker — entry point.

Starts the local API server and blocks until interrupted.

    python -m src.main
    python src/main.py
"""
from api.server import start, HOST, PORT

if __name__ == "__main__":
    print(f"Starting SC Tracker API on http://{HOST}:{PORT}")
    print(f"Docs: http://{HOST}:{PORT}/docs")
    start(wait=True)
    print("API ready.")
    try:
        import time
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        print("\nStopped.")
