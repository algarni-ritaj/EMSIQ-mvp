"""Start EMS-Link locally: python run.py, then open http://localhost:8000"""

import os
from pathlib import Path

from app.config import load_env_file

load_env_file(Path(__file__).resolve().parent / ".env")

from app import create_app  # noqa: E402

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    print(f"EMS-Link is running. Open http://localhost:{port} in your browser.")
    create_app().run(host="127.0.0.1", port=port, debug=False)
