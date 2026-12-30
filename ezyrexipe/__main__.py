"""``python -m ezyrexipe`` starts the app; add ``--desktop`` for a native window."""

from __future__ import annotations

import argparse
import sys
import threading
import time
import webbrowser
from pathlib import Path

import uvicorn

from .main import app

WEB_PORT = 8000
# A fixed port keeps the page's origin the same between launches, which is what lets favourites,
# pantry and the meal plan (stored in the page's localStorage) survive a restart.
DESKTOP_PORT = 8731


def _wait_until_started(server: uvicorn.Server, thread: threading.Thread, timeout: float = 15.0) -> None:
    """Block until uvicorn is serving; fail clearly instead of hanging if it cannot start."""
    deadline = time.monotonic() + timeout
    while not server.started:
        if not thread.is_alive():
            raise RuntimeError("The server stopped while starting. Is the port already in use?")
        if time.monotonic() > deadline:
            raise RuntimeError("The server did not start in time.")
        time.sleep(0.05)


def _run_desktop(host: str, port: int) -> None:
    server = uvicorn.Server(uvicorn.Config(app, host=host, port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        _wait_until_started(server, thread)
    except RuntimeError as error:
        sys.exit(f"{error} Try another port with --port.")

    url = f"http://{host}:{port}/"
    try:
        import webview  # type: ignore[import-not-found]
    except ImportError:
        print("pywebview is not installed (pip install 'ezyrexipe[desktop]'); opening your browser instead.")
        webbrowser.open(url)
        thread.join()
        return

    # pywebview starts in private mode by default, which throws saved data away on exit.
    storage = Path.home() / ".ezyrexipe" / "webview"
    storage.mkdir(parents=True, exist_ok=True)
    webview.create_window("Ezyrexipe", url, width=1280, height=840, min_size=(900, 600))
    webview.start(private_mode=False, storage_path=str(storage))
    server.should_exit = True


def main() -> None:
    parser = argparse.ArgumentParser(prog="ezyrexipe", description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, help=f"default {WEB_PORT}, or {DESKTOP_PORT} with --desktop")
    parser.add_argument("--desktop", action="store_true", help="open in a native desktop window")
    args = parser.parse_args()

    if args.desktop:
        _run_desktop(args.host, args.port or DESKTOP_PORT)
    else:
        port = args.port or WEB_PORT
        print(f"Ezyrexipe running at http://{args.host}:{port}/")
        uvicorn.run(app, host=args.host, port=port)


if __name__ == "__main__":
    main()
