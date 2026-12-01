"""
One-command local runner for AgriConnect AI (Backend + Frontend).
Usage:
    python run.py
"""
from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND_DIR = ROOT / "backend"
FRONTEND_DIR = ROOT / "frontend"
VENV_PYTHON = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def main():
    py = str(VENV_PYTHON if VENV_PYTHON.exists() else sys.executable)

    print("[AgriConnect AI] Ensuring database is migrated and seeded...")
    subprocess.run([py, "-m", "alembic", "upgrade", "head"], cwd=str(BACKEND_DIR), check=True)
    subprocess.run([py, "-m", "app.seed"], cwd=str(BACKEND_DIR), check=True)

    env = os.environ.copy()
    env.setdefault("NODE_OPTIONS", "--use-system-ca")

    print("[AgriConnect AI] Starting FastAPI + Socket.IO backend on http://127.0.0.1:8000 ...")
    backend_proc = subprocess.Popen(
        [py, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=str(BACKEND_DIR),
        env=env,
    )

    npm_cmd = "npm.cmd" if os.name == "nt" else "npm"
    print("[AgriConnect AI] Starting React + Vite frontend on http://127.0.0.1:5173 ...")
    frontend_proc = subprocess.Popen(
        [npm_cmd, "run", "dev"],
        cwd=str(FRONTEND_DIR),
        env=env,
    )

    def shutdown(*_args):
        print("\n[AgriConnect AI] Shutting down...")
        for p in (frontend_proc, backend_proc):
            if p.poll() is None:
                p.terminate()
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, shutdown)

    try:
        while True:
            if backend_proc.poll() is not None:
                print("[AgriConnect AI] Backend exited unexpectedly.")
                break
            if frontend_proc.poll() is not None:
                print("[AgriConnect AI] Frontend exited unexpectedly.")
                break
            time.sleep(1)
    finally:
        shutdown()


if __name__ == "__main__":
    main()
