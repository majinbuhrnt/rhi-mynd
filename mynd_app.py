"""PyInstaller entry point for the standalone Mynd app.

Kept at the repo root so the frozen build imports the
``rhi_mynd`` package normally (relative imports inside the
package keep working).
"""

from rhi_mynd.app import main

if __name__ == "__main__":
    raise SystemExit(main())
