"""Starts the API and the dashboard together:  python run.py"""
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent

api = subprocess.Popen([sys.executable, "-m", "uvicorn", "backend.main:app", "--port", "8000"], cwd=ROOT)
try:
    for _ in range(60):
        try:
            urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=1)
            break
        except OSError:
            if api.poll() is not None:
                sys.exit("The API failed to start. See the message above.")
            time.sleep(1)
    subprocess.run([sys.executable, "-m", "streamlit", "run", "frontend/app.py"], cwd=ROOT)
except KeyboardInterrupt:
    pass
finally:
    api.terminate()
