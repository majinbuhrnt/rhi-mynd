# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Package version — single source of truth in code.

Kept as a literal (not importlib.metadata) so frozen
one-file builds report the same version as the source tree.
A test ties this value to pyproject.toml and CITATION.cff.
"""

__version__ = "1.10.0"
