"""Serve on loopback and launch the local browser when ready."""

import os
import socket
import threading
import time
import webbrowser
from urllib.request import urlopen

import uvicorn

from .app import app


def main():
    host = "127.0.0.1"
    sock = socket.socket()
    try:
        sock.bind((host, int(os.getenv("INKCHECK_PORT", "8765"))))
    except OSError:
        sock.bind((host, 0))
    port = sock.getsockname()[1]
    url = f"http://{host}:{port}/"
    print("Open", url, "  |  Stop with Ctrl+C", flush=True)

    def launch():
        for _ in range(60):
            try:
                with urlopen(url + "health", timeout=1) as result:
                    if result.status == 200:
                        webbrowser.open(url)
                        return
            except OSError:
                time.sleep(0.25)

    if not os.environ.get("INKCHECK_NO_BROWSER"):
        threading.Thread(target=launch, daemon=True).start()
    uvicorn.Server(uvicorn.Config(app, host=host, port=port, access_log=False)).run(sockets=[sock])


if __name__ == "__main__":
    main()
