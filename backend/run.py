"""Development entry point: `python run.py`. Production uses a real server (Phase 19)."""
from app import create_app

app = create_app()

if __name__ == "__main__":
    # Localhost only. The dev server and its debugger must never face a network.
    app.run(host="127.0.0.1", port=5000)