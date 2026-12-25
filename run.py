"""One-click launcher for the Smart Woven Pants Factory AI Inventory System.

Usage:
    python run.py
"""
import os
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
VENV_PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"
if not VENV_PYTHON.exists():
    VENV_PYTHON = ROOT / ".venv" / "bin" / "python"

def main() -> int:
    print("Smart Woven Pants Factory - AI Inventory")

    # .env check
    env_file = BACKEND / ".env"
    if not env_file.exists():
        example = BACKEND / ".env.example"
        if example.exists():
            env_file.write_text(example.read_text())
            print("Created backend/.env from .env.example. Edit it and re-run.")
            return 1
        print("ERROR: backend/.env not found.")
        return 1

    if not VENV_PYTHON.exists():
        print("ERROR: Python virtual environment not found at .venv")
        return 1

    # PostgreSQL service (Windows best-effort)
    if sys.platform == "win32":
        try:
            subprocess.run(["net", "start", "postgresql-x64-19"],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass

    # Seed users and materials (idempotent)
    print("Seeding users and materials (if missing)...")
    subprocess.run([str(VENV_PYTHON), "-m", "app.seed"], cwd=str(BACKEND))

    # Optional Ollama
    ollama_enabled = False
    for line in env_file.read_text().splitlines():
        if line.strip().lower().startswith("ollama_enabled="):
            ollama_enabled = line.split("=", 1)[1].strip().lower() in ("1", "true", "yes")
    if ollama_enabled:
        try:
            import urllib.request
            urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=2)
            print("Ollama is already running.")
        except Exception:
            print("Starting Ollama serve...")
            subprocess.Popen(["ollama", "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            time.sleep(4)

    # Start backend
    print("Starting backend on http://127.0.0.1:8000/")
    proc = subprocess.Popen(
        [str(VENV_PYTHON), "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=str(BACKEND),
    )

    time.sleep(5)
    webbrowser.open("http://127.0.0.1:8000/")

    print("App started. Open: http://127.0.0.1:8000/")
    print("Stop by closing this window or pressing Ctrl+C.")
    try:
        proc.wait()
    except KeyboardInterrupt:
        proc.terminate()
    return 0

if __name__ == "__main__":
    sys.exit(main())