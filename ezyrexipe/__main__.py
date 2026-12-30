"""``python -m ezyrexipe`` starts the app; add ``--desktop`` for a native window."""

from __future__ import annotations

import argparse
import socket
import threading
import time
import webbrowser

import uvicorn

from .main import app


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _run_desktop(host: str, port: int) -> None:
    server = uvicorn.Server(uvicorn.Config(app, host=host, port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)

    url = f"http://{host}:{port}/"
    try:
        import webview  # type: ignore[import-not-found]
    except ImportError:
        print("pywebview is not installed (pip install 'ezyrexipe[desktop]'); opening your browser instead.")
        webbrowser.open(url)
        thread.join()
        return

    webview.create_window("Ezyrexipe", url, width=1280, height=840, min_size=(900, 600))
    webview.start()
    server.should_exit = True


def main() -> None:
    parser = argparse.ArgumentParser(prog="ezyrexipe", description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--desktop", action="store_true", help="open in a native desktop window")
    args = parser.parse_args()

    if args.desktop:
        _run_desktop(args.host, _free_port() if args.port == 8000 else args.port)
    else:
        print(f"Ezyrexipe running at http://{args.host}:{args.port}/")
        uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
