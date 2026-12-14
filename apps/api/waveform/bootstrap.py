"""Migrate before serving; the worker starts only after API liveness succeeds."""
import os
import subprocess
import sys
from pathlib import Path


if __name__ == "__main__":
    configuration = Path(__file__).resolve().parents[1] / "alembic.ini"
    subprocess.run([sys.executable, "-m", "alembic", "-c", str(configuration), "upgrade", "head"], check=True)
    application = "waveform.server:app" if os.environ.get("WAVEFORM_WEB_DIRECTORY") else "waveform.main:app"
    os.execvp("uvicorn", ["uvicorn", application, "--host", "0.0.0.0", "--port", os.environ.get("PORT","8000"), "--no-access-log", "--proxy-headers"])
