"""Package version resolved from installed distribution metadata."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("eboekhouden-mcp")
except PackageNotFoundError:  # pragma: no cover
    __version__ = "0.2.0"
