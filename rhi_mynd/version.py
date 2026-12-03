"""Package version — single source of truth in code.

Kept as a literal (not importlib.metadata) so frozen
one-file builds report the same version as the source tree.
A test ties this value to pyproject.toml and CITATION.cff.
"""

__version__ = "1.5.3"
