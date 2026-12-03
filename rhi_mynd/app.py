"""Standalone app entry point (double-click builds).

Running this module starts Mynd's face on loopback and opens
it in the default browser. It is the entry point for the
PyInstaller one-file builds (Windows/macOS/Linux) so people
who do not use Python can download one file, run it, and
meet their Mynd. No arguments needed; ``--lan`` and
``--port N`` are accepted for parity with ``mynd face``.
"""

from __future__ import annotations

import sys


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    lan = "--lan" in argv
    port = 8765
    if "--port" in argv:
        try:
            port = int(argv[argv.index("--port") + 1])
        except (IndexError, ValueError):
            port = 8765

    from .api import MyndSession
    from .face import FaceServer

    print("RHI Mynd — starting your local mind…", flush=True)
    session = MyndSession.open(app_first_run=True)
    server = FaceServer(session, port=port, lan=lan)
    try:
        server.start()
    except OSError:
        # Port busy (another Mynd already running?): fall back
        # to an ephemeral port so double-clicking always works.
        server = FaceServer(session, port=0, lan=lan)
        server.start()
    try:
        print(f"Your Mynd is awake: {server.url}", flush=True)
        if server.lan:
            print("LAN mode token (shown once):", flush=True)
            print(f"  {server.token}", flush=True)
        print("Close this window or press Ctrl-C to put it to sleep.",
              flush=True)
        try:
            import webbrowser

            webbrowser.open(server.url)
        except Exception:
            pass
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
        session.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
