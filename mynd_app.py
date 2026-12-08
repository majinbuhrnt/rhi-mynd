# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""PyInstaller entry point for the standalone Mynd app.

Kept at the repo root so the frozen build imports the
``rhi_mynd`` package normally (relative imports inside the
package keep working).

Frozen-build data (see .github/workflows/build.yml): the
build passes ``--add-data`` for ``rhi_mynd/catalog_seed.json``
and ``rhi_mynd/EVIDENCE_REGISTER.yaml`` (v1.5.4 — the
evidence register ships inside the package so the face's
register panel works in the one-file app; resolution lives
in ``rhi_mynd.api.load_evidence_register``, which also
checks ``sys._MEIPASS``).
"""

from rhi_mynd.app import main

if __name__ == "__main__":
    raise SystemExit(main())
