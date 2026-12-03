"""Standalone app entry point (double-click builds).

Running this module starts Mynd's face on loopback and opens
it in the default browser. It is the entry point for the
PyInstaller one-file builds (Windows/macOS/Linux) so people
who do not use Python can download one file, run it, and
meet their Mynd. No arguments needed; ``--lan`` and
``--port N`` are accepted for parity with ``mynd face``.

Stale-server guard (v1.5.2): before starting, the app probes
the target port's /api/status. If another Mynd face is
already serving there, the new app never silently opens the
old face: same version -> say so and open it; different (or
pre-v1.5.2, which reports no version) -> plain refusal
telling the owner to close the old window first. A port
held by something that is not Mynd falls back to an
ephemeral port and prints the actual URL.
"""

from __future__ import annotations

import sys

from .face import probe_mynd
from .version import __version__

__all__ = ["main", "probe_mynd"]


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
    from .store import StoreError

    print(f"RHI Mynd v{__version__} — starting your local mind…",
          flush=True)

    if port:
        running = probe_mynd(port)
        if running is not None:
            url = f"http://127.0.0.1:{port}/"
            if running.get("version") == __version__:
                print(f"Mynd v{__version__} is already running "
                      f"at {url} — opening it.", flush=True)
                try:
                    import webbrowser

                    webbrowser.open(url)
                except Exception:
                    pass
                return 0
            old = running.get("version") or "an older version"
            print(f"Another Mynd ({old}) is already running at "
                  f"{url}. Close its window first, then "
                  f"relaunch v{__version__}.", flush=True)
            return 2

    try:
        session = MyndSession.open(app_first_run=True)
    except StoreError as exc:
        print(str(exc), flush=True)
        return 2
    server = FaceServer(session, port=port, lan=lan)
    try:
        server.start()
    except OSError:
        # Port busy with something that is not Mynd (the
        # probe above found no Mynd face): fall back to an
        # ephemeral port so double-clicking always works,
        # and say where it actually landed.
        server = FaceServer(session, port=0, lan=lan)
        server.start()
        print(f"Port {port} was busy, so Mynd is on a "
              f"different port this time.", flush=True)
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
