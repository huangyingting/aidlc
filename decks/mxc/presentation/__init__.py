import sys
from pathlib import Path

# Make the shared framework (packages/deckkit) importable from this deck.
_PACKAGES = str(Path(__file__).resolve().parents[3] / "packages")
if _PACKAGES not in sys.path:
    sys.path.insert(0, _PACKAGES)
