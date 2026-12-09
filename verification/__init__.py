"""Compatibility package for the Garage verification entry point."""
from pathlib import Path

__path__.append(str(Path(__file__).resolve().parent.parent / "tools" / "verification"))
