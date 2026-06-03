from __future__ import annotations

from pathlib import Path
import sys


BACKEND_DIR = Path(__file__).resolve().parent / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app import app  # noqa: E402
from config import HOST, PORT  # noqa: E402


if __name__ == "__main__":
    app.run(host=HOST, port=PORT, debug=False, use_reloader=False)
