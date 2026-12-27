"""One local environment for the review app. Colab training is independent."""

import hashlib
import os
import subprocess
import sys
import venv
import traceback
from pathlib import Path


def run(cmd):
    """Keep a readable startup log if setup or the local server fails."""
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, errors="replace") as process:
        for line in process.stdout:
            print(line, end="", flush=True)
            log.write(line)
            log.flush()
        status = process.wait()
        if status:
            raise subprocess.CalledProcessError(status, cmd)


def main():
    root = Path(__file__).resolve().parent
    os.chdir(root)
    if "--custom" in sys.argv:
        folder = root / "custom_models"
        if not (folder / "hashes.json").is_file():
            raise SystemExit("Extract readers.zip into custom_models first.")
        os.environ["INKCHECK_CUSTOM"] = "1"
    else:
        os.environ.pop("INKCHECK_CUSTOM", None)
    env = root / ".venv"
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if sys.version_info < (3, 10) or sys.maxsize < 2**32:
        raise SystemExit("Use 64-bit Python 3.11 or 3.12 to start InkCheck.")
    if not python.is_file():
        print("Creating .venv in the extracted project folder...", flush=True)
        venv.create(env, with_pip=True)
    marker = env / ".inkcheck"
    key = hashlib.sha256(Path("requirements.txt").read_bytes()).hexdigest()
    if not marker.exists() or marker.read_text() != key:
        print("First setup downloads the CPU runtime. Leave this window open.", flush=True)
        pip = [str(python), "-m", "pip", "install", "--disable-pip-version-check"]
        if sys.platform.startswith(("linux", "win")):
            run(
                pip + ["--index-url", "https://download.pytorch.org/whl/cpu", "torch>=2.6,<3"],
            )
        run(pip + ["-r", "requirements.txt"])
        run([str(python), "-c", "import inkcheck.app"])
        marker.write_text(key)
    try:
        run([str(python), "-u", "-m", "inkcheck"])
    except KeyboardInterrupt:
        return


if __name__ == "__main__":
    with Path(__file__).with_name("inkcheck-start.log").open("w", encoding="utf8") as log:
        log.write(f"Python {sys.version} on {sys.platform}\n")
        try:
            main()
        except (Exception, SystemExit):
            traceback.print_exc(file=log)
            raise
